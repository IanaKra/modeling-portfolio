# -*- coding: utf-8 -*-
"""Пошаговое решение транспортной задачи с верхними ограничениями x_ij <= d_ij.

Консольная версия: выводит полный журнал решения прямо в терминал.
Решение строится ограниченным транспортным симплекс-методом: начальный план,
фиктивные узлы, epsilon-базис, потенциалы, оценки, циклы и перераспределения.

Внимание о знаках оценок. Здесь delta_ij = u_i + c_ij - v_j,
а потенциалы связаны равенством v_j = u_i + c_ij на базисных клетках.
Для задачи МИНИМИЗАЦИИ правильные условия оптимальности такие:
  x=0 (нижняя граница): delta >= 0;
  x=d (верхняя/насыщенная граница): delta <= 0.
Это следует из знака изменения целевой функции при допустимом движении по циклу.
"""
from __future__ import annotations
import math
import json
import textwrap
from pathlib import Path
from collections import deque

# ================================================================
# ИСХОДНЫЕ ДАННЫЕ: МЕНЯЙТЕ ТОЛЬКО ЭТОТ БЛОК
# ================================================================
USE_DATA_FROM_CODE = True  # True — данные ниже; False — спросить их в терминале

# Демонстрационный пример: он специально показывает фиктивные узлы и несколько циклов.
# Замени числа на свои; если пропускная способность не ограничена, пиши math.inf.
DATA_M = 4
DATA_N = 5
DATA_A = [50, 20, 30, 40]
DATA_A_EPS = [5, 5, 5, 5]
DATA_B = [15, 30, 65, 20, 10]
DATA_B_EPS = [1, 1, 1, 1, 16]
DATA_C = [
    [14, 10, 2, 5, 5],
    [11, 5, 4, 11, 3],
    [9, 8, 12, 1, 18],
    [1, 4, 9, 17, 18],
]
DATA_D = [
    [15, 35, 14, 10, 10],
    [8, 4, 20, 12, 18],
    [10, 7, 32, 20, 14],
    [8, 4, 16, 20, 17],
]
# ================================================================

TOL = 1e-8
MAX_ITERATIONS = 10000


def fmt(x, digits=7):
    if x is None:
        return "—"
    if isinstance(x, str):
        return x
    x = float(x)
    if math.isinf(x):
        return "inf"
    if abs(x) < TOL:
        return "0"
    if abs(x - round(x)) < TOL:
        return str(int(round(x)))
    return f"{x:.{digits}g}"


def fmt_pair(value, eps=0.0):
    """Format value + eps*epsilon as value/eps, e.g. 50/5."""
    value = 0.0 if abs(value) < TOL else float(value)
    eps = 0.0 if abs(eps) < TOL else float(eps)
    if abs(eps) < TOL:
        return fmt(value)
    return f"{fmt(value)}/{fmt(eps)}"


def pair_zero(p):
    return abs(p[0]) < TOL and abs(p[1]) < TOL


def pair_cmp(p, q):
    """Lexicographic comparison for infinitesimal pairs (a + b*epsilon)."""
    if p[0] < q[0] - TOL: return -1
    if p[0] > q[0] + TOL: return 1
    if p[1] < q[1] - TOL: return -1
    if p[1] > q[1] + TOL: return 1
    return 0


def pair_equal(p, q):
    return pair_cmp(p, q) == 0


def pair_sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


def pair_add2(p, q):
    return (p[0] + q[0], p[1] + q[1])


def tex_escape(s: str) -> str:
    return (str(s).replace("\\", r"\textbackslash{}")
            .replace("&", r"\&").replace("%", r"\%")
            .replace("$", r"\$").replace("#", r"\#")
            .replace("_", r"\_").replace("{", r"\{")
            .replace("}", r"\}"))


def log_add(logs, message=""):
    logs.append(str(message))


def read_int(prompt, minimum=1):
    while True:
        try:
            v = int(input(prompt).strip())
            if v < minimum:
                print(f"Введите целое число не меньше {minimum}.")
                continue
            return v
        except ValueError:
            print("Нужно ввести целое число.")


def read_vector(name, size):
    while True:
        raw = input(f"{name}, {size} чисел через пробел: ").replace(",", ".").split()
        try:
            vals = [float(z) for z in raw]
            if len(vals) != size or any(not math.isfinite(z) or z < 0 for z in vals):
                print(f"Нужно ввести {size} неотрицательных конечных чисел.")
                continue
            return vals
        except ValueError:
            print("Не удалось прочитать числа. Пример: 10 20 30")


def read_matrix(name, rows, cols, allow_inf=False):
    out = []
    print(f"Матрица {name}: введите {rows} строк(и), по {cols} чисел в каждой.")
    for i in range(rows):
        while True:
            raw = input(f"{name}, строка {i+1}: ").replace(",", ".").split()
            try:
                vals = []
                for z in raw:
                    if allow_inf and z.lower() in {"inf", "infinity", "беск", "бесконечно"}:
                        vals.append(math.inf)
                    else:
                        vals.append(float(z))
                if len(vals) != cols or any(math.isnan(z) or z < 0 for z in vals):
                    print(f"Нужно ввести {cols} неотрицательных чисел.")
                    continue
                if not allow_inf and any(not math.isfinite(z) for z in vals):
                    print("Здесь должны быть конечные числа.")
                    continue
                out.append(vals)
                break
            except ValueError:
                print("Ошибка числа. Для бесконечной D можно вводить inf.")
    return out


def matrix_text(matrix, row_labels, col_labels):
    if not matrix:
        return "(пусто)"
    widths = [max(7, max(len(str(x)) for x in [""] + col_labels))]
    for j in range(len(matrix[0])):
        widths.append(max(7, len(col_labels[j]), max(len(fmt(matrix[i][j])) for i in range(len(matrix)))))
    head = " ".join(["".rjust(widths[0])] + [col_labels[j].rjust(widths[j+1]) for j in range(len(col_labels))])
    lines = [head]
    for i, row in enumerate(matrix):
        lines.append(row_labels[i].rjust(widths[0]) + " " + " ".join(fmt(row[j]).rjust(widths[j+1]) for j in range(len(row))))
    return "\n".join(lines)


def data_table(title, headers, rows):
    """Encode arbitrary structured rows for table-only reports."""
    payload = {
        "title": str(title),
        "headers": [str(x) for x in headers],
        "rows": [[str(x) for x in row] for row in rows],
    }
    return "@@DATA_TABLE@@" + json.dumps(payload, ensure_ascii=False)


def render_ascii_data_table(data):
    headers=[str(x) for x in data["headers"]]
    rows=[[str(x) for x in row] for row in data["rows"]]
    n=len(headers)
    max_widths=[max([len(headers[j])] + [len(row[j]) for row in rows]) if rows else len(headers[j]) for j in range(n)]
    # Keep tables manageable in a plain-text editor; wrap instead of truncating.
    widths=[min(max(8, w), 22 if n>=7 else 34) for w in max_widths]
    border="+"+"+".join("-"*(w+2) for w in widths)+"+"
    out=[border]
    total=sum(widths)+3*n-1
    title=str(data.get("title", ""))
    if title:
        out.append("| "+title.center(total-2)+" |")
        out.append(border)
    out.append("| "+" | ".join(headers[j][:widths[j]].ljust(widths[j]) for j in range(n))+" |")
    out.append(border)
    for row in rows:
        wrapped=[textwrap.wrap(row[j], width=widths[j], break_long_words=True, break_on_hyphens=False) or [""] for j in range(n)]
        height=max(len(x) for x in wrapped)
        for k in range(height):
            out.append("| "+" | ".join((wrapped[j][k] if k<len(wrapped[j]) else "").ljust(widths[j]) for j in range(n))+" |")
    out.append(border)
    return "\n".join(out)


def render_tex_data_table(data):
    headers=[str(x) for x in data["headers"]]
    rows=[[str(x) for x in row] for row in data["rows"]]
    n=len(headers)
    # Equal flexible columns make wide step tables readable without overflowing the page.
    colspec="|"+"X|"*n
    out=[r"\begin{center}", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}", r"\renewcommand{\arraystretch}{1.12}",
         r"\begin{tabularx}{\textwidth}{"+colspec+"}",r"\hline"]
    title=str(data.get("title", ""))
    if title:
        out.append(r"\multicolumn{"+str(n)+r"}{|c|}{\textbf{"+tex_escape(title)+r"}} \\\hline")
    out.append(" & ".join(r"\textbf{"+tex_escape(h).replace("Δ", r"$\Delta$").replace("ε", r"$\varepsilon$").replace("Σ", r"$\sum$") +"}" for h in headers)+r" \\\hline")
    def cell(v):
        z=tex_escape(v)
        z=z.replace("∞",r"$\infty$").replace("Δ",r"$\Delta$").replace("ε",r"$\varepsilon$").replace("Σ",r"$\sum$").replace("−","-").replace("→",r"$\rightarrow$").replace("->",r"$\rightarrow$")
        return z
    for row in rows:
        out.append(" & ".join(cell(v) for v in row)+r" \\\hline")
    out.extend([r"\end{tabularx}",r"\end{center}"])
    return "\n".join(out)

