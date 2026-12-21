"""Запуск всего исследования: python analysis_main.py

Автоматически ищет CSV в ./dataverse_files, строит таблицы и текст для LaTeX.
Может работать на Windows в папке с русскими буквами. Нужен Python 3.10+.
"""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime
import csv
import json
from pathlib import Path
import re
import time
import traceback

from rcv_core import read_election, irv, apply_moves
from search_violation import find_violation
from report_builder import write_tex_results

ROOT = Path(__file__).resolve().parent


def load_settings(path: Path):
    default = {'skip_rule': 2, 'writein_mode': 'keep', 'tie_order': [],
               'rank_overrides': {'Alaska_20220816_USHouse_Special.csv': [9, 10, 11, 12]}}
    if not path.exists():
        return default
    config = json.loads(path.read_text(encoding='utf-8-sig'))
    default.update(config)
    return default


def to_jsonable(x):
    if isinstance(x, tuple):
        return list(x)
    if isinstance(x, list):
        return [to_jsonable(v) for v in x]
    if isinstance(x, dict):
        return {str(k): to_jsonable(v) for k, v in x.items()}
    if isinstance(x, Counter):
        return {str(k): v for k, v in x.items()}
    return x


def analyze_one(path, args, config):
    start = time.perf_counter()
    name = path.name
    ranks = config.get('rank_overrides', {}).get(name)
    election = read_election(path, columns_override=ranks,
                             skip_rule=config.get('skip_rule', 2),
                             writein_mode=config.get('writein_mode', 'keep'))
    winner, rounds = irv(election.profiles, config.get('tie_order') or None)
    search = find_violation(election.profiles, config.get('tie_order') or None,
                            max_changes=args.max_changes, trials=args.trials,
                            exact_limit=args.exact_limit, seed=args.seed)
    if search['found']:
        changed = apply_moves(election.profiles, search['moves'])
        repeated, repeated_rounds = irv(changed, config.get('tie_order') or None)
        assert repeated == search['winner_after'] and repeated != winner
        assert sum(changed.values()) == election.valid
        search['rounds_after'] = repeated_rounds
    result = {
        'file': name, 'file_bytes': path.stat().st_size,
        'columns': election.columns, 'rank_columns': election.ranks,
        'rows': election.rows, 'nonempty': election.valid,
        'empty': election.empty, 'partial': election.partial,
        'overvotes': election.overvotes, 'duplicates': election.duplicates,
        'skipped_marks': election.skipped, 'writein_marks': election.writeins,
        'candidates': election.candidates, 'n_candidates': len(election.candidates),
        'unique_profiles': len(election.profiles),
        'top_profiles': [{'ranking': list(ballot), 'count': count}
                         for ballot, count in election.profiles.most_common(12)],
        'winner_before': winner, 'rounds': rounds,
        'first_preferences': rounds[0]['tally'], 'search': search,
        'relative_percent': 100 * search['k'] / election.valid if search['found'] else None,
        'seconds': round(time.perf_counter()-start, 3),
        'settings': {'skip_rule': config.get('skip_rule', 2),
                     'writein_mode': config.get('writein_mode', 'keep'),
                     'tie_order': config.get('tie_order', []),
                     'max_changes': args.max_changes,
                     'trials': args.trials, 'seed': args.seed},
    }
    if name.lower().startswith('alaska_20220816_ushouse_special'):
        # Published three-candidate first-choice reference (Public Choice, 2026).
        reference = {'Peltola': 75819, 'Palin': 59010, 'Begich': 53834}
        first = rounds[0]['tally']
        result['published_first_preference_comparison'] = [
            {'candidate': key, 'published': value,
             'computed': sum(v for name_, v in first.items() if key.casefold() in name_.casefold()),
             'remark': 'Comparison may differ due to write-ins, invalid marks and modeling choices'}
            for key, value in reference.items()]
    return result


