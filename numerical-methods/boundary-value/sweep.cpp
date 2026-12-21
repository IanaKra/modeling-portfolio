#include "sweep.hpp"
#include <stdexcept>
#include <cmath>
#include <cstddef>
#include <future>

// Проверка размеров системы
static void check(int N, const System& a) {
    if (N < 1 || a.A.size() != N ||
        a.B.size() != a.A.size() || a.C.size() != a.A.size() ||
        a.G.size() != a.A.size() || a.A[0] != 0 || a.C[N-1] != 0)
        throw std::runtime_error("Некорректная система");
}

// Проверка знаменателя прогонки
static bool badPivot(double d) {
    return d == 0 || !std::isfinite(d);
}

// Последовательная прогонка по формулам презентации
Result sweep(int N, const System& a) {
    check(N, a);
    Result r{Vector(N), Vector(N), Vector(N), {}};

    // Прямой ход: вычисляем коэффициенты s и t сверху вниз
    for (int i = 0; i < N; ++i) {
        double d = a.B[i];
        double g = -a.G[i];
        if (i > 0) {
            d -= a.A[i]*r.s[i-1];
            g += a.A[i]*r.t[i-1];
        }
        if (badPivot(d)) throw std::runtime_error("Нулевой или неконечный знаменатель");
        r.s[i] = a.C[i]/d;
        r.t[i] = g/d;
    }
    // Обратный ход: последнее значение уже известно, восстанавливаем остальные
    r.y[N-1] = r.t[N-1];
    for (int i = N-2; i >= 0; --i)
        r.y[i] = r.s[i]*r.y[i+1] + r.t[i];
    return r;
}

// Встречная прогонка с двух концов без запуска потоков
Result sweep2(int N, const System& a) {
    check(N, a);
    if (N < 2) throw std::runtime_error("Размер системы должен быть не меньше двух");
    // Последняя строка левой части, центральная пара mid и mid+1
    int mid = N/2-1;
    Vector s(N), t(N), y(N);

    // Прямой ход левой части
    std::future<void> left = std::async(std::launch::async, [&]() {
    for (int i = 0; i <= mid; ++i) {
        double d = a.B[i], g = -a.G[i];
        if (i > 0) {
            d -= a.A[i]*s[i-1];
            g += a.A[i]*t[i-1];
        }
        if (badPivot(d)) throw std::runtime_error("Нулевой или неконечный знаменатель прогонки");
        s[i] = a.C[i]/d;
        t[i] = g/d;
    }
    });

    // Прямой ход правой части
    std::future<void> right = std::async(std::launch::async, [&]() {
    for (int i = N-1; i > mid; --i) {
        double d = a.B[i], g = -a.G[i];
        if (i < N-1) {
            d -= a.C[i]*s[i+1];
            g += a.C[i]*t[i+1];
        }
        if (badPivot(d)) throw std::runtime_error("Нулевой или неконечный знаменатель прогонки");
        s[i] = a.A[i]/d;
        t[i] = g/d;
    }
    });

    // Ожидаем завершения обоих потоков
    left.get();
    right.get();

    // Решение центральной системы 2 на 2 методом Крамера
    double det = 1-s[mid]*s[mid+1];
    if (badPivot(det)) throw std::runtime_error("Нулевой или неконечный определитель центральной системы");
    y[mid] = (t[mid]+s[mid]*t[mid+1])/det;
    y[mid+1] = (t[mid+1]+s[mid+1]*t[mid])/det;

    // Восстановление левой и правой частей
    std::future<void> backLeft = std::async(std::launch::async, [&]() {
        for (int i = mid-1; i >= 0; --i)
            y[i] = s[i]*y[i+1]+t[i];
    });
    std::future<void> backRight = std::async(std::launch::async, [&]() {
        for (int i = mid+2; i < N; ++i)
            y[i] = s[i]*y[i-1]+t[i];
    });

    backLeft.get();
    backRight.get();

    return {s, t, y, {}};
}

// Блочная прогонка на m блоках без запуска потоков
Result sweepM(int N, const System& a, int m) {
    check(N, a);
    if (m < 3 || m > N) throw std::runtime_error("Неверное число блоков");
    Vector l(N), s(N), t(N), y(N);
    System small{Vector(m), Vector(m), Vector(m), Vector(m)};

    std::vector<std::future<void>> threads;

    // Прямое и обратное исключение внутри независимых блоков
    for (int k = 0; k < m; ++k) {
        threads.push_back(std::async(std::launch::async, [&, k]() {
            int L = N*k/m;
            int R = N*(k+1)/m-1;
            // Сохраняем связь с неизвестной y[L-1] предыдущего блока
            for (int i = L; i <= R; ++i) {
                double d = a.B[i], g = -a.G[i], c = a.A[i];
                if (i > L) {
                    d -= a.A[i]*s[i-1];
                    g += a.A[i]*t[i-1];
                    c = a.A[i]*l[i-1];
                }
                if (badPivot(d)) throw std::runtime_error("Нулевой или неконечный знаменатель блочной прогонки");
                l[i] = c/d;
                s[i] = a.C[i]/d;
                t[i] = g/d;
            }
            // Внутренние строки выражаем через y[L-1] и y[R]
            // Строку R сохраняем для сокращенной системы
            for (int i = R-2; i >= L; --i) {
                l[i] += s[i]*l[i+1];
                t[i] += s[i]*t[i+1];
                s[i] *= s[i+1];
            }
        }));
    }


    // Ожидаем завершения всех потоков
    for (int k = 0; k < m; ++k)
        threads[k].get();

    // Построение сокращенной трехдиагональной системы
    for (int k = 0; k < m; ++k) {
        int R = N*(k+1)/m-1;
        small.A[k] = l[R];
        small.B[k] = 1;
        small.G[k] = -t[R];
        if (k+1 < m) {
            int nextR = N*(k+2)/m-1;
            // Если следующий блок состоит из одной строки, ее неизвестная уже граничная
            if (R+1 == nextR) {
                small.C[k] = s[R];
            } else {
                small.B[k] -= s[R]*l[R+1];
                small.C[k] = s[R]*s[R+1];
                small.G[k] -= s[R]*t[R+1];
            }
        }
    }
    // Решаем систему для последних неизвестных каждого блока
    Vector z = sweep(m, small).y;

    // Восстановление всех неизвестных после решения малой системы
    std::vector<std::future<void>> backThreads;
    for (int k = 0; k < m; ++k) {
        backThreads.push_back(std::async(std::launch::async, [&, k]() {
            int L = N*k/m;
            int R = N*(k+1)/m-1;
            double left = k == 0 ? 0 : z[k-1];
            y[R] = z[k];
            for (int i = L; i < R; ++i)
                y[i] = l[i]*left+s[i]*z[k]+t[i];
        }));
    }

    for (int k = 0; k < m; ++k)
        backThreads[k].get();

    return {s, t, y, l};
}

// Покомпонентная невязка M*Y-G исходной трехдиагональной системы
Vector residual(const System& a, const Vector& y) {
    int N = static_cast<int>(y.size());
    check(N, a);
    Vector r(N);
    for (int i = 0; i < N; ++i) {
        r[i] = -a.B[i]*y[i]-a.G[i];
        if (i > 0) r[i] += a.A[i]*y[i-1];
        if (i < N-1) r[i] += a.C[i]*y[i+1];
    }
    return r;
}