def grid_table_text(title, matrix, row_labels, col_labels, formatter=fmt):
    """Encode a matrix as a marker rendered later as a real bordered table."""
    data = {
        "title": title,
        "headers": ["" ] + [str(z) for z in col_labels],
        "rows": [[str(row_labels[i])] + [str(formatter(matrix[i][j])) for j in range(len(col_labels))]
                 for i in range(len(row_labels))],
    }
    return "@@GRID_TABLE@@" + json.dumps(data, ensure_ascii=False)


def render_ascii_grid_table(data):
    headers = [str(x) for x in data["headers"]]
    rows = [[str(x) for x in row] for row in data["rows"]]
    allrows = [headers] + rows
    widths = [max(3, max(len(row[j]) for row in allrows)) for j in range(len(headers))]
    title = str(data.get("title", ""))
    border = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    lines=[]
    if title:
        lines.append(border)
        lines.append("| " + title.center(sum(widths)+3*(len(widths)-1)) + " |")
    lines.append(border)
    for ridx,row in enumerate(allrows):
        lines.append("| " + " | ".join(str(row[j]).ljust(widths[j]) for j in range(len(widths))) + " |")
        if ridx == 0:
            lines.append(border)
    lines.append(border)
    return "\n".join(lines)


def render_ascii_info_table(items):
    """Represent a block of notes as a compact two-column table, never as prose."""
    rows=[]
    for item in items:
        text=str(item).strip()
        if not text or set(text) <= {"=", "-"}:
            continue
        if text.startswith("@@"):
            continue
        # Compact headings/formulas into a parameter and a value column.
        if ":" in text:
            key, value = text.split(":", 1)
            key = key.strip()
            value = value.strip()
        elif " = " in text:
            key, value = text.split(" = ", 1)
            key = key.strip()
            value = value.strip()
        else:
            key, value = "Шаг", text
        rows.append((key, value))
    if not rows:
        return ""
    w1=max(len("Показатель"), min(34, max(len(k) for k,v in rows)))
    w2=84
    border="+"+"-"*(w1+2)+"+"+"-"*(w2+2)+"+"
    out=[border, f"| {'Показатель'.ljust(w1)} | {'Значение'.ljust(w2)} |", border]
    for k,v in rows:
        left=textwrap.wrap(k, width=w1, break_long_words=True, break_on_hyphens=False) or [""]
        right=textwrap.wrap(v, width=w2, break_long_words=True, break_on_hyphens=False) or [""]
        height=max(len(left),len(right))
        for idx in range(height):
            lk=left[idx] if idx<len(left) else ""
            rv=right[idx] if idx<len(right) else ""
            out.append(f"| {lk.ljust(w1)} | {rv.ljust(w2)} |")
    out.append(border)
    return "\n".join(out)


def render_tex_grid_table(data):
    headers=[str(x) for x in data["headers"]]
    rows=[[str(x) for x in row] for row in data["rows"]]
    n=len(headers)
    spec="|p{2.0cm}|" + "".join("p{"+f"{min(3.0, max(1.35, 11.2/max(1,n-1))):.2f}"+"cm}|" for _ in headers[1:])
    out=[r"\begin{center}", r"\small", r"\setlength{\tabcolsep}{4pt}", r"\renewcommand{\arraystretch}{1.15}"]
    if data.get("title"):
        out.append(r"\textbf{"+tex_escape(data["title"])+r"}\par\smallskip")
    out.append(r"\begin{tabular}{"+spec+"}")
    out.append(r"\hline")
    def tex_cell(value):
        value = str(value)
        escaped = tex_escape(value)
        escaped = escaped.replace("∞", r"$\infty$")
        escaped = escaped.replace("Δ", r"$\Delta$")
        escaped = escaped.replace("ε", r"$\varepsilon$")
        escaped = escaped.replace("−", "-")
        return escaped
    out.append(" & ".join(r"\centering\arraybackslash " + tex_cell(x) for x in headers) + r" \\\hline")
    for row in rows:
        out.append(" & ".join(r"\raggedright\arraybackslash " + tex_cell(x) for x in row) + r" \\\hline")
    out.extend([r"\end{tabular}", r"\end{center}"])
    return "\n".join(out)


def render_tex_info_table(items):
    rows=[]
    for item in items:
        text=str(item).strip()
        if not text or set(text) <= {"=", "-"} or text.startswith("@@"):
            continue
        if ":" in text:
            key, value=text.split(":",1)
            key, value=key.strip(), value.strip()
        elif " = " in text:
            key, value=text.split(" = ",1)
            key, value=key.strip(), value.strip()
        else:
            key, value="Шаг", text
        rows.append((key,value))
    if not rows:
        return ""
    out=[r"\begin{center}", r"\small", r"\begin{tabularx}{\textwidth}{|p{0.28\textwidth}|X|}", r"\hline",
         r"\textbf{Показатель} & \textbf{Значение} \\\hline"]
    for key,value in rows:
        out.append(tex_escape(key)+" & "+tex_escape(value)+r" \\\hline")
    out.extend([r"\end{tabularx}",r"\end{center}"])
    return "\n".join(out)

def matrix_plan_text(X, D, basis, row_labels, col_labels, eps_cells=None, C=None, u=None, v=None, row_targets=None, col_targets=None, X_eps=None, row_targets_eps=None, col_targets_eps=None):
    """Serialize a transportation table: c in the upper-right corner, x lower-left, D lower-right."""
    eps_cells = set(eps_cells or [])
    basis = set(basis or [])
    R, S = len(X), len(X[0])
    cells = []
    if X_eps is None:
        X_eps = [[0.0]*S for _ in range(R)]
    for i in range(R):
        row = []
        for j in range(S):
            x, xe, d = X[i][j], X_eps[i][j], D[i][j]
            is_eps = (i, j) in eps_cells and abs(x) <= TOL and abs(xe) <= TOL
            is_basic = (i, j) in basis
            is_saturated = math.isfinite(d) and abs(x-d) <= TOL and abs(xe) <= TOL
            xs = "0+ε" if is_eps else fmt_pair(x, xe)
            # Display the penalty symbolically; the numeric M is used internally by the algorithm.
            if C is None:
                cs = "—"
            elif i == R-1 and j == S-1:
                cs = "0"
            elif i == R-1 or j == S-1:
                cs = "M"
            else:
                cs = fmt(C[i][j])
            ds = "∞" if math.isinf(d) else fmt(d)
            row.append({
                "x": xs,
                "c": cs,
                "d": ds,
                "basis": is_basic,
                "saturated": is_saturated,
                "epsilon": is_eps,
            })
        cells.append(row)
    data = {
        "rows": list(row_labels), "cols": list(col_labels), "cells": cells,
        "a": [fmt_pair(row_targets[i], row_targets_eps[i] if row_targets_eps is not None else 0.0) for i in range(R)] if row_targets is not None else [""]*R,
        "b": [fmt_pair(col_targets[j], col_targets_eps[j] if col_targets_eps is not None else 0.0) for j in range(S)] if col_targets is not None else [""]*S,
        "u": [fmt(z) for z in u] if u is not None else [""]*R,
        "v": [fmt(z) for z in v] if v is not None else [""]*S,
    }
    return "@@PLAN_TABLE@@" + json.dumps(data, ensure_ascii=False)


def render_text_plan_table(data):
    """Render as a boxed ASCII table; only numbers appear in the three cell corners (no c=/x=/D=)."""
    rows, cols, cells = data["rows"], data["cols"], data["cells"]
    R, S = len(rows), len(cols)

    def shown_x(q):
        value = q["x"]
        if q.get("basis"):
            return f"[{value}]"
        if q.get("saturated"):
            return f"_{value}_"
        return value

    def header(j):
        label = cols[j]
        return f"{label} (v={data['v'][j]})" if data["v"][j] else label

    cellw = []
    for j in range(S):
        width = max(7, len(header(j)))
        for i in range(R):
            q = cells[i][j]
            xv = shown_x(q)
            # bottom line contains x on the left and D on the right
            width = max(width, len(q["c"]), len(xv) + len(q["d"]) + 2)
        cellw.append(width + 2)
    left_labels = []
    for i in range(R):
        label = rows[i]
        if data["a"][i]:
            label += f"  A={data['a'][i]}"
        left_labels.append(label)
    leftw = max(15, max([len("Строка / запас")] + [len(z) for z in left_labels]))
    uw = max(5, max([len("u_i")] + [len(z) + 2 for z in data["u"]]))
    border = "=" + "=" * leftw + "=" + "=".join("=" * w for w in cellw) + "=" + "=" * uw + "="
    header_line = "|" + "Строка / запас".center(leftw) + "|" + "|".join(header(j).center(cellw[j]) for j in range(S)) + "|" + "u_i".center(uw) + "|"
    title_row = "|" + "ТАБЛИЦА ПЛАНА".center(leftw + sum(cellw) + uw + S + 1) + "|"
    lines = [border, title_row, border, header_line, border]
    for i in range(R):
        # Upper corner: cost, aligned to the right.
        prefix = "|" + left_labels[i].ljust(leftw) + "|"
        top_vals = [cells[i][j]["c"].rjust(cellw[j]) for j in range(S)]
        lines.append(prefix + "|".join(top_vals) + "|" + "".center(uw) + "|")
        # Lower corners: x at left, D at right. No c=/x=/D= labels.
        bottom_vals = []
        for j in range(S):
            q = cells[i][j]
            xv = shown_x(q)
            inner = xv + " " * max(1, cellw[j] - len(xv) - len(q["d"])) + q["d"]
            bottom_vals.append(inner.ljust(cellw[j]))
        upot = ("u=" + data["u"][i]) if data["u"][i] else ""
        lines.append("|" + "".ljust(leftw) + "|" + "|".join(bottom_vals) + "|" + upot.center(uw) + "|")
        lines.append(border)
    footer = ["Потребность B_j".center(leftw)] + [data["b"][j].center(cellw[j]) for j in range(S)] + ["".center(uw)]
    lines.append("|" + "|".join(footer) + "|")
    lines.append(border)
    return "\n".join(lines)


