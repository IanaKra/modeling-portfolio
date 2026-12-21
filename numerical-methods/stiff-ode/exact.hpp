#pragma once
#include "types.hpp"

struct ExactSolution {
    Vector lambda;
    Matrix G;
    Vector C;
};

bool eigenvalues(const Matrix& A, Vector& lambda);
ExactSolution buildExact(const Matrix& A, const Vector& lambda, const Vector& y0);
Vector exactValue(const ExactSolution& exact, double t);
