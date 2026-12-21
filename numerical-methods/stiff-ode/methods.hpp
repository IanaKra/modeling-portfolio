#pragma once
#include "types.hpp"
#include <string>

struct MethodResult {
    std::string name;
    std::vector<Vector> Y;
    Vector mu;
};

std::vector<MethodResult> solveMethods(const Matrix& A, const Vector& y0,
                                      const Vector& lambda, double h, int N, int startSteps);
double maxRoot(const Vector& mu);
