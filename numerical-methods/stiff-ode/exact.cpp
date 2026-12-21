#include "exact.hpp"
#include "matrix.hpp"
#include <cmath>

// Собственные числа из квадратного характеристического уравнения
bool eigenvalues(const Matrix& A, Vector& lambda) {
    double p = A.at(0, 0) + A.at(1, 1);
    double q = determinant(A);
    double D = p*p - 4*q;

    // Нужны два различных вещественных отрицательных числа
    if (D <= 0 || p >= 0 || q <= 0) return false;

    double l2 = (p - std::sqrt(D))/2;
    double l1 = q/l2;
    if (!(l2 < l1 && l1 < 0)) return false;
    lambda = {l1, l2};
    return true;
}

// Собственные векторы и коэффициенты из G*C = Y0
ExactSolution buildExact(const Matrix& A, const Vector& lambda, const Vector& y0) {
    Matrix G(2, 2);
    for (int k = 0; k < 2; ++k) {
        Vector u = {A.at(0, 1), lambda.at(k)-A.at(0, 0)};
        Vector v = {lambda.at(k)-A.at(1, 1), A.at(1, 0)};
        if (norm(v) > norm(u)) u = v;
        double length = norm(u);
        if (length == 0) throw std::runtime_error("Нулевой собственный вектор");
        for (int i = 0; i < 2; ++i)
            G.at(i, k) = u.at(i)/length;
    }
    Vector C = multiply(inverse(G), y0);
    return {lambda, G, C};
}

// Подстановка t в аналитическое решение Y*(t) = G*diag(exp(lambda*t))*C
Vector exactValue(const ExactSolution& exact, double t) {
    Vector z(2);
    for (int k = 0; k < 2; ++k)
        z.at(k) = exact.C.at(k)*std::exp(exact.lambda.at(k)*t);
    return multiply(exact.G, z);
}
