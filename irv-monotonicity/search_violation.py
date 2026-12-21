"""Поиск нарушения монотонности для IRV.

ВАЖНО: направленный поиск возвращает ДОКАЗАННУЮ верхнюю границу d,
но не утверждает глобальную минимальность. Полный перебор допустим
только на маленьких профилях. Каждый найденный пример перепроверяется.
"""
from __future__ import annotations
from collections import Counter
from itertools import combinations, product
import random
from rcv_core import irv, all_lifts, lift_above, apply_moves


def _pair_support(ballot, a, b):
    """Первый из a,b в бюллетене; None означает отсутствие обоих."""
    for x in ballot:
        if x in (a, b):
            return x
    return None


def _record(profiles, original_winner, moves, tie_order, method, tries, note):
    edited = apply_moves(profiles, moves)
    new_winner, new_rounds = irv(edited, tie_order)
    if new_winner == original_winner:
        return None
    assert all(x[0] != x[1] and x[2] >= 1 for x in moves)
    for before, after, n in moves:
        assert before in profiles and after in all_lifts(before, original_winner)
    assert sum(edited.values()) == sum(profiles.values())
    return {'found': True, 'k': sum(n for _, _, n in moves),
            'winner_after': new_winner, 'moves': moves, 'rounds_after': new_rounds,
            'method': method, 'checks': tries, 'proof': ('Доказанный глобальный минимум: одно изменение' if sum(n for _, _, n in moves) == 1 else note),
            'exact_minimum': sum(n for _, _, n in moves) == 1 or method == 'exhaustive'}


def exact_small(profiles, original_winner, tie_order=None, max_ballots=11):
    """Полный перебор по отдельным избирателям; доказывает минимум.
    Допускает только повышение уже указанного победителя.
    """
    voters = [ballot for b, count in profiles.items() for ballot in [b] * count]
    if len(voters) > max_ballots:
        raise ValueError('Слишком много бюллетеней для полного перебора')
    choices = [(b, all_lifts(b, original_winner)) for b in voters]
    eligible = [(i, b, variants) for i, (b, variants) in enumerate(choices) if variants]
    checks = 0
    for k in range(1, len(eligible) + 1):
        for selected in combinations(eligible, k):
            for targets in product(*(variants for _, _, variants in selected)):
                moves = [(item[1], after, 1) for item, after in zip(selected, targets)]
                checks += 1
                found = _record(profiles, original_winner, moves, tie_order,
                                'exhaustive', checks, 'Доказанный глобальный минимум в заданной модели')
                if found:
                    return found
    return {'found': False, 'k': None, 'method': 'exhaustive', 'checks': checks,
            'proof': 'Нарушение отсутствует в точной конечной модели',
            'exact_minimum': True}


def targeted_search(profiles, original_winner, rounds, tie_order=None,
                    max_changes=50000, random_trials=40, seed=2026):
    """Направленно переставляем кандидатов, которые должны выбыть РАНЬШЕ.

    В каждом исходном раунде рассматриваем замену исключаемого e на c.
    На бюллетенях, временно поддерживающих c, поднимаем w ПЕРЕД c.
    Пробуем минимум перехода через границу в подсчёте и разные наборы
    исходных типов. Это эвристика, но каждый найденный исход проверен IRV.
    """
    rng = random.Random(seed)
    best = None
    checks = 0
    examined = 0
    for stage, row in enumerate(rounds):
        e = row['eliminated']
        if not e or original_winner not in row['alive']:
            continue
        alive = set(row['alive'])
        tally = row['tally']
        for c in row['alive']:
            if c in (e, original_winner) or tally[c] < tally[e]:
                continue
            examined += 1
            # Если при равенстве должен уйти c, достаточно достичь равенства.
            priorities = {v: i for i, v in enumerate(tie_order or [])}
            tie_c = (priorities.get(c, len(priorities)), c)
            tie_e = (priorities.get(e, len(priorities)), e)
            threshold = tally[c] - tally[e] + (0 if tie_c < tie_e else 1)
            if threshold < 1 or threshold > max_changes:
                continue
            donor = []
            for b, capacity in profiles.items():
                if next((x for x in b if x in alive), None) != c:
                    continue
                replacement = lift_above(b, original_winner, c)
                if replacement is None:
                    continue
                penalty = 0
                for competitor in alive - {original_winner, c}:
                    if _pair_support(b, original_winner, competitor) != original_winner and \
                       _pair_support(replacement, original_winner, competitor) == original_winner:
                        penalty += 1
                donor.append((penalty, -capacity, b, replacement, capacity))
            if sum(x[4] for x in donor) < threshold:
                continue
            for variant in range(3 + random_trials):
                if variant == 0:
                    order = sorted(donor, key=lambda x: (x[0], x[1], x[2]))
                elif variant == 1:
                    order = sorted(donor, key=lambda x: (-x[0], x[1], x[2]))
                elif variant == 2:
                    order = sorted(donor, key=lambda x: (x[1], x[0], x[2]))
                else:
                    order = donor[:]
                    rng.shuffle(order)
                required = threshold
                moves = []
                for penalty, _, b, replacement, capacity in order:
                    take = min(required, capacity)
                    if take:
                        moves.append((b, replacement, take))
                        required -= take
                    if required == 0:
                        break
                if required:
                    continue
                checks += 1
                found = _record(profiles, original_winner, moves, tie_order,
                                f'targeted-stage-{stage+1}', checks,
                                'Доказана верхняя граница, минимальность не доказана')
                if found and (best is None or found['k'] < best['k']):
                    best = found
                    best['pivot'] = {'round': stage+1, 'old_eliminated': e,
                                     'target_eliminated': c, 'threshold': threshold}
            # Можно менять лишь часть группы, но здесь ищется конкретная
            # граница переключения порядка исключения, не все сочетания.
    if best:
        best['checks'] = checks
        best['examined_transitions'] = examined
        return best
    return {'found': False, 'k': None, 'method': 'targeted', 'checks': checks,
            'examined_transitions': examined,
            'proof': 'Ничего не найдено направленным поиском; отсутствие не доказано'}


