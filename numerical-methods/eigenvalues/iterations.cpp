#include "iterations.hpp"

#include <cmath>
#include <iomanip>
#include <iostream>
#include <stdexcept>

// Общая запись шага: вектор и оценка относятся к одной паре (lambda,x).
static void record(Result& r, const Mat& A, double l, const Vec& y, int k) {
    Vec x = normalized(y);
    double e = errorAP(A, l, x);
    r.lambda = l;
    r.x = x;
    r.steps.push_back({k, l, e * norm(x), e, x});
}

// Общий цикл степенного метода (18), (25) и метода скалярных произведений (20), (26).
// У методов одинаковая последовательность направлений Y, отличаются формулы lambda.
static Result iterate(const Mat& A, Vec y, double eps, bool scal, bool verbose) {
    Result r{0, normalized(y), {}, false};

    // Формулы и начальные данные.
    if (verbose) {
        if (scal) {
            std::cout << "(20), (26) lambda=(AY,Y)/(Y,Y)\n"
                      << "(22) ошибка O(|lambda2/lambda1|^(2k))\n";
        } else {
            std::cout << "(18) lambda=y_i(k+1)/y_i(k)\n"
                      << "(19) ошибка O(|lambda2/lambda1|^k)\n"
                      << "(25) lambda=Z[p], Y[p]=1\n";
        }
        std::cout << "(16) |lambda1|>|lambda2|>=...; (17) Y0=sum(alpha_i*x_i)\n"
                  << "Y(k+1)=A*Y(k); (23),(24) Y=Y/Y[p], p=argmax |Y_i|\n"
                  << "(15) errap=||A*x-lambda*x||2/||x||2\n"
                  << "Точность = " << std::scientific << eps << "; Y0 = ";
        printVec(y);
    }

    for (int k = 1; k <= 10000; ++k) {
        // (23), (24): нормируем по максимальной по модулю компоненте,
        // сохраняя её знак. После деления Y[p] = 1.
        size_t p = 0;
        for (size_t i = 1; i < y.size(); ++i)
            if (std::abs(y[i]) > std::abs(y[p]))
                p = i;
        double d = y[p];
        if (d == 0 || !std::isfinite(d))
            break;
        for (double& v : y)
            v /= d;

        // Умножение на A, затем вычисление lambda по формуле своего метода.
        Vec z = mul(A, y);
        double l = scal ? dot(z, y) / dot(y, y) : z[p];
        if (!std::isfinite(l))
            break;
        record(r, A, l, y, k);

        // Вывод вычислений текущей итерации.
        if (verbose) {
            std::cout << "\nk=" << k << "; p=" << p + 1 << "; делитель=" << d
                      << "; Y норм. = ";
            printVec(y);
            std::cout << "Z=A*Y = ";
            printVec(z);
            std::cout << std::scientific << std::setprecision(12);
            if (scal)
                std::cout << "(26) lambda = " << dot(z, y) << " / " << dot(y, y)
                          << " = " << l;
            else
                std::cout << "(25) lambda = Z[" << p + 1 << "] = " << l;
            std::cout << "; (15) errap = " << r.steps.back().err << '\n';
        }

        // Для обоих методов используем оценку (15), а не неизвестное точное число.
        if (r.steps.back().err <= eps) {
            r.converged = true;
            break;
        }
        y = z;
    }
    return r;
}

// Степенной метод — формулы (18), (25).
Result power(const Mat& A, Vec y, double eps, bool verbose) {
    return iterate(A, y, eps, false, verbose);
}

// Метод скалярных произведений — формулы (20), (26).
Result scalar(const Mat& A, Vec y, double eps, bool verbose) {
    return iterate(A, y, eps, true, verbose);
}

// Метод Виландта с параметром: стр. 31–34, формула (30).
Result wielandt(const Mat& A, Vec y, double l, double eps) {
    std::cout << "W=A-lambda(k)*E; W*Z=Y (стр. 32–34)\n"
              << "(30) mu=(Z,Y)/(Y,Y)\n"
              << "lambda(k+1)=lambda(k)+1/mu (стр. 34)\n"
              << "(15) errap=||A*x-lambda*x||2/||x||2\n"
              << "Точность = " << std::scientific << eps << "; lambda(0) = " << l
              << "; Y0 = ";
    printVec(y);
    y = normalized(y);
    Result r{l, y, {}, false};
    record(r, A, l, y, 0); // Начальное приближение для таблицы и формулы (31).

    for (int k = 1; k <= 100; ++k) {
        // Проверка перед решением: при точном сдвиге W может стать вырожденной.
        if (errorAP(A, l, y) <= eps) {
            r.converged = true;
            break;
        }

        // Сдвиг матрицы текущим приближением и решение WZ = Y.
        Mat W = shift(A, l);
        std::cout << "\nk=" << k << "; W=A-lambda*E:\n";
        printMat(W);
        std::cout << "Y = ";
        printVec(y);
        Vec z;
        try {
            z = solve(W, y);
        } catch (const std::exception& e) {
            std::cout << e.what() << '\n';
            break;
        }
        std::cout << "Z из W*Z=Y = ";
        printVec(z);

        // Формула (30): приближение к собственному числу W^(-1).
        double num = dot(z, y), den = dot(y, y), mu = num / den;
        if (!std::isfinite(mu) || mu == 0)
            break;

        // Возвращаемся к собственному числу исходной матрицы A (стр. 34).
        double next = l + 1 / mu;
        if (!std::isfinite(next))
            break;
        std::cout << std::scientific << std::setprecision(12)
                  << "(30) mu = " << num << " / " << den << " = " << mu
                  << "\nlambda_new = " << l << " + 1/(" << mu << ") = " << next << '\n';

        // Сохраняем новое приближение и оцениваем его по (15).
        y = normalized(z);
        l = next;
        record(r, A, l, y, k);
        std::cout << "x = ";
        printVec(y);
        std::cout << std::scientific << "(15) errap = " << r.steps.back().err << '\n';
        if (r.steps.back().err <= eps) {
            r.converged = true;
            break;
        }
    }
    return r;
}