def render_tex_plan_table(data):
    """LaTeX table with c upper-right, x lower-left, D lower-right in each cell."""
    rows, cols, cells = data["rows"], data["cols"], data["cells"]

    def esc(z):
        return tex_escape(str(z))

    def mval(z):
        z = str(z)
        if z in {"∞", "inf"}:
            return r"\infty"
        return esc(z)

    def xmath(q):
        value = str(q["x"])
        if value == "0+ε":
            result = r"0+\varepsilon"
        else:
            result = esc(value)
        if q.get("saturated"):
            result = r"\overline{" + result + "}"
        if q.get("basis"):
            result = r"\boxed{" + result + "}"
        return result

    n = len(cols)
    parts = [r"\begin{center}", r"\small", r"\setlength{\tabcolsep}{3pt}", r"\renewcommand{\arraystretch}{1.12}"]
    cell_cm = max(1.15, min(2.2, 10.5 / max(1, n)))
    colspec = r"|p{2.15cm}|" + "".join(f"p{{{cell_cm:.2f}cm}}|" for _ in cols) + r"p{1.0cm}|"
    parts.append(r"\resizebox{\textwidth}{!}{%")
    parts.append(r"\begin{tabular}{" + colspec + "}")
    parts.append(r"\hline")
    head = [r"\shortstack{Строка / запас}"]
    for j, label in enumerate(cols):
        if data["v"][j]:
            sub = r"\\ $v=" + esc(data["v"][j]) + r"$"
        else:
            sub = ""
        head.append(r"\centering\arraybackslash \shortstack{" + esc(label) + sub + "}")
    head.append(r"$u_i$")
    parts.append(" & ".join(head) + r" \\\hline")
    for i, label in enumerate(rows):
        if data["a"][i]:
            label_text = r"\shortstack{" + esc(label) + r"\\ $A=" + esc(data["a"][i]) + r"$}"
        else:
            label_text = esc(label)
        row = [r"\raggedright\arraybackslash " + label_text]
        for j in range(n):
            q = cells[i][j]
            # Upper-right corner: c. Lower row: x left, D right.
            top = r"\makebox[\linewidth][r]{\scriptsize $" + mval(q["c"]) + r"$}"
            bottom = r"\makebox[\linewidth][l]{\small $" + xmath(q) + r"$\hfill\scriptsize $" + mval(q["d"]) + r"$}"
            inner = (r"\begin{minipage}[c][1.12cm][t]{\linewidth}\vspace{2pt}" + top + r"\par\vfill " + bottom + r"\end{minipage}")
            row.append(inner)
        row.append((r"$u=" + esc(data["u"][i]) + r"$") if data["u"][i] else "")
        parts.append(" & ".join(row) + r" \\\hline")
    footer = [r"\shortstack{Потребность\\ $B_j$}"] + [r"$" + esc(data["b"][j]) + r"$" for j in range(n)] + [""]
    parts.append(" & ".join(footer) + r" \\\hline")
    parts.extend([r"\end{tabular}%", r"}", r"\end{center}"])
    return "\n".join(parts)

def render_log_text(logs):
    """Create a report made only of boxed tables."""
    out=[]
    block=[]
    def flush():
        if block:
            rendered=render_ascii_info_table(block)
            if rendered:
                out.append(rendered)
            block.clear()
    for item in logs:
        if item.startswith("@@PLAN_TABLE@@"):
            flush()
            out.append(render_text_plan_table(json.loads(item[len("@@PLAN_TABLE@@"):])) )
        elif item.startswith("@@GRID_TABLE@@"):
            flush()
            out.append(render_ascii_grid_table(json.loads(item[len("@@GRID_TABLE@@"):])) )
        elif item.startswith("@@ITERATION_HEADING@@"):
            flush()
            out.append(item[len("@@ITERATION_HEADING@@"):])
        elif item.startswith("@@FINAL_COST@@"):
            flush()
            out.append(item[len("@@FINAL_COST@@"):])
        elif item.startswith("@@TEXT_BLOCK@@"):
            flush()
            out.append(item[len("@@TEXT_BLOCK@@"):])
        elif item.startswith("@@DATA_TABLE@@"):
            flush()
            out.append(render_ascii_data_table(json.loads(item[len("@@DATA_TABLE@@"):])) )
        elif item.strip():
            block.append(item)
        else:
            flush()
    flush()
    return out


def find_path(basis, R, S, start, goal):
    adj = [[] for _ in range(R+S)]
    for i, j in basis:
        a, b = i, R+j
        adj[a].append((b, (i, j)))
        adj[b].append((a, (i, j)))
    q = deque([start])
    prev = {start: None}
    via = {}
    while q:
        v = q.popleft()
        if v == goal:
            break
        for nxt, cell in adj[v]:
            if nxt not in prev:
                prev[nxt] = v
                via[nxt] = cell
                q.append(nxt)
    if goal not in prev:
        return None
    edges = []
    cur = goal
    while cur != start:
        edges.append(via[cur])
        cur = prev[cur]
    edges.reverse()
    return edges


def basis_tree_from_plan(X, D, logs, row_labels, col_labels, X_eps=None):
    R, S = len(X), len(X[0])
    if X_eps is None:
        X_eps = [[0.0]*S for _ in range(R)]
    parent = list(range(R+S))
    def find(v):
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra == rb:
            return False
        parent[rb] = ra
        return True
    basis = []
    # Positive flow strictly between bounds is required to be basic.
    for i in range(R):
        for j in range(S):
            xpair = (X[i][j], X_eps[i][j])
            below_upper = math.isinf(D[i][j]) or pair_cmp(xpair, (D[i][j], 0.0)) < 0
            if pair_cmp(xpair, (0.0, 0.0)) > 0 and below_upper:
                if union(i, R+j):
                    basis.append((i, j))
                else:
                    log_add(logs, f"Внимание: положительные внутренние клетки содержат цикл около x[{i+1},{j+1}].")
                    basis.append((i, j))
    # Complete a spanning tree. First add genuine epsilon cells at lower bound,
    # then (only if needed) cells already at their upper bound, and finally fixed
    # D=0 cells. A bounded-variable transportation basis may contain a degenerate
    # basic variable at a bound; such a cell is never considered as entering.
    eps = []
    cell_order = [(i, j) for i in range(R) for j in range(S)]
    # Prefer the intersection of the last (fictitious) row and column as a zero epsilon basis cell.
    preferred = (R-1, S-1)
    cell_order = [preferred] + [cell for cell in cell_order if cell != preferred]
    for mode in ("lower", "upper", "fixed"):
        for i, j in cell_order:
            if len(basis) >= R+S-1:
                break
            if (i, j) in basis:
                continue
            x, xe, d = X[i][j], X_eps[i][j], D[i][j]
            xp = (x, xe)
            if mode == "lower":
                eligible_edge = pair_zero(xp) and d > TOL
            elif mode == "upper":
                eligible_edge = d > TOL and math.isfinite(d) and pair_equal(xp, (d, 0.0))
            else:
                eligible_edge = d <= TOL and pair_zero(xp)
            if not eligible_edge:
                continue
            if union(i, R+j):
                basis.append((i, j))
                if pair_zero((x, xe)) and D[i][j] > TOL:
                    eps.append((i, j))
        if len(basis) >= R+S-1:
            break
    if len(basis) != R+S-1:
        raise RuntimeError("Не удалось построить связный базис: проверьте нулевые пропускные способности D.")
    log_add(logs, f"Базис построен: число базисных клеток = {len(basis)} = m+n-1.")
    log_add(logs, "Нулевые базисные клетки epsilon: " + (", ".join(f"x[{i+1},{j+1}]" for i,j in eps) if eps else "нет"))
    fixed = [(i,j) for i,j in basis if D[i][j] <= TOL]
    if fixed:
        log_add(logs, "Базисные фиксированные клетки D=0 (служат только для связности; не могут входить в цикл): " + ", ".join(f"x[{i+1},{j+1}]" for i,j in fixed))
    return basis


def potentials(C, basis):
    R, S = len(C), len(C[0])
    u = [None]*R
    v = [None]*S
    u[0] = 0.0
    changed = True
    while changed:
        changed = False
        for i, j in basis:
            if u[i] is not None and v[j] is None:
                v[j] = u[i] + C[i][j]
                changed = True
            elif v[j] is not None and u[i] is None:
                u[i] = v[j] - C[i][j]
                changed = True
    if any(z is None for z in u) or any(z is None for z in v):
        raise RuntimeError("Базис не связен: невозможно вычислить все потенциалы.")
    return u, v



def symbolic_cost_pair(i, j, C, row_labels, col_labels):
    """Represent c_ij as (coefficient of M, constant part) for report-only display."""
    is_dummy_row = i == len(row_labels)-1
    is_dummy_col = j == len(col_labels)-1
    if is_dummy_row and is_dummy_col:
        return (0, 0.0)
    if is_dummy_row or is_dummy_col:
        return (1, 0.0)
    return (0, float(C[i][j]))


