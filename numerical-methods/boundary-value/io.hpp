#pragma once
#include "grid.hpp"

// Число знаков после запятой в обычном и научном выводе
constexpr int OUTPUT_PRECISION = 8;
constexpr int ERROR_PRECISION = 3;

void printProblem(const Problem& z);
void printCase(const Problem& z, int n, int order, const System& a,
               const Result& seq, const Result& alt, int m, bool details);
void printComparison(const Problem& z, int n, const Vector& y1, const Vector& y2);
