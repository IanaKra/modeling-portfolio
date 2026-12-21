#include "jacobi.hpp"

#include <cmath>
#include <iostream>
#include <iomanip>
#include <stdexcept>

// Метод вращений Якоби: формулы (5), (6), (8), (10), (13), (14).
// A передаётся по значению: исходная матрица не меняется.
Spectrum jacobi(Mat A, double eps, bool verbose) {
    int n = static_cast<int>(A.size());
    Mat X = identity(n);
    if (verbose) {
    std::cout << "\n=== 1. МЕТОД ВРАЩЕНИЙ ЯКОБИ ===\n"
              << "(5) A'=V^T*A*V; (6) c=cos(phi), s=sin(phi)\n"
              << "(8) t^2=sum(a_ij^2), i!=j\n"
              << "(10) tan(2phi)=2*a_pq/(a_pp-a_qq)\n"
              << "(13) a'_ip=c*a_ip+s*a_iq; a'_iq=-s*a_ip+c*a_iq\n"
              << "(13) a'_pp=c^2*a_pp+2*c*s*a_pq+s^2*a_qq\n"
              << "(13) a'_qq=s^2*a_pp-2*c*s*a_pq+c^2*a_qq; a'_pq=0\n"
              << "(14) X'=X*V; X(0)=E\neps = " << std::scientific << eps
              << "\nA(0):\n";
    printMat(A);
    std::cout << "X(0):\n";
    printMat(X);
    }

    for (int k = 0; k < 100000; ++k) {
        // Выбор максимального по модулю наддиагонального элемента.
        int p = 0, q = 1;
        double mx = 0, t2 = 0;
        for (int i = 0; i < n; ++i) {
            for (int j = i + 1; j < n; ++j) {
                double a = std::abs(A[i][j]);
                t2 += 2 * a * a; // По симметрии учитываем обе половины матрицы (8).
                if (a > mx) {
                    mx = a;
                    p = i;
                    q = j;
                }
            }
        }

        // Условие окончания, стр. 16.
        if (verbose) std::cout << "k=" << k << "; (8) t^2=" << std::scientific << t2
                  << "; max |a_ij|=" << mx << '\n';
        if (mx < eps) {
            Vec l(n);
            for (int i = 0; i < n; ++i)
                l[i] = A[i][i];
            if (verbose) std::cout << "Стоп: max |a_ij| < eps\n";
            return sorted({l, X});
        }

        // Формулы (6), (10): угол, синус и косинус вращения.
        double app = A[p][p], aqq = A[q][q], apq = A[p][q];
        double phi = app == aqq ? std::acos(-1.0) / 4
                               : 0.5 * std::atan(2 * apq / (app - aqq));
        double c = std::cos(phi), s = std::sin(phi);
        if (verbose) std::cout << "p=" << p + 1 << ", q=" << q + 1 << "; a_pq=" << apq
                  << "; a_pp=" << app << "; a_qq=" << aqq << '\n';
        if (verbose) std::cout << "(10) phi=" << phi << "; (6) c=" << c << "; s=" << s << '\n';

        // Формула (13): изменяем только две строки и два столбца.
        // Старые элементы u, v сохраняются до изменения обоих значений.
        for (int i = 0; i < n; ++i) {
            if (i == p || i == q)
                continue;
            double u = A[i][p], v = A[i][q];
            A[i][p] = A[p][i] = c * u + s * v;
            A[i][q] = A[q][i] = -s * u + c * v;
        }

        // Диагональные элементы и обнуление выбранной пары (13).
        A[p][p] = c * c * app + 2 * c * s * apq + s * s * aqq;
        A[q][q] = s * s * app - 2 * c * s * apq + c * c * aqq;
        A[p][q] = A[q][p] = 0;

        // Формула (14): накопление вращений без построения V.
        for (int i = 0; i < n; ++i) {
            double u = X[i][p], v = X[i][q];
            X[i][p] = c * u + s * v;
            X[i][q] = -s * u + c * v;
        }

        // Полный вывод текущего преобразования.
        if (verbose) {
        std::cout << "A(" << k + 1 << ") по (13):\n";
        printMat(A);
        std::cout << "X(" << k + 1 << ") по (14):\n";
        printMat(X);
        }
    }
    throw std::runtime_error("Якоби: превышен предел итераций");
}
