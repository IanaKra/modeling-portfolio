#pragma once
#include "types.hpp"

// Коэффициенты линейных функций, точного многочлена и граничных условий
struct Problem {
    Vector p, q, r, c;
    double alpha1, alpha2, alpha;
    double beta1, beta2, beta;
};

Problem generate();
double exact(const Problem& z, double x);
double exactFirst(const Problem& z, double x);
double exactSecond(const Problem& z, double x);
double f(const Problem& z, double x);
Vector fCoefficients(const Problem& z);
System build(const Problem& z, int n, int order);
Vector mainGrid(const Vector& y, int order);
