#pragma once
#include "types.hpp"

Result sweep(int N, const System& a);
Result sweep2(int N, const System& a);
Result sweepM(int N, const System& a, int m);
Vector residual(const System& a, const Vector& y);