def main():
    parser = argparse.ArgumentParser(description='Анализ IRV и монотонности на CSV Harvard Dataverse')
    parser.add_argument('--data-dir', type=Path, default=ROOT/'dataverse_files')
    parser.add_argument('--out-dir', type=Path, default=ROOT)
    parser.add_argument('--file', help='Один файл CSV (имя или полный путь), если не нужно все')
    parser.add_argument('--max-files', type=int, default=0, help='0 означает все CSV')
    parser.add_argument('--max-changes', type=int, default=50000)
    parser.add_argument('--trials', type=int, default=60)
    parser.add_argument('--exact-limit', type=int, default=11)
    parser.add_argument('--seed', type=int, default=2026)
    parser.add_argument('--config', type=Path, default=ROOT/'config.json')
    args = parser.parse_args()
    if args.max_changes <= 0 or args.trials < 0:
        parser.error('max-changes должно быть положительным, trials неотрицательным')
    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)
    cfg = load_settings(args.config)
    if args.file:
        target = Path(args.file)
        if not target.exists():
            target = args.data_dir / args.file
        files = [target]
    else:
        files = sorted((p for p in args.data_dir.rglob('*') if p.is_file() and p.suffix.lower() == '.csv'), key=lambda p: (p.name.lower().startswith('alaska_20220816_ushouse_special') is False, str(p).lower()))
        if args.max_files:
            files = files[:args.max_files]
    if not files:
        print('Не найдено CSV! Положи архив Harvard в:', args.data_dir)
        return 2
    print(f'Найдено файлов: {len(files)}; папка: {args.data_dir}', flush=True)
    results = []
    errors = []
    for index, path in enumerate(files, start=1):
        print(f'[{index}/{len(files)}] {path.name}', flush=True)
        if not path.is_file():
            errors.append({'file': path.name, 'error': 'Файл отсутствует'})
            continue
        try:
            info = analyze_one(path, args, cfg)
            results.append(info)
            slug = f'computed_{index:03d}_' + re.sub('[^a-zA-Z0-9_-]', '_', path.stem)[:70]
            (out/f'{slug}.json').write_text(json.dumps(to_jsonable(info), indent=2, ensure_ascii=False), encoding='utf-8')
            s = info['search']
            print(f'    бюллетеней={info["rows"]}, кандидатов={info["n_candidates"]}, победитель={info["winner_before"]}')
            print(f'    нарушение={"ДА" if s["found"] else "НЕ НАЙДЕНО"}; k={s["k"]}; проверок={s["checks"]}; {info["seconds"]} сек', flush=True)
        except Exception as ex:
            errors.append({'file': path.name, 'error': f'{type(ex).__name__}: {ex}'})
            print(f'    ОШИБКА: {type(ex).__name__}: {ex}', flush=True)
    state = {'date': datetime.now().isoformat(timespec='seconds'),
             'files_requested': len(files), 'files_analyzed': len(results),
             'files_with_violation': sum(bool(r['search']['found']) for r in results),
             'search_parameters': {'max_changes': args.max_changes, 'trials': args.trials,
                                   'exact_limit': args.exact_limit, 'seed': args.seed},
             'results': results, 'errors': errors}
    (out/'all_results.json').write_text(json.dumps(to_jsonable(state), indent=2, ensure_ascii=False), encoding='utf-8')
    with (out/'results_summary.tsv').open('w', encoding='utf-8-sig', newline='') as fh:
        writer = csv.writer(fh, delimiter='\t')
        writer.writerow(['Файл', 'Записи', 'Учитываемые', 'Кандидаты',
                         'Победитель', 'Нарушение найдено', 'Изменений', 'Доля %',
                         'Метод', 'Точный минимум'])
        for r in results:
            s = r['search']
            writer.writerow([r['file'], r['rows'], r['nonempty'], r['n_candidates'],
                             r['winner_before'], int(s['found']),
                             s.get('k') or '',
                             f'{r["relative_percent"]:.6f}' if s['found'] else '',
                             s['method'], 'ДА' if s.get('exact_minimum') else 'НЕТ'])
    write_tex_results(state, out/'auto_results.tex')
    print('\nГотово:', out/'all_results.json', out/'results_summary.tsv', out/'auto_results.tex')
    print(f'Успешно: {len(results)}, ошибок: {len(errors)}, найденных нарушений: {state["files_with_violation"]}')
    if errors:
        print('Ошибки есть в all_results.json. Проверь конфигурацию столбцов в config.json.')
    return 0 if results else 1


if __name__ == '__main__':
    raise SystemExit(main())
