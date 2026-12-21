"""Чтение CVR (CSV) и воспроизведение IRV. Python >= 3.10, без сторонних пакетов.

Модель: письменные предпочтения упорядочены, неуказанные кандидаты не додумываются;
два подряд пропуска заканчивают полезный список; overvote и повтор ранга
обрывают список на соответствующем месте. Правила конкретного штата
могут отличаться — все допущения фиксируются в отчёте.
"""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import csv
import re

EMPTY = {'', 'skipped', 'skip', 'undervote', 'under vote', 'blank', 'none',
         'nan', 'not ranked', 'no selection', 'not selected', 'null', 'n/a'}
OVERVOTE = {'overvote', 'over vote', 'multiple', 'multiple marks', 'ambiguous'}
WRITE_IN = {'write-in', 'write in', 'writein', 'write-ins', 'write ins',
            'write-in candidate', 'write in candidate'}


@dataclass
class Election:
    source: str
    profiles: Counter[tuple[str, ...]]
    rows: int
    empty: int
    partial: int
    overvotes: int
    duplicates: int
    skipped: int
    writeins: int
    columns: list[str]
    ranks: list[str]

    @property
    def candidates(self) -> list[str]:
        return sorted({v for b in self.profiles for v in b})

    @property
    def valid(self) -> int:
        return sum(self.profiles.values())


def guess_columns(fields: list[str], file_name: str) -> list[str]:
    """При неоднозначном заголовке выбрасываем ошибку, а не анализируем метаданные."""
    scored = []
    for i, f in enumerate(fields):
        low = re.sub(r'[_\s-]+', ' ', f.strip().casefold())
        if re.search(r'\b(rank|ranking|preference|choice)\s*#?\s*\d+\b', low) or \
           re.search(r'\b\d+\s*(st|nd|rd|th)?\s*(rank|choice|preference)\b', low) or \
           re.search(r'\b(перв|втор|треть|четв|место)\b', low):
            scored.append((i, f))
    if len(scored) >= 2:
        def rank_number(item):
            m = re.search(r'\d+', item[1]); return int(m.group()) if m else item[0]
        return [f for _, f in sorted(scored, key=rank_number)]
    if file_name.lower().startswith('alaska_20220816_ushouse_special') and len(fields) == 12:
        return fields[-4:]  # 8 метаданных + 4 ранга (по описанию конкретного файла)
    raise ValueError('Не определены столбцы рангов. Заголовок: ' + repr(fields) +
                     '. Укажи --ranks 9 10 11 12 либо исправь config.json.')


def read_election(path: Path, columns_override=None, skip_rule=2,
                  writein_mode='keep') -> Election:
    """Читает по одной записи, объединяет одинаковые ранжирования в Counter."""
    profiles: Counter[tuple[str, ...]] = Counter()
    rows = empty = partial = overvotes = duplicates = skipped = writeins = 0
    with Path(path).open('r', encoding='utf-8-sig', newline='') as fh:
        probe = fh.read(16384)
        fh.seek(0)
        try:
            sep = csv.Sniffer().sniff(probe, delimiters=',;\t').delimiter
        except csv.Error:
            sep = '\t' if probe.count('\t') > probe.count(',') else ','
        reader = csv.DictReader(fh, delimiter=sep)
        fields = reader.fieldnames or []
        if len(fields) < 2:
            raise ValueError('Не найден заголовок CSV или разделитель определён неверно')
        if columns_override:
            if all(str(x).isdigit() for x in columns_override):
                ranks = [fields[int(x)-1] for x in columns_override]
            else:
                ranks = list(columns_override)
            if any(c not in fields for c in ranks):
                raise ValueError(f'Не найдены столбцы {ranks}; есть {fields}')
        else:
            ranks = guess_columns(fields, Path(path).name)
        for record in reader:
            rows += 1
            if None in record:
                raise ValueError(f'Строка {rows+1}: несовпадение количества столбцов CSV')
            ballot: list[str] = []
            seen = set()
            gap = 0
            for rank in ranks:
                candidate = (record.get(rank) or '').strip().strip('\ufeff')
                folded = candidate.casefold()
                if folded in OVERVOTE:
                    overvotes += 1
                    break
                if folded in EMPTY:
                    skipped += 1
                    gap += 1
                    if gap >= skip_rule:
                        break
                    continue
                gap = 0
                if folded in WRITE_IN:
                    writeins += 1
                    if writein_mode == 'ignore':
                        continue  # спорное допущение: метка исключена, остальные ранги сохраняются
                    candidate = 'Write-in'
                    folded = candidate.casefold()
                if folded in seen:
                    duplicates += 1
                    break
                seen.add(folded)
                ballot.append(candidate)
            if ballot:
                profiles[tuple(ballot)] += 1
                if len(ballot) < len(ranks):
                    partial += 1
            else:
                empty += 1
    return Election(Path(path).name, profiles, rows, empty, partial,
                    overvotes, duplicates, skipped, writeins, fields, ranks)


