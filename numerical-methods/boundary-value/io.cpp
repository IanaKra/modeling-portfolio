#include "io.hpp"
#include "sweep.hpp"
#include <iostream>
#include <iomanip>
#include <cmath>
#include <string>
#include <stdexcept>

// Ширина обычных и научных столбцов с учетом заголовков
static constexpr int W = OUTPUT_PRECISION + 6;
static constexpr int E = ERROR_PRECISION + 10;

// Вывод одного числового значения
static void number(double v) {
    std::cout << std::fixed << std::setprecision(OUTPUT_PRECISION)
              << std::setw(W) << v;
}

// Погрешности и невязки в научной записи
static void error(double v) {
    std::cout << std::scientific << std::setprecision(ERROR_PRECISION)
              << std::setw(E) << v;
}

// Вывод номера строки и заголовков столбцов
static void header(const std::vector<const char*> names, int width) {
    for (const char* name : names) std::cout << std::setw(width) << name;
}

// Вывод многочлена по его коэффициентам без двойных знаков
static void polynomial(const char* name, const Vector& c) {
    std::cout << std::fixed << std::setprecision(OUTPUT_PRECISION)
              << name << " = " << c[0];
    for (int i = 1; i < (int)c.size(); ++i) {
        std::cout << (c[i] < 0 ? " - " : " + ") << std::abs(c[i]) << "*x";
        if (i > 1) std::cout << '^' << i;
    }
    std::cout << '\n';
}

// Сначала условие задачи, затем известное точное решение
void printProblem(const Problem& z) {
    std::cout << "Исходная краевая задача на [0, 1]\n";
    polynomial("p(x)", z.p);
    polynomial("q(x)", z.q);
    polynomial("r(x)", z.r);
    polynomial("Точное решение y*(x)", z.c);
    std::cout << "Ly = -p(x)*y''(x) + q(x)*y'(x) + r(x)*y(x) = f(x)\n";
    polynomial("f(x)", fCoefficients(z));
    std::cout << "Граничные условия:\n";
    std::cout << z.alpha1 << "*y(0) - " << z.alpha2 << "*y'(0) = " << z.alpha << '\n';
    std::cout << z.beta1 << "*y(1) + " << z.beta2 << "*y'(1) = " << z.beta << '\n';
}

// Разбиение на блоки по тем же формулам, что и в прогонке
static void printBlocks(int N, int m) {
    std::cout << "Блоков: " << m << " (";
    for (int k = 0; k < m; ++k) {
        int L = N*k/m;
        int R = N*(k+1)/m-1;
        if (k) std::cout << '+';
        std::cout << R-L+1;
    }
    std::cout << "), строки: ";
    for (int k = 0; k < m; ++k) {
        int L = N*k/m;
        int R = N*(k+1)/m-1;
        if (k) std::cout << "; ";
        std::cout << L << '-' << R;
    }
    std::cout << '\n';
    if (m == 2) {
        std::cout << "Центральная система: y[" << N/2-1 << "], y[" << N/2 << "]\n";
    } else {
        std::cout << "Сокращенная система " << m << 'x' << m << ": ";
        for (int k = 0; k < m; ++k) {
            if (k) std::cout << ", ";
            std::cout << "y[" << N*(k+1)/m-1 << ']';
        }
        std::cout << '\n';
    }
}

