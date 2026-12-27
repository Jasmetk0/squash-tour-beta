// Optional accelerator for the explicitly selected numerical contract. No libm transcendentals.
// Same signed Q160 Horner evaluation and Python-generated coefficients as numerics_v3.
// Restrict the fast path to compilers with wide fixed integers and arithmetic shift.
#pragma once
#if defined(__clang__) && defined(__BITINT_MAXWIDTH__) && __BITINT_MAXWIDTH__ >= 384
#include <array>
#include <cmath>
#include <cstdint>

namespace sport_math {
using Fixed = _BitInt(384);
using Chunk = unsigned _BitInt(128);
constexpr int bits = 160;
constexpr Fixed one = Fixed{1} << bits;
static_assert((-one >> bits) == -1);

struct Tables {
    Fixed ln2, pi;
    std::array<Fixed, 32> logs, exps;
    std::array<Fixed, 13> odd;
    std::array<Fixed, 19> taylor;
    std::array<Fixed, 20> sine, cosine;
};
static Tables table;

// The loader binds one immutable table from the same Python module. Decode signed
// coefficients by magnitude and sign, independent of byte order and Python digit size.
static PyObject* magnitude_bytes(PyObject* integer) {
    PyObject* magnitude = PyNumber_Absolute(integer);
    if (!magnitude) return nullptr;
    PyObject* data = PyObject_CallMethod(magnitude, "to_bytes", "is", 24, "big");
    Py_DECREF(magnitude);
    return data;
}

static bool coefficient(PyObject* integer, Fixed& out) {
    if (!PyLong_CheckExact(integer)) return false;
    PyObject* data = magnitude_bytes(integer);
    if (!data) return false;
    const auto* bytes = reinterpret_cast<const unsigned char*>(PyBytes_AS_STRING(data));
    out = 0;
    for (int i = 0; i < 24; ++i) out = (out << 8) + bytes[i];
    Py_DECREF(data);
    PyObject* zero = PyLong_FromLong(0);
    if (!zero) return false;
    int negative = PyObject_RichCompareBool(integer, zero, Py_LT);
    Py_DECREF(zero);
    if (negative) out = -out;
    return negative >= 0;
}

template<size_t N>
static bool array(PyObject* input, std::array<Fixed, N>& values) {
    if (!PyTuple_CheckExact(input) || static_cast<size_t>(PyTuple_GET_SIZE(input)) != N) return false;
    for (size_t i = 0; i < N; ++i)
        if (!coefficient(PyTuple_GET_ITEM(input, i), values[i])) return false;
    return true;
}

template<size_t N>
static bool read_table(PyObject* module, const char* name, std::array<Fixed, N>& values) {
    PyObject* input = PyObject_GetAttrString(module, name);
    if (!input) return false;
    bool ok = array(input, values);
    Py_DECREF(input);
    return ok;
}

static bool scalar(PyObject* module, const char* name, Fixed& value) {
    PyObject* input = PyObject_GetAttrString(module, name);
    if (!input) return false;
    bool ok = coefficient(input, value);
    Py_DECREF(input);
    return ok;
}

static bool load_constants(PyObject* module) {
    return scalar(module, "_LN2", table.ln2) && scalar(module, "_PI", table.pi);
}

static bool load(PyObject* module) {
    if (!load_constants(module)) return false;
    if (!read_table(module, "_LOG", table.logs)) return false;
    if (!read_table(module, "_EXP", table.exps)) return false;
    if (!read_table(module, "_LOG_COEFF", table.odd)) return false;
    if (!read_table(module, "_EXP_COEFF", table.taylor)) return false;
    return read_table(module, "_SIN", table.sine) && read_table(module, "_COS", table.cosine);
}

template<size_t N>
static Fixed poly(Fixed x, const std::array<Fixed, N>& coefficients) {
    Fixed value = 0;
    for (Fixed c : coefficients) value = c + ((value * x) >> bits);
    return value;
}

// Exact for the admitted nonzero magnitudes [2^-100,2^20].
static Fixed fixed(double x) {
    if (x == 0) return 0;
    int exponent;
    auto word = static_cast<uint64_t>(std::ldexp(std::frexp(std::abs(x), &exponent), 53));
    const Fixed value = Fixed{word} << (bits + exponent - 53);
    return x < 0 ? -value : value;
}

// Retain at least 55 significant bits and sticky before conversion. ldexp is
// exact here: all admitted nonzero outputs are normal binary64.
static int discarded_bits(Fixed magnitude) {
    int shift = bits;
    while (shift > 0 && (magnitude >> shift) < (Fixed{1} << 54)) shift -= 8;
    return shift;
}

static double binary64(Fixed value, int exponent = 0) {
    if (!value) return 0.;
    Fixed magnitude = value < 0 ? -value : value;
    const int shift = discarded_bits(magnitude);
    uint64_t word = static_cast<uint64_t>(magnitude >> shift);
    if (magnitude != (Fixed{word} << shift)) word |= 1;
    double result = std::ldexp(static_cast<double>(word), exponent + shift - bits);
    return value < 0 ? -result : result;
}

static Fixed ratio(uint64_t n, uint64_t d) {
    // n < d < 2^60. Five base-2^32 digits of floor(2^160 n/d).
    Fixed t = 0;
    for (int i = 0; i < 5; ++i) {
        const Chunk wide = Chunk{n} << 32;
        t = (t << 32) + static_cast<uint64_t>(wide / d);
        n = static_cast<uint64_t>(wide % d);
    }
    return t;
}

static Fixed logarithm(double x) {
    int exponent;
    const uint64_t n = static_cast<uint64_t>(std::ldexp(std::frexp(x, &exponent), 53));
    const uint64_t cell = n >> 47;
    const uint64_t d = cell << 47;
    const Fixed t = ratio(n - d, n + d);
    const Fixed correction = (2 * t * poly((t * t) >> bits, table.odd)) >> bits;
    return (exponent - 1) * table.ln2 + table.logs[cell - 32] + correction;
}

static PyObject* exponential(Fixed x) {
    // A binary estimate selects the table entry. Check the exact integer
    // inequalities before using it, deferring ambiguous boundaries to Python.
    const int cell = static_cast<int>(std::floor(binary64(x) * 46.16624130844683 + 0.5));
    const Fixed product = cell * table.ln2;
    const Fixed remainder = x * 32 + (table.ln2 >> 1) - product;
    if (remainder < 0 || remainder >= table.ln2) Py_RETURN_NONE;
    const int index = (cell % 32 + 32) % 32;
    const Fixed reduced = x - (product >> 5);
    const Fixed scaled = (table.exps[index] * poly(reduced, table.taylor)) >> bits;
    return PyFloat_FromDouble(binary64(scaled, (cell - index) / 32));
}

static bool supported(double x, double limit = 64.) {
    return x == 0. || (std::abs(x) >= 0x1p-100 && std::abs(x) <= limit);
}

static PyObject* fast_exp(PyObject*, PyObject* arg) {
    if (!PyFloat_CheckExact(arg)) Py_RETURN_NONE;
    const double x = PyFloat_AS_DOUBLE(arg);
    if (!supported(x)) Py_RETURN_NONE;
    return exponential(fixed(x));
}

static PyObject* fast_log(PyObject*, PyObject* arg) {
    if (!PyFloat_CheckExact(arg)) Py_RETURN_NONE;
    const double x = PyFloat_AS_DOUBLE(arg);
    if (!(x >= 0x1p-100 && x <= 0x1p100)) Py_RETURN_NONE;
    return PyFloat_FromDouble(binary64(logarithm(x)));
}

static PyObject* fast_power(PyObject*, PyObject* args) {
    PyObject* base = nullptr;
    PyObject* power = nullptr;
    if (!PyArg_UnpackTuple(args, "fast_power", 2, 2, &base, &power)) return nullptr;
    // Coercion can turn a value outside [0, 1] into a valid endpoint, or
    // an unsupported exponent into a permitted one. Let Python check those inputs.
    if (!PyFloat_CheckExact(base) || !PyFloat_CheckExact(power)) Py_RETURN_NONE;
    const double fill = PyFloat_AS_DOUBLE(base);
    const double e = PyFloat_AS_DOUBLE(power);
    if (e != 0.7 && e != 2.2) Py_RETURN_NONE;
    if (fill == 0.) return PyFloat_FromDouble(0.);
    if (!(fill >= 0x1p-100 && fill <= 1.)) Py_RETURN_NONE;
    return exponential((logarithm(fill) * fixed(e)) >> bits);
}

static Fixed cosine(Fixed angle) {
    int q = 0;
    while (2 * angle + (table.pi >> 1) >= (q + 1) * table.pi) ++q;
    const Fixed r = angle - ((q * table.pi) >> 1);
    const Fixed square = (r * r) >> bits;
    const Fixed y = q % 2 ? (poly(square, table.sine) * r) >> bits : poly(square, table.cosine);
    return q == 1 || q == 2 ? -y : y;
}

static PyObject* fast_cos(PyObject*, PyObject* arg) {
    if (!PyFloat_CheckExact(arg)) Py_RETURN_NONE;
    const double x = PyFloat_AS_DOUBLE(arg);
    if (x < 0 || !supported(x, 0x1.921fb54442d18p+2)) Py_RETURN_NONE;
    return PyFloat_FromDouble(binary64(cosine(fixed(x))));
}

static bool confirmed_root(double x, double y) {
    const Fixed lo = fixed(y) + fixed(std::nextafter(y, 0.));
    const Fixed hi = fixed(y) + fixed(std::nextafter(y, 10.));
    const Fixed radicand = 4 * fixed(x) * one;
    return (lo + 2) * (lo + 2) <= radicand && hi * hi > radicand;
}

static PyObject* fast_sqrt(PyObject*, PyObject* arg) {
    if (!PyFloat_CheckExact(arg)) Py_RETURN_NONE;
    const double x = PyFloat_AS_DOUBLE(arg);
    if (!(x >= 0x1p-53 && x <= 80.)) Py_RETURN_NONE;
    // Treat hardware sqrt only as a proposal. Prove it rounds to the same
    // value as the floored Q160 integer root, or ask Python to evaluate it.
    const double y = std::sqrt(x);
    if (!(y > 0x1p-30 && y < 10.)) Py_RETURN_NONE;
    if (!confirmed_root(x, y)) Py_RETURN_NONE;
    return PyFloat_FromDouble(y);
}

static bool component(PyObject* value, double& x, bool& integers) {
    if (PyFloat_CheckExact(value)) {
        x = PyFloat_AS_DOUBLE(value);
        integers = false;
        return supported(x, 0x1p20);
    }
    if (!PyLong_CheckExact(value)) return false;
    int overflow = 0;
    const long long i = PyLong_AsLongLongAndOverflow(value, &overflow);
    if (overflow) return false;
    x = static_cast<double>(i);
    return std::abs(x) <= 0x1p20;
}

static PyObject* fast_total(PyObject*, PyObject* args) {
    if (!PyTuple_CheckExact(args)) Py_RETURN_NONE;
    const auto count = PyTuple_GET_SIZE(args);
    if (count > 4096) Py_RETURN_NONE;
    Fixed total = 0;
    bool integers = true;
    for (Py_ssize_t i = 0; i < count; ++i) {
        double x;
        if (!component(PyTuple_GET_ITEM(args, i), x, integers)) Py_RETURN_NONE;
        total += fixed(x);
    }
    if (integers) return PyLong_FromLongLong(static_cast<long long>(total >> bits));
    return PyFloat_FromDouble(binary64(total));
}

static bool install(PyObject* module) {
    PyObject* kernel = PyImport_ImportModule("beta_engine.core.numerics_v3");
    if (!kernel) return false;
    bool ok = load(kernel);
    Py_DECREF(kernel);
    if (!ok) {
        PyErr_SetString(PyExc_ImportError, "Unexpected sport math coefficient table");
        return false;
    }
    static PyMethodDef functions[] = {
        {"fast_exp", fast_exp, METH_O, nullptr},
        {"fast_log", fast_log, METH_O, nullptr},
        {"fast_power", fast_power, METH_VARARGS, nullptr},
        {"fast_cos", fast_cos, METH_O, nullptr},
        {"fast_sqrt", fast_sqrt, METH_O, nullptr},
        {"fast_total", fast_total, METH_O, nullptr},
        {nullptr, nullptr, 0, nullptr}};
    return PyModule_AddFunctions(module, functions) == 0;
}
}  // namespace sport_math
#else
namespace sport_math {
static bool install(PyObject*) { return true; }
}
#endif

