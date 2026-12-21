#include "matrix.hpp"
#include <cmath>

// Генерация произвольной, не обязательно симметричной матрицы
Matrix randomMatrix(int n, double lo, double hi, std::mt19937& gen) {
    if (n <= 0 || !std::isfinite(lo) || !std::isfinite(hi) || lo >= hi)
        throw std::invalid_argument("Некорректные параметры генерации");
    std::uniform_real_distribution<double> dist(lo, hi);
    Matrix A(n, n);
    for (double& x : A.data) x = dist(gen);
    return A;
}

// Единичная матрица
Matrix identity(int n) {
    Matrix E(n, n);
    for (int i = 0; i < n; ++i) E.at(i, i) = 1.0;
    return E;
}

// Сложение матриц
Matrix add(const Matrix& A, const Matrix& B) {
    if (A.rows != B.rows || A.cols != B.cols)
        throw std::invalid_argument("Размеры матриц не совпадают");
    Matrix C(A.rows, A.cols);
    for (std::size_t i = 0; i < C.data.size(); ++i)
        C.data[i] = A.data[i] + B.data[i];
    return C;
}

// Умножение матрицы на число
Matrix scale(const Matrix& A, double c) {
    Matrix B = A;
    for (double& x : B.data) x *= c;
    return B;
}

// Умножение матриц
Matrix multiply(const Matrix& A, const Matrix& B) {
    if (A.cols != B.rows)
        throw std::invalid_argument("Несогласованные размеры матриц");
    Matrix C(A.rows, B.cols);
    for (int i = 0; i < A.rows; ++i)
        for (int j = 0; j < B.cols; ++j)
            for (int k = 0; k < A.cols; ++k)
                C.at(i, j) += A.at(i, k) * B.at(k, j);
    return C;
}

// Умножение матрицы на вектор
Vector multiply(const Matrix& A, const Vector& x) {
    if (static_cast<std::size_t>(A.cols) != x.size())
        throw std::invalid_argument("Несогласованные размеры матрицы и вектора");
    Vector y(A.rows);
    for (int i = 0; i < A.rows; ++i)
        for (int j = 0; j < A.cols; ++j)
            y.at(i) += A.at(i, j) * x.at(j);
    return y;
}

// Сложение векторов
Vector add(const Vector& a, const Vector& b) {
    if (a.size() != b.size()) throw std::invalid_argument("Размеры векторов");
    Vector c(a.size());
    for (std::size_t i = 0; i < a.size(); ++i) c[i] = a[i] + b[i];
    return c;
}

// Вычитание векторов
Vector subtract(const Vector& a, const Vector& b) {
    if (a.size() != b.size()) throw std::invalid_argument("Размеры векторов");
    Vector c(a.size());
    for (std::size_t i = 0; i < a.size(); ++i) c[i] = a[i] - b[i];
    return c;
}

// Определитель матрицы 2 на 2
double determinant(const Matrix& A) {
    if (A.rows != 2 || A.cols != 2)
        throw std::invalid_argument("Ожидается матрица 2 на 2");
    return A.at(0, 0)*A.at(1, 1) - A.at(0, 1)*A.at(1, 0);
}

// Обратная матрица 2 на 2
Matrix inverse(const Matrix& A) {
    double d = determinant(A);
    if (d == 0 || !std::isfinite(d))
        throw std::runtime_error("Матрица вырождена");
    Matrix B(2, 2);
    B.at(0, 0) = A.at(1, 1)/d;
    B.at(0, 1) = -A.at(0, 1)/d;
    B.at(1, 0) = -A.at(1, 0)/d;
    B.at(1, 1) = A.at(0, 0)/d;
    return B;
}

// Евклидова норма вектора
double norm(const Vector& x) {
    double s = 0;
    for (double v : x) s = std::hypot(s, v);
    return s;
}
