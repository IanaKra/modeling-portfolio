#pragma once
#include "types.hpp"
#include <random>

Matrix randomMatrix(int n, double lo, double hi, std::mt19937& gen);
Matrix identity(int n);
Matrix add(const Matrix& A, const Matrix& B);
Matrix scale(const Matrix& A, double c);
Matrix multiply(const Matrix& A, const Matrix& B);
Vector multiply(const Matrix& A, const Vector& x);
Vector add(const Vector& a, const Vector& b);
Vector subtract(const Vector& a, const Vector& b);
double determinant(const Matrix& A);
Matrix inverse(const Matrix& A);
double norm(const Vector& x);
