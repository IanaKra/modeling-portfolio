#include "common.hpp"
#include "jacobi.hpp"

#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>
#include <numeric>
#include <stdexcept>

// Построение единичной матрицы E.
Mat identity(int n) {
    Mat E(n, Vec(n));
    for (int i = 0; i < n; ++i)
        E[i][i] = 1;
    return E;
}

// Умножение матрицы на вектор.
Vec mul(const Mat& A, const Vec& x) {
    Vec y(A.size());
    for (size_t i = 0; i < A.size(); ++i)
        y[i] = dot(A[i], x);
    return y;
}

// Скалярное произведение двух вещественных векторов.
double dot(const Vec& a, const Vec& b) {
    return std::inner_product(a.begin(), a.end(), b.begin(), 0.0);
}

// Евклидова норма: ||x||2 = sqrt(sum(x_i^2)).
// hypot позволяет вычислять норму без лишнего риска переполнения.
double norm(const Vec& x) {
    double r = 0;
    for (double v : x)
        r = std::hypot(r, v);
    return r;
}

// Нормирование до единичной длины, как требуется в задании.
Vec normalized(Vec x) {
    double d = norm(x);
    if (!(d > 0) || !std::isfinite(d))
        throw std::runtime_error("Невозможно нормировать вектор");
    for (double& v : x)
        v /= d;
    return x;
}

// Сдвиг матрицы: B или W = A - sigma E (стр. 27 и 31).
Mat shift(Mat A, double sigma) {
    for (size_t i = 0; i < A.size(); ++i)
        A[i][i] -= sigma;
    return A;
}

// Решение СЛАУ методом Гаусса с выбором главного элемента.
// Вспомогательная операция для WZ = Y, указанная на стр. 32–34.
Vec solve(Mat A, Vec b) {
    int n = static_cast<int>(A.size());

    // Прямой ход.
    for (int k = 0; k < n; ++k) {
        int p = k;
        for (int i = k + 1; i < n; ++i)
            if (std::abs(A[i][k]) > std::abs(A[p][k]))
                p = i;
        if (A[p][k] == 0)
            throw std::runtime_error("W вырождена: необходим другой сдвиг");
        std::swap(A[p], A[k]);
        std::swap(b[p], b[k]);

        for (int i = k + 1; i < n; ++i) {
            double m = A[i][k] / A[k][k];
            A[i][k] = 0;
            for (int j = k + 1; j < n; ++j)
                A[i][j] -= m * A[k][j];
            b[i] -= m * b[k];
        }
    }

    // Обратный ход.
    Vec x(n);
    for (int i = n - 1; i >= 0; --i) {
        double t = b[i];
        for (int j = i + 1; j < n; ++j)
            t -= A[i][j] * x[j];
        x[i] = t / A[i][i];
        if (!std::isfinite(x[i]))
            throw std::runtime_error("Сбой решения WZ=Y");
    }
    return x;
}

// Апостериорная оценка погрешности собственного числа (15).
double errorAP(const Mat& A, double l, const Vec& x) {
    Vec r = mul(A, x);
    for (size_t i = 0; i < x.size(); ++i)
        r[i] -= l * x[i];
    return norm(r) / norm(x);
}

// Уточнение по Эйткену (31): a, b, c — три соседних приближения.
// NaN обозначает, что деление на практически нулевой знаменатель недопустимо.
double aitken(double a, double b, double c) {
    double den = c - 2 * b + a;
    double threshold = 16 * std::numeric_limits<double>::epsilon()
                       * std::max({1.0, std::abs(a), std::abs(b), std::abs(c)});
    if (std::abs(den) <= threshold)
        return std::numeric_limits<double>::quiet_NaN();
    return (c * a - b * b) / den;
}

// Опорный спектр: повторный расчёт Якоби с повышенной точностью.
// Не является независимой библиотечной проверкой; только для сравнения.
Spectrum reference(const Mat& A) {
    return jacobi(A, 1e-13, false);
}

// Упорядочение по убыванию модулей (16) с сохранением соответствия векторов.
Spectrum sorted(Spectrum s) {
    int n = static_cast<int>(s.values.size());
    std::vector<int> idx(n);
    std::iota(idx.begin(), idx.end(), 0);
    std::stable_sort(idx.begin(), idx.end(), [&](int i, int j) {
        return std::abs(s.values[i]) > std::abs(s.values[j]);
    });
    Spectrum t{Vec(n), Mat(n, Vec(n))};
    for (int j = 0; j < n; ++j) {
        t.values[j] = s.values[idx[j]];
        for (int i = 0; i < n; ++i)
            t.vectors[i][j] = s.vectors[i][idx[j]];
    }
    return t;
}

