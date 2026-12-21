#include "io.hpp"
#include "matrix.hpp"
#include <cmath>
#include <iomanip>
#include <iostream>
#include <sstream>

// Поправка ширины столбца для русских букв в UTF-8
int columnWidth(const std::string& text, int width) {
    for (unsigned char c : text)
        if (c >= 128 && c < 192) ++width;
    return width;
}

// 12 знаков после запятой или не менее трех значащих цифр
std::string formatNumber(double x) {
    if (x == 0) return "0";
    std::ostringstream out;
    if (std::abs(x) < 1e-10)
        out << std::scientific << std::setprecision(2) << x;
    else
        out << std::fixed << std::setprecision(12) << x;
    return out.str();
}

// Вывод матрицы
void printMatrix(const Matrix& A) {
    for (int i = 0; i < A.rows; ++i) {
        for (int j = 0; j < A.cols; ++j)
            std::cout << std::setw(19) << formatNumber(A.at(i, j));
        std::cout << '\n';
    }
}

// Вывод вектора
void printVector(const Vector& x) {
    std::cout << "( ";
    for (double v : x) std::cout << formatNumber(v) << ' ';
    std::cout << ")\n";
}

// Вывод исходной задачи и построенного аналитического решения
void printProblem(const Matrix& A, const Vector& y0, const ExactSolution& exact) {
    std::cout << "Матрица A:\n";
    printMatrix(A);
    for (int i = 0; i < 2; ++i)
        std::cout << "y" << i+1 << "' = " << formatNumber(A.at(i,0)) << "*y1 + ("
                  << formatNumber(A.at(i,1)) << ")*y2\n";
    std::cout << "Y(0) = "; printVector(y0);
    std::cout << "t in [0; 0.5]\n";

    double p = A.at(0,0)+A.at(1,1);
    double q = determinant(A);
    std::cout << "\nТочное решение: аналитически, без Eigen\n";
    std::cout << "lambda^2 - (" << formatNumber(p) << ")*lambda + ("
              << formatNumber(q) << ") = 0\n";
    std::cout << "D = " << formatNumber(p*p-4*q) << '\n';
    std::cout << "lambda = "; printVector(exact.lambda);
    std::cout << "Коэффициент жесткости = "
              << formatNumber(std::abs(exact.lambda[1]/exact.lambda[0])) << '\n';
    std::cout << "G (собственные векторы по столбцам):\n";
    printMatrix(exact.G);
    std::cout << "C = "; printVector(exact.C);
    std::cout << "Аналитическое решение Y*(t):\n";
    for (int i = 0; i < 2; ++i)
        std::cout << "y" << i+1 << "*(t) = " << formatNumber(exact.G.at(i,0)*exact.C[0])
                  << "*exp(" << formatNumber(exact.lambda[0]) << "*t) + ("
                  << formatNumber(exact.G.at(i,1)*exact.C[1]) << ")*exp("
                  << formatNumber(exact.lambda[1]) << "*t)\n";
}

// Таблица приближений и фактических погрешностей на всех основных шагах
void printSteps(double h, const std::vector<Vector>& exact, const MethodResult& method) {
    const int w = 19;
    double rho = maxRoot(method.mu);
    std::cout << '\n' << method.name << ", h = " << h << ", N = " << method.Y.size()-1 << '\n';
    std::cout << "mu = "; printVector(method.mu);
    std::cout << "max |mu| = " << formatNumber(rho) << "; устойчивость = " << (rho < 1 ? "да" : "нет") << '\n';
    std::cout << std::setw(4) << "i" << std::setw(8) << "t"
              << std::setw(w) << "y1" << std::setw(w) << "y2"
              << std::setw(w) << "y1*-y1" << std::setw(w) << "y2*-y2" << '\n';
    for (int i = 0; i < static_cast<int>(method.Y.size()); ++i) {
        Vector e = subtract(exact[i], method.Y[i]);
        std::cout << std::setw(4) << i << std::setw(8) << i*h;
        for (double x : method.Y[i]) std::cout << std::setw(w) << formatNumber(x);
        for (double x : e) std::cout << std::setw(w) << formatNumber(x);
        std::cout << '\n';
    }
}