// Все результаты для одной сетки, без повторного вывода диагоналей
void printCase(const Problem& z, int n, int order, const System& a,
               const Result& seq, const Result& alt, int m, bool details) {
    int N = n+order;
    const char* method = m == 2 ? "y_2" : "y_m";
    std::cout << "\n" << (order == 1 ? "Основная" : "Сдвинутая")
              << " сетка: n=" << n << ", размер матрицы " << N << 'x' << N
              << ", h=" << std::fixed << std::setprecision(OUTPUT_PRECISION) << 1.0/n << '\n';

    // Общие коэффициенты системы и результат обычной прогонки
    if (details) {
        std::cout << "Последовательная прогонка\n" << std::setw(4) << "i";
        header({"xi", "Ai", "Bi", "Ci", "Gi", "si", "ti", "y_seq"}, W);
        std::cout << '\n';
        for (int i = 0; i < N; ++i) {
            double x = (i-(order == 2 ? 0.5 : 0))/n;
            std::cout << std::setw(4) << i;
            for (double v : {x, a.A[i], a.B[i], a.C[i], a.G[i], seq.s[i], seq.t[i], seq.y[i]}) number(v);
            std::cout << '\n';
        }
    }

    // Для встречной прогонки s связывает с соседом в направлении центра
    // Для блочной прогонки внутренние строки связываются с концами блоков
    std::cout << '\n' << (m == 2 ? "Встречная прогонка" : "Блочная прогонка")
              << " — решение и проверка\n";
    printBlocks(N, m);
    if (details) {
        if (m == 2) std::cout << "s, t: y[i] = s[i]*y[i+1]+t[i] слева, s[i]*y[i-1]+t[i] справа\n";
        else std::cout << "l, s, t: y[i] = l[i]*y[L-1]+s[i]*y[R]+t[i] при i<R;\n"
                       << "для последней строки блока y[R] = l[R]*y[L-1]+s[R]*y[R+1]+t[R]\n";
    }
    Vector rSeq = residual(a, seq.y), rAlt = residual(a, alt.y);
    std::string err = std::string(method)+"-y*";
    std::string diff = std::string(method)+"-y_seq";
    std::string res = m == 2 ? "R_2" : "R_m";
    std::cout << std::setw(4) << "i";
    if (details) {
        std::cout << std::setw(4) << "k";
        if (m > 2) header({"li"}, W);
        header({"si", "ti"}, W);
    } else header({"xi", "y_seq"}, W);
    header({method, "y*"}, W);
    header({err.c_str(), diff.c_str(), "R_seq", res.c_str()}, E);
    std::cout << '\n';
    int k = 0;
    double maxDiff = 0;
    for (int i = 0; i < N; ++i) {
        double x = (i-(order == 2 ? 0.5 : 0))/n;
        double ex = exact(z, x);
        while (k+1 < m && i >= N*(k+1)/m) ++k;
        std::cout << std::setw(4) << i;
        if (details) {
            std::cout << std::setw(4) << k+1;
            if (m > 2) number(alt.l[i]);
            number(alt.s[i]); number(alt.t[i]);
        } else { number(x); number(seq.y[i]); }
        number(alt.y[i]); number(ex);
        error(alt.y[i]-ex); error(alt.y[i]-seq.y[i]); error(rSeq[i]); error(rAlt[i]);
        std::cout << '\n';
        double d = std::abs(alt.y[i]-seq.y[i]);
        if (!std::isfinite(d))
            throw std::runtime_error("Неконечное расхождение решений");
        if (d > maxDiff) maxDiff = d;
    }
    std::cout << "Макс. |" << method << "-y_seq| =";
    error(maxDiff);
    std::cout << '\n';
}

// Итоговое уточнение обоих порядков в общих узлах основной сетки
void printComparison(const Problem& z, int n, const Vector& y1, const Vector& y2) {
    std::cout << "\nУточнение по Ричардсону на основной сетке\n"
              << "y_ut1 — O(h), y_ut2 — O(h^2), y* — точное значение\n";
    std::cout << std::setw(4) << "i";
    header({"xi", "y*", "y_ut1"}, W);
    header({"y_ut1-y*"}, E);
    header({"y_ut2"}, W);
    header({"y_ut2-y*"}, E);
    std::cout << '\n';
    for (int i = 0; i <= n; ++i) {
        double x = (double)i/n, ex = exact(z, x);
        std::cout << std::setw(4) << i;
        number(x); number(ex); number(y1[i]); error(y1[i]-ex);
        number(y2[i]); error(y2[i]-ex);
        std::cout << '\n';
    }
    std::cout << std::fixed << std::setprecision(OUTPUT_PRECISION);
}
