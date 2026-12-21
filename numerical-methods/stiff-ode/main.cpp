#include "matrix.hpp"
#include "exact.hpp"
#include "methods.hpp"
#include "io.hpp"
#include <iostream>
#include <exception>
#ifdef _WIN32
#include <windows.h>
#endif

// Настройки
const bool SHOW_DETAILS = true;
const bool SHOW_STEPS = false;
const double MIN_STIFFNESS = 10;
const int START_STEPS = 100;

int main() {
#ifdef _WIN32
    SetConsoleOutputCP(CP_UTF8);
#endif
    try {
        // Исходные данные
        Vector y0 = {1, 1};
        std::mt19937 gen(std::random_device{}());
        Matrix A = randomMatrix(2, -10, 10, gen);
        Vector lambda;

        // Генерируем заново, пока матрица не удовлетворяет условиям
        while (!eigenvalues(A, lambda) ||
               lambda[1]/lambda[0] < MIN_STIFFNESS) {
            A = randomMatrix(2, -10, 10, gen);
        }

        // Построение аналитического решения
        ExactSolution exact = buildExact(A, lambda, y0);
        printProblem(A, y0, exact);

        // Точное решение в шести точках с шагом 0.1
        std::vector<Vector> reference(6);
        reference[0] = y0;
        for (int i = 1; i <= 5; ++i)
            reference[i] = exactValue(exact, i*0.1);

        // 10 шагов при h = 0.05 и 50 шагов при h = 0.01
        int counts[] = {10, 50};
        for (int N : counts) {
            double h = 0.5/N;
            int stride = N/5;

            // Расчет методов и вывод
            std::vector<MethodResult> methods = solveMethods(A, y0, lambda, h, N, START_STEPS);
            if (SHOW_STEPS) {
                // Точные значения в промежуточных точках для подробного вывода
                std::vector<Vector> fullReference(N+1);
                fullReference[0] = y0;
                for (int i = 1; i <= N; ++i)
                    fullReference[i] = exactValue(exact, i*h);
                for (int j = 0; j <= 5; ++j)
                    fullReference[j*stride] = reference[j];
                for (const MethodResult& method : methods)
                    printSteps(h, fullReference, method);
            }
            if (SHOW_DETAILS)
                printDetails(h, stride, START_STEPS, reference, lambda, methods);
            printTable(h, stride, reference, lambda, methods);
        }
    } catch (const std::exception& e) {
        std::cerr << "Ошибка: " << e.what() << '\n';
        return 1;
    }
    return 0;
}