def pair_add(p, q, sign=1):
    return (p[0] + sign*q[0], p[1] + sign*q[1])


def symbolic_expr(pair):
    coef, const = pair
    coef = int(round(coef))
    const = 0.0 if abs(const) < TOL else float(const)
    if coef == 0:
        return fmt(const)
    if abs(coef) == 1:
        mpart = "M" if coef > 0 else "-M"
    else:
        mpart = f"{coef}M"
    if abs(const) < TOL:
        return mpart
    cpart = fmt(abs(const))
    return f"{mpart} {'+' if const > 0 else '-'} {cpart}"


def symbolic_potentials(C, basis, row_labels, col_labels):
    """Compute symbolic potentials using M instead of its large numeric penalty."""
    R, S = len(C), len(C[0])
    u = [None]*R
    v = [None]*S
    u[0] = (0, 0.0)
    changed = True
    while changed:
        changed = False
        for i, j in basis:
            cij = symbolic_cost_pair(i, j, C, row_labels, col_labels)
            if u[i] is not None and v[j] is None:
                v[j] = pair_add(u[i], cij)
                changed = True
            elif v[j] is not None and u[i] is None:
                u[i] = pair_add(v[j], cij, sign=-1)
                changed = True
    if any(z is None for z in u) or any(z is None for z in v):
        raise RuntimeError("Базис не связен: невозможно вычислить символические потенциалы.")
    return [symbolic_expr(z) for z in u], [symbolic_expr(z) for z in v]


def symbolic_reduced_costs(C, u_labels, v_labels, row_labels, col_labels):
    """Symbolic reduced costs u_i + c_ij - v_j, for compact report display."""
    # Reconstruct each potential expression as a pair; this helper is kept separate
    # from the numerical reduced costs used for choosing pivots.
    def parse(expr):
        expr = str(expr).replace(" ", "")
        if "M" not in expr:
            return (0, float(expr))
        left, *tail = expr.split("M")
        if left in ("", "+"):
            coef = 1
        elif left == "-":
            coef = -1
        else:
            coef = int(left)
        rest = "M".join(tail)
        const = float(rest) if rest else 0.0
        return (coef, const)
    u_pairs = [parse(z) for z in u_labels]
    v_pairs = [parse(z) for z in v_labels]
    R, S = len(C), len(C[0])
    return [[symbolic_expr(pair_add(pair_add(u_pairs[i], symbolic_cost_pair(i, j, C, row_labels, col_labels)), v_pairs[j], sign=-1))
             for j in range(S)] for i in range(R)]

def objective(C, X):
    return sum(C[i][j]*X[i][j] for i in range(len(X)) for j in range(len(X[0])))


def prepare_input(logs):
    if USE_DATA_FROM_CODE:
        m, n = DATA_M, DATA_N
        a, b = list(map(float, DATA_A)), list(map(float, DATA_B))
        a_eps = list(map(float, DATA_A_EPS)) if len(DATA_A_EPS) == len(DATA_A) else [0.0]*len(DATA_A)
        b_eps = list(map(float, DATA_B_EPS)) if len(DATA_B_EPS) == len(DATA_B) else [0.0]*len(DATA_B)
        C, D = [list(map(float, row)) for row in DATA_C], [list(map(float, row)) for row in DATA_D]
        log_add(logs, "Используются данные из блока ВВОДНЫЕ ДАННЫЕ в начале main.py.")
    else:
        m = read_int("Количество поставщиков m: ")
        n = read_int("Количество потребителей n: ")
        a = read_vector("Целые части запасов a", m)
        a_eps = read_vector("Коэффициенты epsilon запасов", m)
        b = read_vector("Целые части потребностей b", n)
        b_eps = read_vector("Коэффициенты epsilon потребностей", n)
        C = read_matrix("Матрица стоимостей C", m, n)
        D = read_matrix("Матрица пропускных способностей D", m, n, allow_inf=True)
    if m < 1 or n < 1 or len(a) != m or len(b) != n or len(a_eps) != m or len(b_eps) != n:
        raise ValueError("Размеры m, n, a, b и коэффициентов epsilon не согласованы.")
    if len(C) != m or any(len(row) != n for row in C):
        raise ValueError("Матрица C должна иметь размер m x n.")
    if len(D) != m or any(len(row) != n for row in D):
        raise ValueError("Матрица D должна иметь размер m x n.")
    if any(not math.isfinite(z) for row in C for z in row):
        raise ValueError("Все стоимости C должны быть конечными.")
    if any(z < 0 for row in C for z in row):
        raise ValueError("В этой версии стоимости C должны быть неотрицательными.")
    if any((not math.isfinite(z) and not math.isinf(z)) or z < 0 for row in D for z in row):
        raise ValueError("D должна содержать неотрицательные числа или inf.")
    if any(z < 0 for z in a_eps+b_eps):
        raise ValueError("Коэффициенты epsilon запасов и потребностей должны быть неотрицательными.")
    return m, n, a, b, a_eps, b_eps, C, D


def least_cost_partial_real(a, b, a_eps, b_eps, C, D, row_labels, col_labels, logs):
    """Greedy least-cost plan on REAL routes only; preserve infinitesimal coefficients."""
    m, n = len(a), len(b)
    rem_a = [(float(a[i]), float(a_eps[i])) for i in range(m)]
    rem_b = [(float(b[j]), float(b_eps[j])) for j in range(n)]
    X = [[0.0]*n for _ in range(m)]
    X_eps = [[0.0]*n for _ in range(m)]
    active = [[D[i][j] > TOL for j in range(n)] for i in range(m)]
    steps = []
    step = 0
    while True:
        eligible = [(C[i][j], i, j) for i in range(m) for j in range(n)
                    if active[i][j] and pair_cmp(rem_a[i], (0.0,0.0)) > 0 and pair_cmp(rem_b[j], (0.0,0.0)) > 0]
        if not eligible:
            break
        cost, i, j = min(eligible)
        cap = (D[i][j], 0.0)
        amount = min([rem_a[i], rem_b[j], cap], key=lambda p:(p[0],p[1]))
        if pair_cmp(amount, (0.0,0.0)) <= 0:
            active[i][j] = False
            continue
        old_a, old_b = rem_a[i], rem_b[j]
        X[i][j] += amount[0]; X_eps[i][j] += amount[1]
        rem_a[i] = pair_sub(rem_a[i], amount)
        rem_b[j] = pair_sub(rem_b[j], amount)
        hit_a = pair_zero(rem_a[i]); hit_b = pair_zero(rem_b[j])
        hit_d = math.isfinite(D[i][j]) and pair_equal((X[i][j],X_eps[i][j]),(D[i][j],0.0))
        step += 1
        event = []
        if hit_a: event.append("запас строки исчерпан")
        if hit_b: event.append("спрос столбца удовлетворён")
        if hit_d: event.append("D насыщено")
        steps.append([str(step), f"{row_labels[i]}/{col_labels[j]}", fmt(cost), fmt_pair(*old_a),
                      fmt_pair(*amount), fmt_pair(*rem_a[i]), fmt_pair(*rem_b[j]), "; ".join(event)])
        if hit_d: active[i][j] = False
        if hit_a:
            for jj in range(n): active[i][jj] = False
        if hit_b:
            for ii in range(m): active[ii][j] = False
    log_add(logs, data_table("Начальный план по наименьшей стоимости",
        ["Шаг","Клетка","c","Запас до","Перевозка x","Запас после","Потребность после","Граница"], steps))
    return X, X_eps, rem_a, rem_b


def maximum_real_flow(a, b, D):
    """Find the maximum feasible volume on real routes, respecting supplies, demands, and D."""
    m, n = len(a), len(b)
    source = 0
    first_row = 1
    first_col = first_row + m
    sink = first_col + n
    graph = [[] for _ in range(sink + 1)]

    def add_edge(u, v, capacity):
        forward = [v, float(capacity), len(graph[v]), float(capacity)]
        backward = [u, 0.0, len(graph[u]), 0.0]
        graph[u].append(forward)
        graph[v].append(backward)
        return len(graph[u]) - 1

    total_cap = max(sum(a), sum(b), 1.0)
    for i in range(m):
        add_edge(source, first_row + i, a[i])
    refs = [[None] * n for _ in range(m)]
    for i in range(m):
        for j in range(n):
            capacity = total_cap if math.isinf(D[i][j]) else min(D[i][j], total_cap)
            refs[i][j] = (first_row + i, add_edge(first_row + i, first_col + j, capacity))
    for j in range(n):
        add_edge(first_col + j, sink, b[j])

    # Edmonds-Karp augmenting paths; simple and dependency-free.
    while True:
        previous = [None] * len(graph)
        previous[source] = (-1, -1)
        queue = deque([source])
        while queue and previous[sink] is None:
            u = queue.popleft()
            for k, edge in enumerate(graph[u]):
                v, residual = edge[0], edge[1]
                if residual > TOL and previous[v] is None:
                    previous[v] = (u, k)
                    queue.append(v)
                    if v == sink:
                        break
        if previous[sink] is None:
            break
        amount = math.inf
        cur = sink
        while cur != source:
            u, k = previous[cur]
            amount = min(amount, graph[u][k][1])
            cur = u
        cur = sink
        while cur != source:
            u, k = previous[cur]
            edge = graph[u][k]
            edge[1] -= amount
            graph[cur][edge[2]][1] += amount
            cur = u

    flow = [[0.0] * n for _ in range(m)]
    for i in range(m):
        for j in range(n):
            u, k = refs[i][j]
            edge = graph[u][k]
            value = edge[3] - edge[1]
            flow[i][j] = 0.0 if abs(value) < TOL else value
    return flow, sum(sum(row) for row in flow)


