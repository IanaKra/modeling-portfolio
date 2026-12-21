#pragma once
#include <vector>
#include <stdexcept>

using Vector = std::vector<double>;

// Матрица с доступом к элементам через at(i, j)
struct Matrix {
    int rows, cols;
    std::vector<double> data;

    Matrix(int r = 0, int c = 0) : rows(r), cols(c) {
        if (r < 0 || c < 0)
            throw std::invalid_argument("Отрицательный размер матрицы");
        data.resize(static_cast<std::size_t>(r) * c);
    }

    double& at(int i, int j) {
        if (i < 0 || i >= rows || j < 0 || j >= cols)
            throw std::out_of_range("Индекс матрицы");
        return data.at(static_cast<std::size_t>(i) * cols + j);
    }

    double at(int i, int j) const {
        if (i < 0 || i >= rows || j < 0 || j >= cols)
            throw std::out_of_range("Индекс матрицы");
        return data.at(static_cast<std::size_t>(i) * cols + j);
    }
};

// Собственные числа и собственные векторы по столбцам
struct Spectrum {
    Vector values;
    Matrix vectors;
};
