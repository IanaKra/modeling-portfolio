#pragma once
#include "exact.hpp"
#include "methods.hpp"
#include <string>

std::string formatNumber(double x);
void printMatrix(const Matrix& A);
void printVector(const Vector& x);
void printProblem(const Matrix& A, const Vector& y0, const ExactSolution& exact);
void printSteps(double h, const std::vector<Vector>& exact, const MethodResult& method);
void printDetails(double h, int stride, int startSteps, const std::vector<Vector>& exact,
                  const Vector& lambda, const std::vector<MethodResult>& methods);
void printTable(double h, int stride, const std::vector<Vector>& exact,
                const Vector& lambda, const std::vector<MethodResult>& methods);
