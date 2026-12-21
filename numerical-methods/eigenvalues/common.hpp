#pragma once

#include <string>
#include <vector>

using Vec = std::vector<double>;
using Mat = std::vector<Vec>;

// Собственные числа и соответствующие им собственные векторы (столбцы).
struct Spectrum {
    Vec values;
    Mat vectors;
};

// Данные одной итерации для таблицы 1 на стр. 39 презентации.
struct Step {
    int k;
    double lambda;
    double residual;
    double err;
    Vec x;
};

// Результат решения частичной проблемы собственных значений.
struct Result {
    double lambda;
    Vec x;
    std::vector<Step> steps;
    bool converged;

    int iterations() const { return steps.empty() ? 0 : steps.back().k; }
};

Mat identity(int n);
Vec mul(const Mat& A, const Vec& x);
double dot(const Vec& a, const Vec& b);
double norm(const Vec& x);
Vec normalized(Vec x);
Mat shift(Mat A, double sigma);
Vec solve(Mat A, Vec b);
double errorAP(const Mat& A, double lambda, const Vec& x);
double aitken(double a, double b, double c);
Spectrum reference(const Mat& A);
Spectrum sorted(Spectrum s);
void printMat(const Mat& A);
void printVec(const Vec& x);
void printSpectrum(const Spectrum& s);
void printTable(const Result& r, const Spectrum& ref);
void printReference(const Mat& A, const Spectrum& s);
void checkStart(const Spectrum& s, const Vec& y);