def _votes(profiles: Counter, alive: set[str]):
    score = {c: 0 for c in sorted(alive)}
    exhausted = 0
    for ballot, weight in profiles.items():
        if weight <= 0:
            continue
        c = next((c for c in ballot if c in alive), None)
        if c is None:
            exhausted += weight
        else:
            score[c] += weight
    return score, exhausted


def irv(profiles: Counter[tuple[str, ...]], tie_order: list[str] | None = None):
    """Порог большинства по продолжающимся бюллетеням. При ничьей
    исключается первый по tie_order; без него — лексикографически первый.
    Итог: (победитель, список раундов, где содержится исходное alive).
    """
    alive = {c for ballot in profiles for c in ballot}
    if not alive:
        raise ValueError('Нет ни одного действительного предпочтения')
    priorities = {c: i for i, c in enumerate(tie_order or [])}
    rounds = []
    while True:
        tally, exhausted = _votes(profiles, alive)
        continuing = sum(tally.values())
        majority = continuing // 2 + 1
        row = {'alive': sorted(alive), 'tally': tally, 'exhausted': exhausted,
               'continuing': continuing, 'majority': majority,
               'eliminated': None, 'winner': None}
        if len(alive) == 1:
            row['winner'] = next(iter(alive))
            rounds.append(row)
            return row['winner'], rounds
        leaders = [c for c, x in tally.items() if continuing and x >= majority]
        if leaders:
            row['winner'] = leaders[0]
            rounds.append(row)
            return row['winner'], rounds
        loser = min(alive, key=lambda c: (tally[c], priorities.get(c, len(priorities)), c))
        row['eliminated'] = loser
        rounds.append(row)
        alive.remove(loser)


def all_lifts(ballot: tuple[str, ...], winner: str):
    """Каждое строгое повышение только winner без перестановки остальных."""
    if winner not in ballot:
        return []
    idx = ballot.index(winner)
    return [ballot[:i] + (winner,) + ballot[i:idx] + ballot[idx+1:]
            for i in range(idx)]


def lift_above(ballot: tuple[str, ...], winner: str, other: str):
    """Поднимает winner непосредственно перед other; если нельзя — None."""
    if winner not in ballot or other not in ballot:
        return None
    i, j = ballot.index(winner), ballot.index(other)
    if i <= j:
        return None
    b = list(ballot)
    b.pop(i)
    b.insert(j, winner)
    return tuple(b)


def apply_moves(profiles: Counter, moves: list[tuple[tuple, tuple, int]]):
    newer = profiles.copy()
    used = Counter()
    for src, dst, n in moves:
        if n < 0 or src == dst:
            raise ValueError('Некорректное перемещение')
        used[src] += n
        if used[src] > profiles[src]:
            raise ValueError('Недостаточно бюллетеней указанного типа')
        newer[src] -= n
        newer[dst] += n
    return +newer
