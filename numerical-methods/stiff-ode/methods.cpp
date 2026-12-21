#include "methods.hpp"
#include "matrix.hpp"
#include <cmath>

// Матрица перехода интерполяционного метода Адамса второго порядка
Matrix adamsMatrix(const Matrix& A, double h) {
    Matrix E = identity(2);
    return multiply(inverse(add(E, scale(A, -h/2))), add(E, scale(A, h/2)));
}

// Решение одношаговым методом Y[i+1] = W*Y[i]
std::vector<Vector> oneStep(const Matrix& W, const Vector& y0, int N) {
    std::vector<Vector> Y(N+1);
    Y[0] = y0;
    for (int i = 0; i < N; ++i)
        Y[i+1] = multiply(W, Y[i]);
    return Y;
}

// Расчет четырех методов и их характеристических чисел
std::vector<MethodResult> solveMethods(const Matrix& A, const Vector& y0,
                                      const Vector& lambda, double h, int N, int startSteps) {
    if (h <= 0 || N < 1 || startSteps < 1)
        throw std::invalid_argument("Некорректный шаг или число шагов");

    Matrix E = identity(2);
    Matrix W1 = add(E, scale(A, h));
    Matrix W2 = inverse(add(E, scale(A, -h)));
    Matrix W4 = adamsMatrix(A, h);

    MethodResult euler{"Эйлера", oneStep(W1, y0, N), {}};
    MethodResult backward{"Обр. Эйлера", oneStep(W2, y0, N), {}};
    MethodResult midpoint{"Средней точки", std::vector<Vector>(N+1), {}};
    MethodResult adams{"Адамса (инт. 2)", oneStep(W4, y0, N), {}};

    // Разгон средней точки от 0 до h методом Адамса
    Matrix Wstart = adamsMatrix(A, h/startSteps);
    midpoint.Y[0] = y0;
    midpoint.Y[1] = y0;
    for (int j = 0; j < startSteps; ++j)
        midpoint.Y[1] = multiply(Wstart, midpoint.Y[1]);

    // Метод средней точки Y[i+1] = Y[i-1] + 2*h*A*Y[i]
    Matrix W3 = scale(A, 2*h);
    for (int i = 1; i < N; ++i)
        midpoint.Y[i+1] = add(midpoint.Y[i-1], multiply(W3, midpoint.Y[i]));

    // Характеристические числа для каждого собственного числа A
    for (double l : lambda) {
        double z = h*l;
        euler.mu.push_back(1+z);
        backward.mu.push_back(1/(1-z));
        midpoint.mu.push_back(z+std::sqrt(z*z+1));
        midpoint.mu.push_back(z-std::sqrt(z*z+1));
        adams.mu.push_back((1+z/2)/(1-z/2));
    }
    return {euler, backward, midpoint, adams};
}

// Максимальный модуль характеристических чисел
// Метод абсолютно устойчив, если результат меньше единицы
double maxRoot(const Vector& mu) {
    double r = 0;
    for (double x : mu) {
        if (!std::isfinite(x)) throw std::runtime_error("Неконечное характеристическое число");
        if (std::abs(x) > r) r = std::abs(x);
    }
    return r;
}
