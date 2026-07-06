#include "eval.h"
#include "tinyexpr.h"
#include <string>
#include <cmath>

double safe_eval(const std::string& expression, double x, double y) {
    std::string expr = expression;

    // Заменяем ** на ^
    size_t pos = 0;
    while ((pos = expr.find("**", pos)) != std::string::npos) {
        expr.replace(pos, 2, "^");
        pos += 1;
    }

    // Регистрируем переменные
    te_variable vars[] = {
        {"x", &x},
        {"y", &y}
    };

    int error;
    te_expr* compiled = te_compile(expr.c_str(), vars, 2, &error);

    double result = compiled ? te_eval(compiled) : 0.0;

    if (compiled) te_free(compiled);

    return result;
}