def add_residual_dummy_nodes(m, n, a, b, C, D, M, flow_real, max_shipped, logs):
    """Add both dummy nodes with totals equal to actual leftover supply and unmet demand."""
    real_supply = sum(a)
    real_demand = sum(b)
    unused_supply = max(0.0, real_supply - max_shipped)
    unmet_demand = max(0.0, real_demand - max_shipped)
    a2 = list(a) + [unmet_demand]
    b2 = list(b) + [unused_supply]
    C2 = [list(C[i]) + [M] for i in range(m)]
    D2 = [list(D[i]) + [math.inf] for i in range(m)]
    C2.append([M] * n + [0.0])
    D2.append([math.inf] * (n + 1))
    rlabels = [f"A{i+1}" for i in range(m)] + [f"A{m+1}"]
    clabels = [f"B{j+1}" for j in range(n)] + [f"B{n+1}"]
    dummy_row, dummy_col = m, n

    log_add(logs, f"Максимально возможная перевозка по реальным маршрутам P = {fmt(max_shipped)}.")
    log_add(logs, f"B_fict: остаток реального производства = sum(a)-P = {fmt(real_supply)}-{fmt(max_shipped)} = {fmt(unused_supply)}.")
    log_add(logs, f"A_fict: недостающая поставка = sum(b)-P = {fmt(real_demand)}-{fmt(max_shipped)} = {fmt(unmet_demand)}.")
    log_add(logs, "Добавлены обе фиктивные оси: реальные строки -> B_fict отправляют остаток; A_fict -> реальные столбцы покрывают дефицит. В пересечении стоимость 0, объём 0 (базисная epsilon-клетка при вырождении).")
    return C2, D2, a2, b2, rlabels, clabels, dummy_row, dummy_col


def plan_from_max_flow(flow_real, a, b, dummy_row, dummy_col):
    """Turn a maximum real flow into a feasible plan using exact dummy residual totals."""
    m, n = len(a), len(b)
    X = [list(flow_real[i]) + [max(0.0, a[i] - sum(flow_real[i]))] for i in range(m)]
    last = []
    for j in range(n):
        served = sum(flow_real[i][j] for i in range(m))
        last.append(max(0.0, b[j] - served))
    last.append(0.0)
    X.append(last)
    for i in range(len(X)):
        for j in range(len(X[0])):
            if abs(X[i][j]) < TOL:
                X[i][j] = 0.0
    return X

def least_cost_plan(C, D, a, b, row_labels, col_labels, dummy_row, dummy_col, logs, title):
    R, S = len(a), len(b)
    rem_a, rem_b = a[:], b[:]
    X = [[0.0]*S for _ in range(R)]
    active = [[D[i][j] > TOL for j in range(S)] for i in range(R)]
    step = 0
    log_add(logs, "")
    log_add(logs, title)
    log_add(logs, "Правило: из доступных клеток выбирается наименьшая стоимость; x_ij=min(остаток запаса, остаток спроса, остаток D_ij).")
    while True:
        eligible = []
        for i in range(R):
            if rem_a[i] <= TOL:
                continue
            for j in range(S):
                if rem_b[j] <= TOL or not active[i][j]:
                    continue
                # A_fict/B_fict intersection is deliberately postponed until all other routes are considered.
                intersection_penalty = 1 if (dummy_row is not None and dummy_col is not None and (i,j)==(dummy_row,dummy_col)) else 0
                eligible.append((intersection_penalty, C[i][j], i, j))
        if not eligible:
            break
        eligible.sort()
        _, cost, i, j = eligible[0]
        cap = D[i][j]
        q = min(rem_a[i], rem_b[j], cap)
        if q <= TOL:
            active[i][j] = False
            continue
        step += 1
        old_a, old_b = rem_a[i], rem_b[j]
        X[i][j] += q
        rem_a[i] -= q
        rem_b[j] -= q
        hits_a = rem_a[i] <= TOL
        hits_b = rem_b[j] <= TOL
        hits_d = math.isfinite(cap) and abs(X[i][j]-cap) <= TOL
        reasons = []
        if hits_a: reasons.append("запас строки исчерпан")
        if hits_b: reasons.append("спрос столбца удовлетворён")
        if hits_d: reasons.append("достигнута верхняя граница D — клетка насыщена")
        log_add(logs, f"  Начальный шаг {step}: выбираем {row_labels[i]}/{col_labels[j]} с c={fmt(cost)}; остатки до назначения: строка={fmt(old_a)}, столбец={fmt(old_b)}, D={fmt(cap)}.")
        log_add(logs, f"    x[{i+1},{j+1}] += min({fmt(old_a)}, {fmt(old_b)}, {fmt(cap)}) = {fmt(q)}; остатки после: строка={fmt(max(0,rem_a[i]))}, столбец={fmt(max(0,rem_b[j]))}. " + ("; ".join(reasons) if reasons else "клетка исчерпала D"))
        if hits_d:
            active[i][j] = False
        if hits_a:
            for jj in range(S): active[i][jj] = False
        if hits_b:
            for ii in range(R): active[ii][j] = False
    remaining_a = [(row_labels[i], x) for i,x in enumerate(rem_a) if x > TOL]
    remaining_b = [(col_labels[j], x) for j,x in enumerate(rem_b) if x > TOL]
    if remaining_a or remaining_b:
        log_add(logs, "Начальная жадная процедура остановилась: не все остатки закрыты.")
        log_add(logs, "Незакрытые запасы: " + (", ".join(f"{k}={fmt(v)}" for k,v in remaining_a) or "нет"))
        log_add(logs, "Незакрытый спрос: " + (", ".join(f"{k}={fmt(v)}" for k,v in remaining_b) or "нет"))
        return None
    log_add(logs, "Начальный план построен; все строки и столбцы сбалансированы.")
    log_add(logs, matrix_plan_text(X,D,[],row_labels,col_labels,C=C,row_targets=a,col_targets=b))
    log_add(logs, f"Стоимость начального плана с фиктивными перевозками: F={fmt(objective(C,X),10)}.")
    return X


