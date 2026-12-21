#include "grid.hpp"
#include "sweep.hpp"
#include "io.hpp"
#include <iostream>
#include <stdexcept>

#ifdef _WIN32
#include <windows.h>
#endif

// Уточнение по Ричардсону в совпадающих узлах основной сетки
Vector richardson(const Vector& coarse, const Vector& fine, int order) {
    Vector y(coarse.size());
    for (int i = 0; i < (int)y.size(); ++i)
        y[i] = fine[2*i] + (fine[2*i]-coarse[i])/(order == 1 ? 1 : 3);
    return y;
}

int main() {
#ifdef _WIN32
    SetConsoleOutputCP(CP_UTF8);
#endif

    // Настройки задачи: n — число частей разбиения, не размер матрицы
    const int n = 10;             // Крупная сетка
    const int nFine = 2*n;        // Мелкая сетка, по умолчанию 20
    const int m = 4;              // Число блоков для мелкой сетки
    const bool DETAILS = false;

    try {
        // Одна случайная задача для всех сеток и методов
        Problem z = generate();
        printProblem(z);
        std::cout << "\nR — невязка M*Y-G; k — номер блока с 1, i — номер строки с 0\n";
        Vector y1, y2;

        // Сначала первый порядок, затем второй
        for (int order = 1; order <= 2; ++order) {
            std::cout << "\n========== Порядок O(h" << (order == 2 ? "^2" : "") << ") ==========\n";
            // Крупная сетка: обычная и встречная прогонки
            System a = build(z, n, order);
            Result seq1 = sweep(n+order, a);
            Result alt1 = sweep2(n+order, a);
            printCase(z, n, order, a, seq1, alt1, 2, DETAILS);

            // Мелкая сетка: обычная и блочная прогонки
            System b = build(z, nFine, order);
            Result seq2 = sweep(nFine+order, b);
            Result alt2 = sweepM(nFine+order, b, m);
            printCase(z, nFine, order, b, seq2, alt2, m, DETAILS);

            // Для сдвинутой сетки сначала возвращаемся к основной
            Vector coarse = mainGrid(alt1.y, order);
            Vector fine = mainGrid(alt2.y, order);
            if (order == 1) y1 = richardson(coarse, fine, order);
            else y2 = richardson(coarse, fine, order);
        }
        // Сводная таблица уточненных решений обоих порядков
        printComparison(z, n, y1, y2);
    } catch (const std::exception& e) {
        std::cerr << "Ошибка: " << e.what() << '\n';
        return 1;
    }
}
