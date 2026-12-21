"""Формирование LaTeX-вставки с результатами; внешние данные не выдумываются."""
from pathlib import Path


def tex(s):
    rep = {'\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$',
           '#': r'\#', '_': r'\_', '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}',
           '^': r'\textasciicircum{}'}
    return ''.join(rep.get(c, c) for c in str(s))


def fmt(n):
    return f'{n:,}'.replace(',', r'\,')


def ranked(ballot):
    return r' $\succ$ '.join(tex(x) for x in ballot) or r'\textit{пусто}'


def write_tex_results(state, destination):
    data = state['results']
    errors = state['errors']
    R = r' \\ \hline'
    t = [r'\subsection{Сводные результаты обработки}',
         'Результаты автоматически получены из CSV-файлов локальной программой. '
         'Они не вводились вручную.',
         f'Всего файлов: {fmt(state["files_requested"])}; успешно обработано: '
         f'{fmt(state["files_analyzed"])}; с ошибками: {fmt(len(errors))}; '
         f'найдено нарушений: {fmt(state["files_with_violation"])}.',
         r'\begingroup\footnotesize',
         r'\begin{longtable}{|p{6.4cm}|r|r|p{3.0cm}|}',
         r'\caption{Итоги по всем CSV-файлам}\label{tab:results-all}\\\hline',
         'Файл & Строк & Кандидатов & Результат' + R + r'\endfirsthead',
         r'\hline Файл & Строк & Кандидатов & Результат' + R + r'\endhead']
    for x in data:
        s = x['search']
        if s['found']:
            status = f'смена: {s["k"]} бюлл.'
        elif s.get('exact_minimum'):
            status = 'невозможно в модели'
        else:
            status = 'не обнаружено'
        short = x['file'][:50] + ('...' if len(x['file'])>50 else '')
        t.append(f'{tex(short)} & {fmt(x["rows"])} & {x["n_candidates"]} & {tex(status)}' + R)
    t += [r'\end{longtable}', r'\endgroup']
    if errors:
        t += [r'\paragraph{Ошибки чтения.}']
        for e in errors[:15]:
            t.append(r'\noindent\texttt{' + tex(e['file'][:70]) + '}: ' + tex(e['error'][:140]) + r'\par')
        if len(errors)>15:
            t.append('Дополнительные сообщения об ошибках сохранены в JSON.')
    if not data:
        t += ['Реальные данные не обработаны; делать количественные выводы невозможно.']
        Path(destination).write_text('\n\n'.join(t), encoding='utf-8')
        return
    focus = next((x for x in data if 'alaska_20220816_ushouse_special' in x['file'].casefold()),
                 next((x for x in data if x['search']['found']), data[0]))
    t += [r'\subsection{Подробный анализ одного файла}',
          r'Рассматривается файл \texttt{' + tex(focus['file']) + '}. '
          f'Количество строк: {fmt(focus["rows"])}; непустых бюллетеней: {fmt(focus["nonempty"])}; '
          f'пустых: {fmt(focus["empty"])}; неполных: {fmt(focus["partial"])}; '
          f'различных кандидатов/категорий: {focus["n_candidates"]}; '
          f'типов ранжирования: {fmt(focus["unique_profiles"])}.',
          'Столбцы предпочтений: ' + ', '.join(r'\texttt{' + tex(c) + '}' for c in focus['rank_columns']) + '.',
          r'\paragraph{Первоначальный IRV.}',
          r'Победитель: \textbf{' + tex(focus['winner_before']) + '}.',
          r'\begin{table}[htbp]\centering\small',
          r'\caption{Первые предпочтения}\begin{tabular}{|p{8cm}|r|}\hline',
          'Кандидат & Голоса' + R]
    for name, count in focus['first_preferences'].items():
        t.append(f'{tex(name)} & {fmt(count)}' + R)
    t += [r'\end{tabular}\end{table}',
          r'\begin{table}[htbp]\centering\small',
          r'\caption{Последовательность исходных раундов IRV}',
          r'\begin{tabular}{|r|p{6cm}|r|r|}\hline',
          'Раунд & Исключён / победил & Активные & Исчерпаны' + R]
    for i, round_ in enumerate(focus['rounds'], 1):
        what = round_['eliminated'] or ('Победитель: ' + round_['winner'])
        t.append(f'{i} & {tex(what)} & {fmt(round_["continuing"])} & {fmt(round_["exhausted"])}' + R)
    t += [r'\end{tabular}\end{table}',
          r'\begingroup\small',
          r'\begin{longtable}{|r|p{8cm}|r|}',
          r'\caption{Все поимённые подсчёты в раундах исходного IRV}\\\hline',
          'Раунд & Кандидат & Голоса' + R + r'\endfirsthead',
          r'\hline Раунд & Кандидат & Голоса' + R + r'\endhead']
    for i, row in enumerate(focus['rounds'], 1):
        for name, count in row['tally'].items():
            t.append(f'{i} & {tex(name)} & {fmt(count)}' + R)
    t += [r'\end{longtable}', r'\endgroup']
    if focus.get('published_first_preference_comparison'):
        t += [r'\paragraph{Сверка с опубликованными числами по Аляске.}',
              'Опубликованные значения относятся к трём основным кандидатам в исследовании; '
              'неполное совпадение возможно вследствие различной обработки нештатных отметок.',
              r'\begin{table}[htbp]\centering\small',
              r'\begin{tabular}{|p{4cm}|r|r|r|}\hline',
              'Кандидат & Публикация & Программа & Разница' + R]
        for item in focus['published_first_preference_comparison']:
            t.append(f'{tex(item["candidate"])} & {fmt(item["published"])} & {fmt(item["computed"])} & {fmt(item["computed"]-item["published"])}' + R)
        t += [r'\end{tabular}\end{table}']
    t += [r'\paragraph{Поиск нарушения монотонности.}']
    s = focus['search']
    if s['found']:
        t += [rf'Найдена смена победителя при изменении \textbf{{{fmt(s["k"])}}} бюллетеней '
              + r'(\textbf{' + f'{focus["relative_percent"]:.4f}' + r'\%} от учтённых). '
              + r'Новый победитель: \textbf{' + tex(s['winner_after']) + '}.',
              r'Режим поиска: \texttt{' + tex(s['method']) + '}. ' + tex(s['proof']) + '.',
              r'\begingroup\small',
              r'\begin{longtable}{|r|p{6.1cm}|p{6.1cm}|}',
              r'\caption{Изменённые профили бюллетеней}\label{tab:moves-real}\\\hline',
              'Число & Было & Стало' + R + r'\endfirsthead',
              r'\hline Число & Было & Стало' + R + r'\endhead']
        for src, dst, k in s['moves']:
            t.append(f'{fmt(k)} & {ranked(src)} & {ranked(dst)}' + R)
        t += [r'\end{longtable}', r'\endgroup',
              r'\begin{table}[htbp]\centering\small',
              r'\caption{Раунды IRV после повышения победителя}',
              r'\begin{tabular}{|r|p{7cm}|r|}\hline',
              'Раунд & Исключён / победил & Активные' + R]
        for i, round_ in enumerate(s['rounds_after'], 1):
            what = round_['eliminated'] or ('Победитель: ' + round_['winner'])
            t.append(f'{i} & {tex(what)} & {fmt(round_["continuing"])}' + R)
        t += [r'\end{tabular}\end{table}',
              r'\begingroup\small',
              r'\begin{longtable}{|r|p{8cm}|r|}',
              r'\caption{Все поимённые подсчёты в раундах после изменения}\\\hline',
              'Раунд & Кандидат & Голоса' + R + r'\endfirsthead',
              r'\hline Раунд & Кандидат & Голоса' + R + r'\endhead']
        for i, row in enumerate(s['rounds_after'], 1):
            for name, count in row['tally'].items():
                t.append(f'{i} & {tex(name)} & {fmt(count)}' + R)
        t += [r'\end{longtable}', r'\endgroup',
              'Корректность подтверждена повторным расчётом IRV, сохранением числа бюллетеней '
              'и проверкой того, что изменена только позиция исходного победителя. ' +
              ('Поскольку достаточно одного бюллетеня, глобальный минимум доказан.'
               if s.get('exact_minimum') else
               'Указанное число является доказанной верхней границей расстояния, но не обязательно минимумом.')]
    else:
        t += ['Нарушение не обнаружено в проведённом исследовании. ' + tex(s['proof']) + '.']
    t += [r'\subsection{Интерпретация численных результатов}',
          'В таблицах различаются найденная смена победителя, доказанная невозможность '
          'нарушения в данной модели и отсутствие контрпримера в ограниченном поиске. '
          'Величина процента определяется относительно числа непустых учтённых бюллетеней. '
          'По всем файлам доступны настройки и подробные расчёты в JSON и TSV.']
    Path(destination).write_text('\n\n'.join(t)+'\n', encoding='utf-8')
