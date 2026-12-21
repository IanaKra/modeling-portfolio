#pragma once
#include <vector>

using Vector = std::vector<double>;

// Три диагонали и правая часть системы
struct System {
    Vector A, B, C, G;
};

// Прогоночные коэффициенты и решение, l используется только для блоков
struct Result {
    Vector s, t, y;
    Vector l;
};