def do_simplex(C, D, X, row_labels, col_labels, logs, X_eps=None):
    R, S = len(X), len(X[0])
    if X_eps is None:
        X_eps = [[0.0]*S for _ in range(R)]
    basis = basis_tree_from_plan(X, D, logs, row_labels, col_labels, X_eps=X_eps)
    log_add(logs, "Начальный план после добавления epsilon и выделения базиса:")
    log_add(logs, matrix_plan_text(X,D,basis,row_labels,col_labels,[(i,j) for i,j in basis if pair_zero((X[i][j],X_eps[i][j])) and D[i][j]>TOL],C=C,row_targets=getattr(do_simplex,"_row_targets",None),col_targets=getattr(do_simplex,"_col_targets",None),X_eps=X_eps,row_targets_eps=getattr(do_simplex,"_row_targets_eps",None),col_targets_eps=getattr(do_simplex,"_col_targets_eps",None)))
    seen = {}
    bland_mode = False
    for it in range(1, MAX_ITERATIONS+1):
        state = (tuple(sorted(basis)), tuple(round(X[i][j], 8) for i in range(R) for j in range(S)))
        seen[state] = seen.get(state, 0)+1
        if seen[state] > 1 and not bland_mode:
            bland_mode = True
            log_add(logs, "Обнаружено повторение состояния; для защиты от зацикливания далее применяется правило Бланда (первая допустимая входящая клетка).")
        u, v = potentials(C, basis)
        u_show, v_show = symbolic_potentials(C, basis, row_labels, col_labels)
        deltas = [[u[i] + C[i][j] - v[j] for j in range(S)] for i in range(R)]
        delta_show = symbolic_reduced_costs(C, u_show, v_show, row_labels, col_labels)
        current = objective(C, X)
        eps_cells = [(i,j) for i,j in basis if pair_zero((X[i][j],X_eps[i][j]))]
        log_add(logs, "")
        log_add(logs, "="*72)
        log_add(logs, f"ИТЕРАЦИЯ {it}.")
        log_add(logs, "Базисные клетки: " + ", ".join(f"x[{i+1},{j+1}]={fmt(X[i][j])}" for i,j in sorted(basis)))
        log_add(logs, "Эпсилон-клетки в этом базисе: " + (", ".join(f"x[{i+1},{j+1}]=0/epsilon" for i,j in eps_cells) or "нет"))
        # Large table: A-rows annotated with u, B-columns annotated with v.
        row_labels_uv = [f"{row_labels[i]} (u={u_show[i]})" for i in range(R)]
        col_labels_uv = [f"{col_labels[j]} (v={v_show[j]})" for j in range(S)]
        log_add(logs, grid_table_text("Оценки Delta = v - u - c", delta_show, row_labels_uv, col_labels_uv, formatter=lambda z: z))
        # Separate potential table is printed after the large A/B table.
        log_add(logs, "Потенциалы u и v:")
        log_add(logs, "  u = (" + ", ".join(u_show) + ")")
        log_add(logs, "  v = (" + ", ".join(v_show) + ")")
        eligible = []
        for i in range(R):
            for j in range(S):
                if (i,j) in basis or D[i][j] <= TOL:
                    continue
                x, xe, d, delta = X[i][j], X_eps[i][j], D[i][j], deltas[i][j]
                at_lower = pair_zero((x,xe))
                at_upper = math.isfinite(d) and pair_equal((x,xe),(d,0.0))
                if at_lower and not at_upper and delta < -TOL:
                    eligible.append((i,j,delta,+1,-delta,"нижняя граница 0: увеличение x улучшает план"))
                elif at_upper and not at_lower and delta > TOL:
                    eligible.append((i,j,delta,-1,delta,"верхняя граница D: уменьшение x улучшает план"))
        if not eligible:
            log_add(logs, "Нарушающих условий оптимальности небазисных клеток нет.")
            log_add(logs, "  Для x=0 требуется delta<=0; для x=D требуется delta>=0; базисные delta=0.")
            log_add(logs, "План оптимален по условиям ограниченного транспортного симплекс-метода.")
            return X, basis, u, v, deltas, it-1, True
        if bland_mode:
            chosen = sorted(eligible, key=lambda z:(z[0],z[1]))[0]
            choice_rule = "правило Бланда: первая по индексам допустимая клетка"
        else:
            chosen = sorted(eligible, key=lambda z:(-z[4],z[0],z[1]))[0]
            choice_rule = "наибольшее нарушение условия оптимальности"
        ei, ej, delta_e, entering_sign, violation, reason = chosen
        log_add(logs, "Допустимые входящие клетки:")
        for i,j,dlt,sgn,viol,why in sorted(eligible, key=lambda z:(-z[4],z[0],z[1])):
            edge = "вверх" if sgn > 0 else "вниз"
            log_add(logs, f"  x[{i+1},{j+1}]: Delta={delta_show[i][j]}, нарушение={fmt(viol)}, направление {edge}; {why}.")
        log_add(logs, f"Выбрана x[{ei+1},{ej+1}] по правилу: {choice_rule}.")
        path = find_path(basis, R, S, ei, R+ej)
        if path is None:
            raise RuntimeError(f"Не найден путь в базисном дереве для входящей клетки x[{ei+1},{ej+1}].")
        cycle = [((ei,ej), entering_sign)]
        sign = -entering_sign
        for cell in path:
            cycle.append((cell, sign))
            sign *= -1
        log_add(logs, "Строим цикл: входящая клетка плюс единственный путь между её строкой и столбцом по базисным клеткам.")
        for k, (cell, sgn) in enumerate(cycle):
            i,j = cell
            tag = "+" if sgn > 0 else "-"
            cap = D[i][j]
            xp = (X[i][j], X_eps[i][j])
            limit = pair_sub((cap,0.0), xp) if sgn > 0 and math.isfinite(cap) else ((math.inf,0.0) if sgn > 0 else xp)
            typ = "входящая" if k==0 else ("базисная" if cell in basis else "клетка")
            log_add(logs, f"  {tag} {row_labels[i]}/{col_labels[j]} = x[{i+1},{j+1}]={fmt_pair(*xp)}, D={fmt(cap)}, ограничение на t: {fmt_pair(*limit) if math.isfinite(limit[0]) else '∞'} ({typ}).")
        limits = []
        for cell, sgn in cycle:
            i,j = cell
            xp = (X[i][j], X_eps[i][j])
            if sgn > 0:
                cap = D[i][j]
                lim = pair_sub((cap,0.0), xp) if math.isfinite(cap) else (math.inf,0.0)
            else:
                lim = xp
            limits.append((lim, cell))
        theta_pair = min((lim for lim, cell in limits), key=lambda q:(q[0],q[1]))
        if not math.isfinite(theta_pair[0]):
            raise RuntimeError("Неограниченный шаг по циклу: проверьте наличие конечных запасов/потребностей.")
        theta, theta_eps = theta_pair
        limiting = [cell for lim,cell in limits if pair_equal(lim,theta_pair)]
        leaving_options = sorted([cell for cell in limiting if cell in basis])
        log_add(logs, "Шаг перераспределения:")
        log_add(logs, "  t = min(ограничений на цикл) = " + fmt_pair(theta,theta_eps) + ".")
        log_add(logs, "  Клетки, достигающие границы при этом theta: " + (", ".join(f"x[{i+1},{j+1}]" for i,j in limiting) or "нет") + ".")
        if leaving_options:
            leaving = leaving_options[0]
            log_add(logs, f"  Из базиса выходит x[{leaving[0]+1},{leaving[1]+1}] (при равенстве ограничений выбрана первая по индексам). В базис входит x[{ei+1},{ej+1}].")
        else:
            leaving = None
            log_add(logs, "  Ограничение достигла только входящая клетка: она меняет нижнюю границу на верхнюю или верхнюю на нижнюю; дерево базиса сохраняется.")
        for cell, sgn in cycle:
            i,j = cell
            X[i][j] += sgn*theta
            X_eps[i][j] += sgn*theta_eps
            if pair_zero((X[i][j],X_eps[i][j])):
                X[i][j], X_eps[i][j] = 0.0, 0.0
            if math.isfinite(D[i][j]) and pair_equal((X[i][j],X_eps[i][j]),(D[i][j],0.0)):
                X[i][j], X_eps[i][j] = D[i][j], 0.0
        if leaving is not None:
            basis.remove(leaving)
            basis.append((ei,ej))
        # Guard against numerical drift.
        for i in range(R):
            for j in range(S):
                if pair_cmp((X[i][j],X_eps[i][j]),(0.0,0.0)) < 0:
                    raise RuntimeError(f"Недопустимая перевозка x[{i+1},{j+1}]={fmt_pair(X[i][j],X_eps[i][j])} < 0.")
                if math.isfinite(D[i][j]) and pair_cmp((X[i][j],X_eps[i][j]),(D[i][j],0.0)) > 0:
                    raise RuntimeError(f"Перевозка x[{i+1},{j+1}]={fmt_pair(X[i][j],X_eps[i][j])} превышает D.")
        new_cost = objective(C,X)
        new_cost_eps = sum(C[i][j]*X_eps[i][j] for i in range(R) for j in range(S))
        
        log_add(logs, "План после перераспределения:")
        eps_now = [(i,j) for i,j in basis if pair_zero((X[i][j],X_eps[i][j]))]
        log_add(logs, matrix_plan_text(X,D,basis,row_labels,col_labels,eps_now,C=C,u=u_show,v=v_show,row_targets=getattr(do_simplex,"_row_targets",None),col_targets=getattr(do_simplex,"_col_targets",None),X_eps=X_eps,row_targets_eps=getattr(do_simplex,"_row_targets_eps",None),col_targets_eps=getattr(do_simplex,"_col_targets_eps",None)))
        # Validate all row/column equations every iteration.
        row_targets = getattr(do_simplex, "_row_targets", None)
        col_targets = getattr(do_simplex, "_col_targets", None)
        row_targets_eps = getattr(do_simplex, "_row_targets_eps", None)
        col_targets_eps = getattr(do_simplex, "_col_targets_eps", None)
        if row_targets is not None and col_targets is not None:
            for i in range(R):
                if abs(sum(X[i])-row_targets[i])>1e-5 or (row_targets_eps is not None and abs(sum(X_eps[i])-row_targets_eps[i])>1e-5):
                    raise RuntimeError("После циклического перераспределения нарушились запасы/epsilon коэффициенты строки.")
            for j in range(S):
                if abs(sum(X[i][j] for i in range(R))-col_targets[j])>1e-5 or (col_targets_eps is not None and abs(sum(X_eps[i][j] for i in range(R))-col_targets_eps[j])>1e-5):
                    raise RuntimeError("После циклического перераспределения нарушились потребности/epsilon коэффициенты столбца.")
    return X, basis, *potentials(C,basis), [[0.0]*S for _ in range(R)], MAX_ITERATIONS, False



