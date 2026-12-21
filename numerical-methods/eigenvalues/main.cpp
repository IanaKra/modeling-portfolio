#include "jacobi.hpp"
#include "iterations.hpp"

#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <random>
#include <stdexcept>

#ifdef _WIN32
#include <windows.h>
#endif

// Настройки генерации: изменять только размер и границы диапазона.
constexpr int N = 5;
constexpr int MIN_VALUE = -10;
constexpr int MAX_VALUE = 10;
constexpr double EPS = 0.001; // Точность частичной проблемы.

// Генерация случайной вещественной симметричной матрицы.
// Каждый элемент верхнего треугольника генерируется независимо.
// Нижний треугольник заполняется отражением, чтобы A = A^T.
static Mat randomMatrix(int n, int low, int high) {
    if (n < 2 || low > high)
        throw std::runtime_error("Некорректный размер или диапазон");
    std::random_device rd;
    std::mt19937 gen(rd());
    std::uniform_int_distribution<int> d(low, high);
    Mat A(n, Vec(n));
    for (int i = 0; i < n; ++i)
        for (int j = i; j < n; ++j)
            A[i][j] = A[j][i] = d(gen);
    return A;
}

// Последовательное выполнение всех пяти пунктов задания (стр. 36–37).
int main() {
#ifdef _WIN32
    SetConsoleOutputCP(CP_UTF8);
#endif
    try {
        const Mat A = randomMatrix(N, MIN_VALUE, MAX_VALUE);
        const double eps = EPS;
        const Vec y(A.size(), 1.0); // Каждый запуск метода — вектор единиц.

        std::cout << "Задания 3, 4. Проблема собственных значений\n"
                  << "Размер: " << N << "; диапазон: [" << MIN_VALUE << "; "
                  << MAX_VALUE << "]\nИсходная матрица A:\n";
        printMat(A);

        // 1. Полная проблема: метод вращений Якоби с точностью 10^(-6).
        auto j = jacobi(A, 1e-6);
        std::cout << "\nСобственные числа и векторы по Якоби (по убыванию модулей):\n";
        printSpectrum(j);
        for (size_t k = 0; k < A.size(); ++k) {
            Vec x(A.size());
            for (size_t i = 0; i < A.size(); ++i)
                x[i] = j.vectors[i][k];
            std::cout << "(15) lambda[" << k + 1 << "] errap = " << std::scientific
                      << errorAP(A, j.values[k], x) << "; ||x||2 = " << norm(x) << '\n';
        }

        // Опорный спектр: исключительно для сравнения и диагностики, не для итераций.
        const auto ref = reference(A);
        const double exact = ref.values[0];
        printReference(A, ref);

        // 2. Степенной метод, точность eps, формулы (18), (25).
        std::cout << "\n=== 2. СТЕПЕННОЙ МЕТОД ===\n";
        printReference(A, ref);
        checkStart(ref, y);
        auto p = power(A, y, eps);
        printTable(p, ref);

        // 3. Скалярные произведения, точность eps^2, формулы (20), (26).
        std::cout << "\n=== 3. МЕТОД СКАЛЯРНЫХ ПРОИЗВЕДЕНИЙ ===\n";
        printReference(A, ref);
        checkStart(ref, y);
        auto s = scalar(A, y, eps * eps);
        printTable(s, ref);
        std::cout << "Сравнение: степенной k=" << p.iterations() << " при eps; скалярный k="
                  << s.iterations() << " при eps^2. Остановка обоих по (15).\n";
        std::cout << "Примечание (стр. 23): для скалярного метода оценка (15) может быть завышена.\n";

        // 4. Противоположная граница спектра: сдвиг на найденное lambda1.
        std::cout << "\n=== 4. ПРОТИВОПОЛОЖНАЯ ГРАНИЦА СПЕКТРА ===\n"
                  << "B=A-lambda1(A)*E; lambda1(A) = " << std::scientific << p.lambda
                  << "\n(27)–(29) lambda_opp(A)=lambda_opp(B)+lambda1(A)\n";
        const Mat B = shift(A, p.lambda);
        const auto rb = reference(B);
        printReference(B, rb);
        checkStart(rb, y);

        // Повторно применяем тот же степенной метод, но к матрице B.
        auto b = power(B, y, eps);
        printTable(b, rb);
        const double opp = b.lambda + p.lambda;
        const double exactOpp = exact >= 0
            ? *std::min_element(ref.values.begin(), ref.values.end())
            : *std::max_element(ref.values.begin(), ref.values.end());
        std::cout << "(29) lambda_opp(A) = " << b.lambda << " + " << p.lambda << " = "
                  << opp << "; опорное = " << exactOpp << "; (15) errap(A) = "
                  << errorAP(A, opp, b.x) << "\nx_opp = ";
        printVec(b.x);

        // 5. Виландт с параметром, с использованием скалярных произведений (30).
        std::cout << "\n=== 5. МЕТОД ВИЛАНДТА С ПАРАМЕТРОМ ===\n";
        printReference(A, ref);
        checkStart(ref, y);

        // Грубый начальный сдвиг вычисляем самостоятельно, не из опорного спектра.
        std::cout << "Предварительный степенной расчёт с eps0=0.1:\n";
        auto coarse = power(A, y, 0.1);
        printTable(coarse, ref);
        const double l0 = coarse.lambda;
        std::cout << "Начальный сдвиг: " << std::scientific << l0 << '\n';
        auto w = wielandt(A, y, l0, eps);
        printTable(w, ref);

        // Сводка и проверка требуемых собственных чисел.
        std::cout << "\n=== СВОДКА ===\n" << std::scientific << std::setprecision(12)
                  << "Якоби lambda1 = " << j.values[0] << '\n'
                  << "Опорный Якоби lambda1* = " << exact << '\n'
                  << "Степенной = " << p.lambda << "; k=" << p.iterations() << '\n'
                  << "Скалярный = " << s.lambda << "; k=" << s.iterations() << '\n'
                  << "Противоположная граница = " << opp << "; k=" << b.iterations() << '\n'
                  << "Виландт = " << w.lambda << "; k=" << w.iterations() << '\n';

        // Сходимость к некоторому собственному числу не гарантирует, что оно искомое.
        // Здесь проверяем ответ, но не изменяем вычисленные приближения.
        if (!p.converged || !s.converged || !b.converged || !w.converged ||
            std::abs(p.lambda - exact) > eps || std::abs(s.lambda - exact) > eps * eps ||
            std::abs(opp - exactOpp) > eps || std::abs(w.lambda - exact) > eps) {
            std::cout << "ВНИМАНИЕ: хотя бы один метод не достиг требуемого целевого значения. "
                         "Проверьте (16), начальный вектор или сдвиг.\n";
            return 2;
        }
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "Ошибка: " << e.what() << '\n';
        return 1;
    }
}