// Exact shortcut for CPython round(float, places) on match values.
// Independent of the optional wide-integer numerical contract above.
#include <cfenv>
#include <cmath>
#include <cstdint>

namespace sport_math {
// Zero requests the Python reference path, including for integers outside C long.
inline double match_rounding_scale(PyObject* precision) {
    if (!PyLong_CheckExact(precision)) return 0.;
    int overflow = 0;
    const long places = PyLong_AsLongAndOverflow(precision, &overflow);
    if (overflow) return 0.;
    switch (places) {
        case 3: return 1e3;
        case 4: return 1e4;
        case 8: return 1e8;
        default: return 0.;
    }
}

inline PyObject* round_places(PyObject*, PyObject* const* args, Py_ssize_t count) {
    if (count != 2 || !PyFloat_CheckExact(args[0])) Py_RETURN_NONE;
    const double scale = match_rounding_scale(args[1]);
    if (scale == 0.) Py_RETURN_NONE;
    const double value = PyFloat_AS_DOUBLE(args[0]);
    if (!(std::abs(value) < 1e7) || std::fegetround() != FE_TONEAREST) Py_RETURN_NONE;
    const double scaled = std::abs(value) * scale;
    // Every half-integer in range is representable. Rounding the product
    // can land on such a boundary but cannot cross it. In the ambiguous
    // case let CPython decide from the original input, including exact ties.
    const auto whole = static_cast<uint64_t>(scaled);
    const double fraction = scaled - static_cast<double>(whole);
    if (fraction == 0.5) Py_RETURN_NONE;
    // Both integer operands are exact. One binary64 division converts
    // the rounded decimal back to double. Preserve the sign even for zero.
    const double rounded = static_cast<double>(whole + (fraction > 0.5)) / scale;
    return PyFloat_FromDouble(std::copysign(rounded, value));
}
}  // namespace sport_math