def compact_report(logs):
    """Convert the algorithm trace to a sequence of tables; no free-form report text."""
    import re
    out=[]
    pending_alloc=[]
    candidates=[]
    cycle_rows=[]
    pivot_rows=[]
    potential_rows=[]
    meta_rows=[]
    final_rows=[]
    checks=[]
    iteration_num=None
    curF=None
    P=None
    total_a=None
    total_b=None
    eps_cells=[]
    selected=None
    def emit(title, headers, rows):
        if rows:
            out.append(data_table(title, headers, rows))
    def flush_alloc():
        nonlocal pending_alloc
        if pending_alloc:
            rows=[[r["step"],r["route"],r["cost"],r["before"],r["x"],r["after"],r["event"]] for r in pending_alloc]
            emit("Начальное заполнение", ["Шаг","Клетка","c","Остатки до (A,B,D)","x_ij","Остатки после (A,B)","Событие"], rows)
            pending_alloc=[]
    def flush_candidates():
        nonlocal candidates
        if candidates:
            emit(f"Допустимые входящие клетки · итерация {iteration_num}", ["Клетка","Δ","Нарушение","Тип клетки"], candidates)
            candidates=[]
    def flush_potentials():
        nonlocal potential_rows
        if potential_rows:
            vals = [f"{kind}{idx} = {value}" for kind, idx, value in potential_rows]
            out.append("@@TEXT_BLOCK@@Потенциалы: " + "; ".join(vals))
            potential_rows=[]
    def flush_cycle():
        nonlocal cycle_rows
        if cycle_rows:
            chain = " → ".join(f"{sign} {route} (x до {x}, D={d}, ограничение шага {lim}; {cell})" for sign,route,x,d,lim,cell in cycle_rows)
            out.append(f"@@TEXT_BLOCK@@Цепочка перераспределения: {chain}")
            cycle_rows=[]
    def flush_pivot():
        nonlocal pivot_rows
        if pivot_rows:
            vals = "; ".join(f"{key}: {value}" for key,value in pivot_rows)
            out.append("@@TEXT_BLOCK@@Перераспределение: " + vals)
            pivot_rows=[]
    for line in logs:
        st=line.strip()
        if not st:
            continue
        if line.startswith("@@PLAN_TABLE@@"):
            flush_alloc(); flush_candidates(); flush_potentials(); flush_cycle(); flush_pivot()
            out.append(line)
            continue
        if st.startswith("Итоговая стоимость реальных перевозок F ="):
            out.append("@@FINAL_COST@@" + st)
            continue
        if line.startswith("@@GRID_TABLE@@"):
            title=json.loads(line[len("@@GRID_TABLE@@"):]).get("title", "")
            if "Оценки" in title:
                # First show the full reduced-cost table used to determine the
                # potentials/violations, then show u and v together in one table.
                out.append(line)
                flush_potentials()
                flush_candidates()
                flush_cycle()
                flush_pivot()
            else:
                flush_alloc()
                out.append(line)
            continue
        if line.startswith("@@DATA_TABLE@@"):
            flush_alloc(); flush_candidates(); flush_potentials(); flush_cycle(); flush_pivot()
            out.append(line)
            continue

        # Input totals and dummy-node accounting.
        m=re.search(r"Запасы a=\((.*?)\); потребности b=\((.*?)\)\.", st)
        if m:
            aa=[float(x.strip()) for x in m.group(1).split(",") if x.strip()]
            bb=[float(x.strip()) for x in m.group(2).split(",") if x.strip()]
            total_a=sum(aa); total_b=sum(bb)
            meta_rows.extend([["sum(a)",fmt(total_a)],["sum(b)",fmt(total_b)]])
            continue
        m=re.search(r"Штраф для фиктивных перевозок.*=([^.]*)\.", st)
        if m:
            meta_rows.append(["M",m.group(1).split("=")[-1].strip()])
            continue
        m=re.search(r"Максимально возможная перевозка по реальным маршрутам P = (.*?)\.", st)
        if m:
            P=float(m.group(1)); meta_rows.append(["P",fmt(P)])
            continue
        m=re.search(r"B_fict: остаток реального производства.*=\s*([0-9.eE+-]+)\.$", st)
        if m:
            meta_rows.append(["B_fict = sum(a) - P",fmt(float(m.group(1)))])
            continue
        m=re.search(r"A_fict: недостающая поставка.*=\s*([0-9.eE+-]+)\.$", st)
        if m:
            meta_rows.append(["A_fict = sum(b) - P",fmt(float(m.group(1)))])
            continue
        if st.startswith("Добавлены обе фиктивные оси"):
            emit("Остатки и фиктивные объёмы", ["Показатель","Значение"], meta_rows)
            meta_rows=[]
            continue
        if st.startswith("Максимально возможная перевозка"):
            continue

        # Initial cost-minimum allocations are aggregated into rows.
        m=re.search(r"Начальный шаг (\d+): выбираем (\S+) с c=([^;]+); остатки до назначения: строка=([^,]+), столбец=([^,]+), D=([^.]*)\.", st)
        if m:
            pending_alloc.append({"step":m.group(1),"route":m.group(2),"cost":m.group(3).strip(),
                                  "before":f"{m.group(4)},{m.group(5)},{m.group(6)}","x":"","after":"","event":""})
            continue
        m=re.search(r"x\[(\d+),(\d+)\] \+= min\((.*?)\) = ([^;]+); остатки после: строка=([^,]+), столбец=([^.]*)\.\s*(.*)$", st)
        if m and pending_alloc:
            r=pending_alloc[-1]
            r["x"]=f"x[{m.group(1)},{m.group(2)}]={m.group(4).strip()}"
            r["after"]=f"{m.group(5)},{m.group(6)}"
            event=m.group(7).strip()
            r["event"]=("D насыщено" if "насыщена" in event else "запас исчерпан" if "запас строки" in event else "спрос закрыт" if "спрос столбца" in event else "")
            r["before"] += f" (min {m.group(3)})"
            continue

        # Iteration heading only; objective F is reported once, at the end.
        m=re.search(r"ИТЕРАЦИЯ (\d+)\.", st)
        if m:
            flush_alloc(); flush_candidates(); flush_potentials(); flush_cycle(); flush_pivot()
            iteration_num=int(m.group(1))
            out.append(f"@@ITERATION_HEADING@@Итерация {iteration_num}")
            continue
        if st.startswith("  u = (") or st.startswith("u = ("):
            vals=st[st.find("(")+1:st.rfind(")")].split(",")
            for i,val in enumerate(vals,1): potential_rows.append(["u",str(i),val.strip()])
            continue
        if st.startswith("  v = (") or st.startswith("v = ("):
            vals=st[st.find("(")+1:st.rfind(")")].split(",")
            for j,val in enumerate(vals,1): potential_rows.append(["v",str(j),val.strip()])
            continue
        m=re.search(r"x\[(\d+),(\d+)\]: Delta=(.*?), нарушение=([^,]+), направление ([^;]+);", st)
        if m:
            cell_type = "Насыщенная" if "верхняя граница" in st else "Обычная"
            candidates.append([f"x[{m.group(1)},{m.group(2)}]",m.group(3),m.group(4),cell_type])
            continue
        m=re.search(r"Выбрана x\[(\d+),(\d+)\]", st)
        if m:
            flush_candidates()
            selected=[f"x[{m.group(1)},{m.group(2)}]",st.split(":",1)[-1].strip()]
            pivot_rows.append(["Выбрана входящая клетка",selected[0]])
            continue

        # Cycle edges: plus/minus, x, D, and the limiting movement.
        m=re.match(r"([+-])\s+(\S+)\s*=\s*x\[(\d+),(\d+)\]=([^,]+), D=([^,]+), ограничение на t: ([^(]+) \((.*?)\)\.", st)
        if m:
            cycle_rows.append([m.group(1),m.group(2),m.group(5).strip(),m.group(6).strip(),m.group(7).strip(),m.group(8).strip()])
            continue
        m=re.search(r"theta = min\(ограничений на цикл\) = (.*?)\.", st)
        if m:
            pivot_rows.append(["t",m.group(1)])
            continue
        m=re.search(r"Клетки, достигающие границы при этом theta: (.*?)\.", st)
        if m:
            pivot_rows.append(["Клетки на границе",m.group(1)])
            continue
        m=re.search(r"Из базиса выходит x\[(\d+),(\d+)\].*В базис входит x\[(\d+),(\d+)\]", st)
        if m:
            pivot_rows.append(["Выходит из базиса",f"x[{m.group(1)},{m.group(2)}]"])
            pivot_rows.append(["Входит в базис",f"x[{m.group(3)},{m.group(4)}]"])
            continue
        m=re.search(r"F_new=F_old\+theta\*delta\*direction = (.*?)\.", st)
        if m:
            pivot_rows.append(["F_old → F_new",m.group(1)])
            continue
        if st.startswith("План после перераспределения"):
            flush_cycle(); flush_pivot()
            continue
        if st.startswith("Допустимые входящие клетки") or st.startswith("Строим цикл") or st.startswith("Шаг перераспределения"):
            continue
        if st.startswith("Нарушающих условий оптимальности"):
            flush_candidates(); flush_potentials(); flush_cycle(); flush_pivot()
            emit(f"Оптимальность · итерация {iteration_num}", ["Проверка","Результат"], [["Входящих клеток с улучшающей оценкой","нет"]])
            continue
        if st.startswith("План оптимален"):
            continue
        if st.startswith("  Для x=0"):
            continue
        if st.startswith("Количество выполненных симплекс-переходов"):
            m=re.search(r"переходов: (\d+); оптимальность подтверждена: (.*)\.", st)
            if m: final_rows.append(["Переходы",m.group(1)]); final_rows.append(["Оптимально",m.group(2)])
            continue
        if st.startswith("  Строка "):
            m=re.search(r"Строка (.*?): сумма x=([^,]+), требуемый запас=([^.]*)\.",st)
            if m: checks.append(["Строка",m.group(1),m.group(2),m.group(3)])
            continue
        if st.startswith("  Столбец "):
            m=re.search(r"Столбец (.*?): сумма x=([^,]+), требуемая потребность=([^.]*)\.",st)
            if m: checks.append(["Столбец",m.group(1),m.group(2),m.group(3)])
            continue
        if st.startswith("Остаток реального производства ->"):
            m=re.search(r": (.*?)\s*=", st)
            final_rows.append(["B_fict: неиспользованный запас",m.group(1) if m else st])
            continue
        if st.startswith("Недостающая поставка из A_fict ->"):
            m=re.search(r": (.*?)\s*=", st)
            final_rows.append(["A_fict: непокрытый спрос",m.group(1) if m else st])
            continue
        if st.startswith("Балансирующая перевозка A_fict ->"):
            m=re.search(r": (.*?) \(", st)
            final_rows.append(["A_fict → B_fict",m.group(1) if m else "0"])
            continue
        if st.startswith("F с учётом фиктивных"):
            final_rows.append(["F с M",st.split("=",1)[-1].strip().rstrip(".")]); continue
        if st.startswith("Сумма стоимости только по реальным"):
            final_rows.append(["F реальных маршрутов",st.split("=",1)[-1].strip().rstrip(".")]); continue
        if st.startswith("Независимая проверка SciPy"):
            final_rows.append(["LP / алгоритм / разность",st.split(":",1)[-1].strip().rstrip(".")]); continue
        if st.startswith("Проверка совпала"):
            final_rows.append(["Сверка LP", "совпала"]); continue
        if st.startswith("ВНИМАНИЕ:"):
            final_rows.append(["Проверка",st]); continue
        # Non-numeric explanatory lines are intentionally omitted.
    flush_alloc(); flush_candidates(); flush_potentials(); flush_cycle(); flush_pivot()
    if checks:
        emit("Баланс плана", ["Тип","Узел","Σx","Норма"], checks)
    if final_rows:
        emit("Итог", ["Показатель","Значение"], final_rows)
    return out