// Печать матрицы.
void printMat(const Mat& A) {
    for (const auto& row : A) {
        for (double v : row)
            std::cout << std::setw(19) << std::fixed << std::setprecision(10) << v;
        std::cout << '\n';
    }
}

// Печать вектора.
void printVec(const Vec& x) {
    std::cout << "(";
    for (size_t i = 0; i < x.size(); ++i)
        std::cout << (i ? "; " : "") << std::fixed << std::setprecision(10) << x[i];
    std::cout << ")\n";
}

// Печать пар (lambda_i, x_i).
void printSpectrum(const Spectrum& s) {
    for (size_t j = 0; j < s.values.size(); ++j) {
        std::cout << "lambda[" << j + 1 << "] = " << std::fixed << std::setprecision(12)
                  << s.values[j] << ", x = ";
        Vec x(s.values.size());
        for (size_t i = 0; i < x.size(); ++i)
            x[i] = s.vectors[i][j];
        printVec(x);
    }
}

// Опорные данные, требуемые на стр. 38–39.
void printReference(const Mat& A, const Spectrum& s) {
    std::cout << "Матрица метода:\n";
    printMat(A);
    std::cout << "Якоби с eps=1e-13 (опорные числа и векторы):\n";
    printSpectrum(s);
    std::cout << "lambda1* = " << s.values[0] << "; lambda2*/lambda1* = ";
    if (s.values.size() > 1 && s.values[0] != 0)
        std::cout << s.values[1] / s.values[0];
    else
        std::cout << "--";
    std::cout << '\n';
}

// Диагностика условий (16), (17); опорные векторы не передаются в методы.
void checkStart(const Spectrum& s, const Vec& y) {
    Vec x(y.size());
    for (size_t i = 0; i < y.size(); ++i)
        x[i] = s.vectors[i][0];
    if (std::abs(dot(normalized(y), x)) < 1e-12)
        std::cout << "ВНИМАНИЕ: Y0 ортогонален опорному доминирующему вектору; "
                     "нужное число может не быть найдено.\n";
    if (s.values.size() > 1 && std::abs(std::abs(s.values[0]) - std::abs(s.values[1]))
        < 1e-12 * std::max(1.0, std::abs(s.values[0])))
        std::cout << "ВНИМАНИЕ: условие (16) не выполняется или близко к нарушению.\n";
}

// Таблица 1 (стр. 39), уточнение по Эйткену (31).
// Проверка разделения модулей из стр. 35 используется только для отчёта.
void printTable(const Result& r, const Spectrum& ref) {
    double exact = ref.values[0];
    bool separated = ref.values.size() >= 2 &&
        std::abs(ref.values[0]) > std::abs(ref.values[1]);
    if (ref.values.size() >= 3)
        separated = separated && std::abs(ref.values[1]) > std::abs(ref.values[2]);

    std::cout << "Таблица 1. (15) errap; (31) lambda_A = (c*a-b*b)/(c-2*b+a)\n";
    if (!separated)
        std::cout << "Условие разделения модулей для Эйткена не выполнено.\n";
    std::cout << std::setw(5) << "k";
    for (auto h : {"lambda_k", "lambda_k-prev", "lambda_k-star", "||r||2",
                   "errap", "lambda_A", "lambda_A-star"})
        std::cout << std::setw(19) << h;
    std::cout << '\n';

    auto cell = [](double v) {
        if (std::isfinite(v))
            std::cout << std::setw(19) << std::scientific << std::setprecision(10) << v;
        else
            std::cout << std::setw(19) << "--";
    };
    double nan = std::numeric_limits<double>::quiet_NaN();

    for (size_t i = 0; i < r.steps.size(); ++i) {
        const auto& s = r.steps[i];
        double a = nan;
        if (i >= 2 && separated)
            a = aitken(r.steps[i - 2].lambda, r.steps[i - 1].lambda, s.lambda);
        std::cout << std::setw(5) << s.k;
        cell(s.lambda);
        cell(i ? s.lambda - r.steps[i - 1].lambda : nan);
        cell(s.lambda - exact);
        cell(s.residual);
        cell(s.err);
        cell(a);
        cell(a - exact);
        std::cout << '\n';
    }
    std::cout << "Итог: lambda = " << std::fixed << std::setprecision(12) << r.lambda
              << "; итераций: " << r.iterations() << "; "
              << (r.converged ? "условие остановки выполнено" : "точность не достигнута")
              << "\nx = ";
    printVec(r.x);
    std::cout << "||x||2 = " << norm(r.x) << "; |lambda-lambda*| = "
              << std::scientific << std::abs(r.lambda - exact) << '\n';
}
