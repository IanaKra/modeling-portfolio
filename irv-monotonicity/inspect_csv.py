"""Просмотр заголовков и 3 строк CSV без Excel: python inspect_csv.py filename.csv"""
import csv
from pathlib import Path
import sys
from rcv_core import guess_columns

HERE = Path(__file__).resolve().parent


def main():
    if len(sys.argv) < 2:
        print('Использование: python inspect_csv.py "имя_файла.csv"')
        return 2
    p = Path(sys.argv[1])
    if not p.exists():
        p = HERE/'dataverse_files'/sys.argv[1]
    if not p.is_file():
        print('Файл не найден:', p)
        return 2
    with p.open('r', encoding='utf-8-sig', newline='') as f:
        probe = f.read(8192)
        f.seek(0)
        try:
            sep = csv.Sniffer().sniff(probe, delimiters=',;\t').delimiter
        except csv.Error:
            sep = '\t' if probe.count('\t') > probe.count(',') else ','
        rd = csv.reader(f, delimiter=sep)
        header = next(rd)
        print('Файл:', p.name, 'Столбцов:', len(header))
        for i, col in enumerate(header, 1):
            print(f'{i:2} | {col}')
        try:
            guessed = guess_columns(header, p.name)
            print('Предположительные ранги:', guessed)
        except ValueError:
            print('Столбцы рангов не определены автоматически: настрой rank_overrides в config.json')
        for i in range(3):
            row = next(rd, None)
            if row is None:
                break
            print(f'\nЗапись {i + 1}:')
            for h, value in zip(header, row):
                print(f'  {h}: {value}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