def make_tex(path, logs, title="Пошаговое решение транспортной задачи"):
    """Produce a PDF report consisting exclusively of tables."""
    chunks=[]
    block=[]
    def flush():
        if block:
            rendered=render_tex_info_table(block)
            if rendered:
                chunks.append(rendered)
            block.clear()
    for item in logs:
        if item.startswith("@@PLAN_TABLE@@"):
            flush()
            chunks.append(render_tex_plan_table(json.loads(item[len("@@PLAN_TABLE@@"):])) )
        elif item.startswith("@@GRID_TABLE@@"):
            flush()
            chunks.append(render_tex_grid_table(json.loads(item[len("@@GRID_TABLE@@"):])) )
        elif item.startswith("@@ITERATION_HEADING@@"):
            flush()
            heading = item[len("@@ITERATION_HEADING@@"):]
            chunks.append(r"\newpage")
            chunks.append(r"\section*{" + tex_escape(heading) + r"}")
        elif item.startswith("@@FINAL_COST@@"):
            flush()
            chunks.append(r"\medskip\textbf{" + tex_escape(item[len("@@FINAL_COST@@"):]) + r"}")
        elif item.startswith("@@TEXT_BLOCK@@"):
            flush()
            text_block = tex_escape(item[len("@@TEXT_BLOCK@@") :])
            text_block = (text_block.replace("∞", r"$\infty$")
                          .replace("→", r"$\rightarrow$")
                          .replace("Δ", r"$\Delta$")
                          .replace("ε", r"$\varepsilon$")
                          .replace("−", "-"))
            chunks.append(r"\begin{flushleft}" + text_block.replace("\n", r"\\") + r"\end{flushleft}")
        elif item.startswith("@@DATA_TABLE@@"):
            flush()
            table_data = json.loads(item[len("@@DATA_TABLE@@"):])
            chunks.append(render_tex_data_table(table_data))
        elif item.strip():
            block.append(item)
        else:
            flush()
    flush()
    body="\n\\medskip\n".join(chunks)
    tex = r"""\documentclass[10pt,a4paper]{article}
\usepackage[T2A]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage[russian]{babel}
\usepackage{geometry,graphicx,array,amsmath,amssymb,tabularx}
\geometry{margin=1.2cm}
\setlength{\parindent}{0pt}
\setlength{\parskip}{3pt}
\begin{document}
\newcommand{\EpsMark}[1]{#1}
""" + body + r"""
\end{document}
"""
    Path(path).write_text(tex, encoding="utf-8")


def solve_problem():
    logs=[]
    log_add(logs, "ТРАНСПОРТНАЯ ЗАДАЧА С ОГРАНИЧЕНИЯМИ x_ij <= d_ij")
    log_add(logs, "Метод: начальный план по наименьшей стоимости с epsilon-коэффициентами; фиктивная строка и столбец по фактическим остаткам.")
    m,n,a,b,a_eps,b_eps,C,D=prepare_input(logs)
    row0=[f"A{i+1}" for i in range(m)]
    col0=[f"B{j+1}" for j in range(n)]
    log_add(logs, grid_table_text("Матрица стоимостей C", C, row0, col0))
    log_add(logs, grid_table_text("Матрица пропускных способностей D", D, row0, col0, formatter=lambda z: "∞" if math.isinf(z) else fmt(z)))
    log_add(logs, data_table("Запасы и потребности", ["Узел","Значение + epsilon"],
        [[f"A{i+1}",fmt_pair(a[i],a_eps[i])] for i in range(m)] +
        [[f"B{j+1}",fmt_pair(b[j],b_eps[j])] for j in range(n)]))

    cmax=max([0.0]+[abs(z) for row in C for z in row])
    M=max(10000.0,(cmax+1.0)*(sum(a)+sum(b)+1.0))
    log_add(logs, f"M={fmt(M)} (в таблицах отображается символически как M).")

    # Step 1: perform the user's least-cost initial allocation on real routes only.
    Xreal, Xreal_eps, rem_a, rem_b = least_cost_partial_real(
        a,b,a_eps,b_eps,C,D,row0,col0,logs
    )
    unused = (sum(q[0] for q in rem_a), sum(q[1] for q in rem_a))
    unmet = (sum(q[0] for q in rem_b), sum(q[1] for q in rem_b))

    # Step 2: append BOTH dummy axes; their targets equal the actual residuals
    # left by the real-route greedy allocation, not a precomputed maximum flow.
    a2 = list(a) + [unmet[0]]
    a2_eps = list(a_eps) + [unmet[1]]
    b2 = list(b) + [unused[0]]
    b2_eps = list(b_eps) + [unused[1]]
    C2 = [list(C[i]) + [M] for i in range(m)] + [[M]*n + [0.0]]
    D2 = [list(D[i]) + [math.inf] for i in range(m)] + [[math.inf]*(n+1)]
    rlabels = [f"A{i+1}" for i in range(m)] + [f"A{m+1}"]
    clabels = [f"B{j+1}" for j in range(n)] + [f"B{n+1}"]
    dummy_row, dummy_col = m,n

    X = [list(Xreal[i]) + [rem_a[i][0]] for i in range(m)]
    X_eps = [list(Xreal_eps[i]) + [rem_a[i][1]] for i in range(m)]
    X.append([rem_b[j][0] for j in range(n)] + [0.0])
    X_eps.append([rem_b[j][1] for j in range(n)] + [0.0])

    log_add(logs, data_table("Остатки для фиктивных узлов", ["Показатель","Значение + epsilon"], [
        ["B_fict: неиспользованный запас",fmt_pair(*unused)],
        ["A_fict: недостающая поставка",fmt_pair(*unmet)],
        ["A_fict -> B_fict", "0/0"],
    ]))
    log_add(logs, matrix_plan_text(X,D2,[],rlabels,clabels,C=C2,
        row_targets=a2,col_targets=b2,X_eps=X_eps,
        row_targets_eps=a2_eps,col_targets_eps=b2_eps))

    if abs(sum(a2)-sum(b2)) > 1e-6 or abs(sum(a2_eps)-sum(b2_eps)) > 1e-6:
        raise RuntimeError("После добавления фиктивных узлов суммы запасов и потребностей не сбалансированы.")
    do_simplex._row_targets=a2[:]
    do_simplex._col_targets=b2[:]
    do_simplex._row_targets_eps=a2_eps[:]
    do_simplex._col_targets_eps=b2_eps[:]
    X,basis,u,v,deltas,iterations,optimal=do_simplex(C2,D2,X,rlabels,clabels,logs,X_eps=X_eps)

    full_cost=objective(C2,X)
    full_cost_eps=sum(C2[i][j]*X_eps[i][j] for i in range(len(X)) for j in range(len(X[0])))
    real_cost=sum(C[i][j]*X[i][j] for i in range(m) for j in range(n))
    real_cost_eps=sum(C[i][j]*X_eps[i][j] for i in range(m) for j in range(n))
    u_show, v_show = symbolic_potentials(C2, basis, rlabels, clabels)
    # Финальная таблица: только реальные A/B, без фиктивных строки/столбца.
    # Эпсилон — бесконечно малая добавка; при записи окончательного плана считаем её равной нулю.
    X_real = [row[:n] for row in X[:m]]
    D_real = [row[:n] for row in D[:m]]
    real_basis = {(i, j) for i, j in basis if i < m and j < n}
    real_eps_cells = [(i, j) for i, j in real_basis if abs(X_real[i][j]) < TOL and abs(X_eps[i][j]) < TOL]
    log_add(logs, matrix_plan_text(
        X_real, D_real, real_basis, row0, col0, real_eps_cells,
        C=C, u=u_show[:m], v=v_show[:n], row_targets=a, col_targets=b,
        X_eps=[[0.0] * n for _ in range(m)],
        row_targets_eps=[0.0] * m, col_targets_eps=[0.0] * n,
    ))
    log_add(logs, f"Итоговая стоимость реальных перевозок F = {fmt(real_cost, 10)}.")

    compact = compact_report(logs)
    text_logs = render_log_text(compact)
    print("\n\n".join(text_logs))


if __name__ == "__main__":
    try:
        solve_problem()
    except KeyboardInterrupt:
        print("\nРабота остановлена пользователем.")
    except Exception as e:
        print("\nОШИБКА:", e)
        print("Подробности проверьте в терминале. Если ошибка повторится, пришлите её текст.")
