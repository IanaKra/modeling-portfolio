#include "grid.hpp"
#include <random>
#include <stdexcept>

// Генерация коэффициентов функций и граничных условий на [0,1]
Problem generate() {
    std::mt19937 gen(std::random_device{}());
    std::uniform_real_distribution<double> pos(1.0, 10.0);
    std::uniform_real_distribution<double> val(-10.0, 10.0);
    Problem z{};

    // p, q, r — линейные функции, c — коэффициенты кубического многочлена
    // Положительность p и r на всем отрезке [0,1]
    do {
        z.p = {pos(gen), val(gen)};
    } while (z.p[0]+z.p[1] < 1);
    do {
        z.r = {pos(gen), val(gen)};
    } while (z.r[0]+z.r[1] < 1);
    z.q = {val(gen), val(gen)};
    z.c = {val(gen), val(gen), val(gen), val(gen)};
    z.alpha1 = pos(gen);
    z.alpha2 = pos(gen);
    z.beta1 = pos(gen);
    z.beta2 = pos(gen);
    // Правые части граничных условий из заданного точного решения
    z.alpha = z.alpha1*exact(z, 0) - z.alpha2*exactFirst(z, 0);
    z.beta = z.beta1*exact(z, 1) + z.beta2*exactFirst(z, 1);
    return z;
}

// Значение линейной функции
static double linear(const Vector& c, double x) {
    return c[0] + c[1]*x;
}

// Точное решение и его производные
double exact(const Problem& z, double x) {
    return z.c[0] + z.c[1]*x + z.c[2]*x*x + z.c[3]*x*x*x;
}

// Первая производная точного решения
double exactFirst(const Problem& z, double x) {
    return z.c[1] + 2*z.c[2]*x + 3*z.c[3]*x*x;
}

// Вторая производная точного решения
double exactSecond(const Problem& z, double x) {
    return 2*z.c[2] + 6*z.c[3]*x;
}

// Правая часть дифференциального уравнения
double f(const Problem& z, double x) {
    return -linear(z.p, x)*exactSecond(z, x)
        + linear(z.q, x)*exactFirst(z, x)
        + linear(z.r, x)*exact(z, x);
}

// Коэффициенты f(x) после раскрытия скобок в L(y*) для вывода задачи
Vector fCoefficients(const Problem& z) {
    const Vector &p = z.p, &q = z.q, &r = z.r, &c = z.c;
    return {
        -2*p[0]*c[2] + q[0]*c[1] + r[0]*c[0],
        -6*p[0]*c[3] - 2*p[1]*c[2] + 2*q[0]*c[2]
            + q[1]*c[1] + r[0]*c[1] + r[1]*c[0],
        -6*p[1]*c[3] + 3*q[0]*c[3] + 2*q[1]*c[2]
            + r[0]*c[2] + r[1]*c[1],
        3*q[1]*c[3] + r[0]*c[3] + r[1]*c[2],
        r[1]*c[3]
    };
}

// Построение трехдиагональной системы на основной или сдвинутой сетке
System build(const Problem& z, int n, int order) {
    if (n < 2 || (order != 1 && order != 2))
        throw std::runtime_error("Некорректные параметры сетки");
    double h = 1.0/n;
    // На основной сетке n+1 узлов, на сдвинутой n+2
    int N = n+order;
    System a{Vector(N), Vector(N), Vector(N), Vector(N)};

    // Граничные строки для O(h)
    if (order == 1) {
        a.B[0] = h*z.alpha1 + z.alpha2;
        a.C[0] = z.alpha2;
        a.G[0] = -h*z.alpha;
        a.A[N-1] = z.beta2;
        a.B[N-1] = h*z.beta1 + z.beta2;
        a.G[N-1] = -h*z.beta;
    }
    // Граничные строки для O(h^2)
    else {
        a.B[0] = h*z.alpha1 + 2*z.alpha2;
        a.C[0] = 2*z.alpha2 - h*z.alpha1;
        a.G[0] = -2*h*z.alpha;
        a.A[N-1] = 2*z.beta2 - h*z.beta1;
        a.B[N-1] = h*z.beta1 + 2*z.beta2;
        a.G[N-1] = -2*h*z.beta;
    }

    // Внутренние строки системы
    for (int i = 1; i < N-1; ++i) {
        double x = i*h - (order == 2 ? h/2 : 0);
        double p = linear(z.p, x);
        double q = linear(z.q, x);
        double r = linear(z.r, x);
        a.A[i] = -p - q*h/2;
        a.C[i] = -p + q*h/2;
        a.B[i] = a.A[i] + a.C[i] - h*h*r;
        a.G[i] = h*h*f(z, x);
    }
    return a;
}

// Перенос решения на основную сетку
Vector mainGrid(const Vector& y, int order) {
    // Основная сетка уже совпадает, для сдвинутой берем средние
    if (order == 1) return y;
    Vector v(y.size()-1);
    for (int i = 0; i < (int)v.size(); ++i)
        v[i] = (y[i]+y[i+1])/2;
    return v;
}