// Пояснения к итоговой таблице и пример расчета ее столбца t = 0.1
void printDetails(double h, int stride, int startSteps, const std::vector<Vector>& exact,
                  const Vector& lambda, const std::vector<MethodResult>& methods) {
    std::cout << "\nПОДГОТОВКА К ТАБЛИЦЕ: h = " << h
              << ", N = " << methods[0].Y.size()-1 << '\n';
    std::cout << "t_i = i*h. Точке t = 0.1 соответствует i = " << stride << '\n';
    std::cout << "Точное решение: подставляем t = 0.1 в аналитические формулы\n";
    std::cout << "lambda = "; printVector(lambda);
    std::cout << "Система устойчива, поскольку оба lambda отрицательны.\n";
    std::cout << "Y*(0.1) = "; printVector(exact[1]);
    std::cout << "z = h*lambda = "; printVector({h*lambda[0], h*lambda[1]});
    std::cout << "E - единичная матрица, Y[i] - вектор приближений в точке t_i.\n";

    const char* schemes[] = {
        "Y[i+1] = (E + h*A)*Y[i]",
        "Y[i+1] = (E - h*A)^(-1)*Y[i]",
        "Y[i+1] = Y[i-1] + 2*h*A*Y[i]",
        "Y[i+1] = (E - h*A/2)^(-1)*(E + h*A/2)*Y[i]"
    };
    const char* roots[] = {
        "mu = 1 + z",
        "mu = 1/(1 - z)",
        "mu = z +/- sqrt(z*z + 1)",
        "mu = (1 + z/2)/(1 - z/2)"
    };
    const int orders[] = {1, 1, 2, 2};

    // Порядок методов соответствует порядку в solveMethods
    for (int m = 0; m < 4; ++m) {
        const MethodResult& method = methods[m];
        double rho = maxRoot(method.mu);
        std::cout << '\n' << method.name << '\n';
        std::cout << "Формула: " << schemes[m] << '\n';
        std::cout << "Порядок точности: " << orders[m] << '\n';
        std::cout << "Характеристические числа: " << roots[m]
                  << ", z = h*lambda\n";
        std::cout << "Для lambda1: ";
        if (m == 2) {
            printVector({method.mu[0], method.mu[1]});
            std::cout << "Для lambda2: ";
            printVector({method.mu[2], method.mu[3]});
        } else {
            std::cout << formatNumber(method.mu[0]) << '\n';
            std::cout << "Для lambda2: " << formatNumber(method.mu[1]) << '\n';
        }
        std::cout << "max |mu| = " << formatNumber(rho)
                  << (rho < 1 ? " < 1, устойчив\n" : " >= 1, неустойчив\n");

        if (m == 2)
            std::cout << "Разгон: " << startSteps << " шагов Адамса с шагом "
                      << formatNumber(h/startSteps) << " до t = h\n";
        std::cout << "Y[0] = "; printVector(method.Y[0]);
        std::cout << "Y[1] (t = h) = "; printVector(method.Y[1]);
        if (m == 2) {
            std::cout << "Y[2] (первый шаг по формуле средней точки) = ";
            printVector(method.Y[2]);
        }

        std::cout << "В столбце t = 0.1 (i = " << stride << "):\n";
        std::cout << "  Y*(0.1) = "; printVector(exact[1]);
        std::cout << "  Y[" << stride << "]   = "; printVector(method.Y[stride]);
        std::cout << "  Y* - Y  = "; printVector(subtract(exact[1], method.Y[stride]));
    }
    std::cout << "\nВ первых двух строках таблицы записаны точные значения y1*, y2*.\n"
              << "В остальных строках записаны погрешности y1*-y1, y2*-y2.\n"
              << "Характеристические числа относятся ко всему методу, а не к y1 и y2.\n";
}

// Итоговая таблица по образцу последнего слайда
void printTable(double h, int stride, const std::vector<Vector>& exact,
                const Vector& lambda, const std::vector<MethodResult>& methods) {
    const int w = 19;
    std::cout << "\nh = " << h << '\n';
    std::cout << std::left << std::setw(columnWidth("Метод", 18)) << "Метод"
              << std::setw(columnWidth("Величина", 10)) << "Величина" << std::right
              << std::setw(columnWidth("Хар. число 1", w)) << "Хар. число 1"
              << std::setw(columnWidth("Хар. число 2", w)) << "Хар. число 2" << std::setw(w) << "max |mu|" << std::setw(columnWidth("Уст.", 8)) << "Уст.";
    std::cout << std::fixed << std::setprecision(1);
    for (int j = 0; j <= 5; ++j) std::cout << std::setw(w) << j*0.1;
    std::cout << std::defaultfloat;
    std::cout << '\n';

    // Первые две строки содержат точные значения и собственные числа A
    for (int k = 0; k < 2; ++k) {
        std::cout << std::left << std::setw(columnWidth(k == 0 ? "Точное" : "", 18)) << (k == 0 ? "Точное" : "")
                  << std::setw(10) << (k == 0 ? "y1*" : "y2*") << std::right;
        for (double l : lambda) std::cout << std::setw(w) << (k == 0 ? formatNumber(l) : "-");
        std::cout << std::setw(w) << "-" << std::setw(columnWidth(k == 0 ? "да" : "", 8)) << (k == 0 ? "да" : "");
        for (int j = 0; j <= 5; ++j) std::cout << std::setw(w) << formatNumber(exact[j][k]);
        std::cout << '\n';
    }

    // Остальные строки содержат разности точного и приближенного решений
    for (const MethodResult& method : methods) {
        for (int k = 0; k < 2; ++k) {
            std::cout << std::left << std::setw(columnWidth(k == 0 ? method.name : "", 18)) << (k == 0 ? method.name : "")
                      << std::setw(10) << (k == 0 ? "y1*-y1" : "y2*-y2") << std::right;
            if (k == 0 || method.mu.size() == 4) {
                std::cout << std::setw(w) << formatNumber(method.mu[2*k])
                          << std::setw(w) << formatNumber(method.mu[2*k+1]);
            } else {
                std::cout << std::setw(w) << "-" << std::setw(w) << "-";
            }
            std::cout << std::setw(w) << (k == 0 ? formatNumber(maxRoot(method.mu)) : "")
                      << std::setw(columnWidth(k == 0 ? (maxRoot(method.mu) < 1 ? "да" : "нет") : "", 8))
                      << (k == 0 ? (maxRoot(method.mu) < 1 ? "да" : "нет") : "");
            for (int j = 0; j <= 5; ++j) {
                int i = j*stride;
                std::cout << std::setw(w) << formatNumber(exact[j][k]-method.Y[i][k]);
            }
            std::cout << '\n';
        }
    }
}