def grouped_search(profiles, winner, tie_order=None, max_changes=10000,
                   trials=300, seed=2026):
    """Дополнительные проверки: один тип профиля, k из критических значений
    и случайные смеси нескольких типов; НЕ исчерпывающий перебор.
    """
    rng = random.Random(seed)
    current, rounds = irv(profiles, tie_order)
    best = None
    checks = 0
    options = [(b, out) for b in profiles for out in all_lifts(b, winner)]
    if not options:
        return {'found': False, 'k': None, 'method': 'grouped', 'checks': 0,
                'proof': 'Нет допустимых повышений в бюллетенях'}
    for b, out in options:
        cap = min(profiles[b], max_changes)
        if cap <= 0:
            continue
        kvalues = {1, cap}
        for r in rounds:
            t = r['tally']
            # Изменение первого предпочтения на 1 может изменить
            # разницу между двумя кандидатами максимум на 2.
            for x in t.values():
                for y in t.values():
                    difference = abs(x-y)
                    for k in (difference-1, difference, difference+1,
                              difference//2, difference//2+1):
                        if 1 <= k <= cap:
                            kvalues.add(k)
        for k in sorted(kvalues):
            checks += 1
            candidate = _record(profiles, winner, [(b, out, k)], tie_order,
                                'single-profile-breakpoints', checks,
                                'Верхняя граница; проверены выбранные k одного типа')
            if candidate and (best is None or k < best['k']):
                best = candidate
    # Дополнительно пытаемся совместить 2--4 разных типа бюллетеней.
    for _ in range(trials):
        selected = rng.sample(options, min(rng.randint(2, 4), len(options)))
        used = Counter()
        moves = []
        budget = rng.randint(1, max_changes)
        for b, out in selected:
            limit = min(profiles[b] - used[b], budget)
            if limit < 1:
                continue
            amount = rng.randint(1, limit)
            moves.append((b, out, amount))
            used[b] += amount
            budget -= amount
            if budget == 0:
                break
        if not moves:
            continue
        checks += 1
        candidate = _record(profiles, winner, moves, tie_order,
                            'grouped-random', checks,
                            'Верхняя граница; эвристический поиск')
        if candidate and (best is None or candidate['k'] < best['k']):
            best = candidate
    if best:
        best['checks'] = checks
        return best
    return {'found': False, 'k': None, 'method': 'grouped', 'checks': checks,
            'proof': 'Ничего не найдено при проверенных изменениях; отсутствие не доказано'}


def find_violation(profiles, tie_order=None, max_changes=50000,
                   trials=60, exact_limit=11, seed=2026):
    winner, rounds = irv(profiles, tie_order)
    n = sum(profiles.values())
    if len({c for p in profiles for c in p}) <= 2:
        return {'found': False, 'k': None, 'method': 'theorem-two-candidates',
                'checks': 0, 'proof': 'При двух кандидатах IRV монотонен при выбранной модели', 'exact_minimum': True}
    if rounds[0]['winner'] is not None:
        return {'found': False, 'k': None, 'method': 'theorem-first-majority',
                'checks': 0, 'proof': 'Победитель имеет большинство уже в первом раунде; повышение не может его лишить большинства', 'exact_minimum': True}
    if n <= exact_limit and len({c for p in profiles for c in p}) <= 4:
        return exact_small(profiles, winner, tie_order, exact_limit)
    directed = targeted_search(profiles, winner, rounds, tie_order, max_changes,
                               random_trials=trials, seed=seed)
    backup = grouped_search(profiles, winner, tie_order,
                            max_changes=min(max_changes, 10000),
                            trials=max(30, trials), seed=seed)
    if directed['found'] and backup['found']:
        selected = min((directed, backup), key=lambda r: r['k'])
    elif directed['found'] or backup['found']:
        selected = directed if directed['found'] else backup
    else:
        selected = dict(directed)
        selected['method'] = 'targeted+grouped'
        selected['proof'] = 'Нарушение не найдено в пределах проведённого поиска; строгого вывода об отсутствии нет'
    selected['checks'] = directed['checks'] + backup['checks']
    selected['search_methods'] = [directed['method'], backup['method']]
    selected['max_changes'] = max_changes
    return selected
