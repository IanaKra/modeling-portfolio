#pragma once
#include "common.hpp"

// Степенной метод (18), (25).
Result power(const Mat& A, Vec y, double eps, bool verbose = true);

// Метод скалярных произведений (20), (26).
Result scalar(const Mat& A, Vec y, double eps, bool verbose = true);

// Метод Виландта с параметром (30).
Result wielandt(const Mat& A, Vec y, double lambda, double eps);
