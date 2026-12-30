// Optional accelerator for the explicitly selected numerical contract. No libm transcendentals.
// Same signed Q160 Horner evaluation and Python-generated coefficients as numerics_v3.
// Only 64-bit unsigned words, so every C++17 compiler gives the same integers.
#pragma once
#include <array>
#include <cfenv>
#include <cmath>
#include <cstdint>
#if defined(_MSC_VER) && defined(_M_X64) && !defined(__clang__)
#include <intrin.h>
#endif

namespace sport_math {
constexpr int bits = 160;

// Low word of a * b, the high one in ``high``, from four products of half words.
inline uint64_t multiply_halves(uint64_t a, uint64_t b, uint64_t& high) {
    constexpr uint64_t low = 0xffffffffu;
    const uint64_t p00 = (a & low) * (b & low), p01 = (a & low) * (b >> 32);
    const uint64_t p10 = (a >> 32) * (b & low), p11 = (a >> 32) * (b >> 32);
    const uint64_t middle = (p00 >> 32) + (p01 & low) + (p10 & low);
    high = p11 + (p01 >> 32) + (p10 >> 32) + (middle >> 32);
    return (middle << 32) | (p00 & low);
}

inline uint64_t multiply(uint64_t a, uint64_t b, uint64_t& high) {
#if defined(__SIZEOF_INT128__) && !defined(SPORT_MATH_PORTABLE_WORDS)
    __extension__ typedef unsigned __int128 Pair;
    const Pair product = static_cast<Pair>(a) * b;
    high = static_cast<uint64_t>(product >> 64);
    return static_cast<uint64_t>(product);
#elif defined(_MSC_VER) && defined(_M_X64) && !defined(__clang__) && !defined(SPORT_MATH_PORTABLE_WORDS)
    return _umul128(a, b, &high);
#else
    return multiply_halves(a, b, high);
#endif
}

// The wide product is the only step that depends on the compiler. The last bits of a wrong
// one would not show in a rounded result, so it is compared before the module is used.
inline bool multiplies_exactly() {
    uint64_t a = 0x9e3779b97f4a7c15u, b = 0xffffffffffffffffu;
    for (int i = 0; i < 64; ++i) {
        uint64_t high, expected;
        if (multiply(a, b, high) != multiply_halves(a, b, expected) || high != expected) return false;
        b = a ^ (b >> 1);
        a = a * 0xd1342543de82ef95u + 1;
    }
    return true;
}

// Two's complement of 192 bits, the lowest word first. All admitted inputs keep every
// value of this file within 2^190, only the products need more (``Product``).
struct Fixed {
    std::array<uint64_t, 3> word;

    bool negative() const { return word[2] >> 63; }
    bool zero() const { return !(word[0] | word[1] | word[2]); }
};

inline Fixed wide(int64_t value) {
    const uint64_t sign = value < 0 ? ~uint64_t{0} : 0;
    return {{static_cast<uint64_t>(value), sign, sign}};
}

inline Fixed operator+(const Fixed& a, const Fixed& b) {
    Fixed sum;
    uint64_t carry = 0;
    for (int i = 0; i < 3; ++i) {
        const uint64_t partial = a.word[i] + carry;
        carry = partial < carry;
        sum.word[i] = partial + b.word[i];
        carry += sum.word[i] < partial;
    }
    return sum;
}

inline Fixed operator-(const Fixed& a) {
    return Fixed{{~a.word[0], ~a.word[1], ~a.word[2]}} + wide(1);
}

inline Fixed operator-(const Fixed& a, const Fixed& b) { return a + -b; }

inline bool operator<(const Fixed& a, const Fixed& b) {
    if (a.negative() != b.negative()) return a.negative();
    for (int i = 2; i > 0; --i)
        if (a.word[i] != b.word[i]) return a.word[i] < b.word[i];
    return a.word[0] < b.word[0];
}

// Shifts by 0 to 191 places. The right one keeps the sign and rounds down.
inline Fixed operator<<(const Fixed& a, int places) {
    const int words = places / 64, rest = places % 64;
    Fixed out = wide(0);
    for (int i = 2; i >= words; --i) {
        out.word[i] = a.word[i - words] << rest;
        if (rest && i > words) out.word[i] |= a.word[i - words - 1] >> (64 - rest);
    }
    return out;
}

inline Fixed operator>>(const Fixed& a, int places) {
    const int words = places / 64, rest = places % 64;
    Fixed out = wide(a.negative() ? -1 : 0);
    const uint64_t sign = out.word[0];
    for (int i = 0; i + words < 3; ++i) {
        const uint64_t above = i + words + 1 < 3 ? a.word[i + words + 1] : sign;
        out.word[i] = a.word[i + words] >> rest;
        if (rest) out.word[i] |= above << (64 - rest);
    }
    return out;
}

inline Fixed times(const Fixed& a, int factor) {
    const Fixed magnitude = a.negative() ? -a : a;
    const auto by = static_cast<uint64_t>(factor < 0 ? -static_cast<int64_t>(factor) : factor);
    Fixed out;
    uint64_t carry = 0;
    for (int i = 0; i < 3; ++i) {
        uint64_t high;
        const uint64_t low = multiply(magnitude.word[i], by, high);
        out.word[i] = low + carry;
        carry = high + (out.word[i] < low);
    }
    return a.negative() != (factor < 0) ? -out : out;
}

// The complete product of two magnitudes.
struct Product {
    std::array<uint64_t, 6> word{};

    Product(const Fixed& a, const Fixed& b) {
        for (int i = 0; i < 3; ++i) {
            uint64_t carry = 0;
            for (int j = 0; j < 3; ++j) {
                uint64_t high;
                uint64_t low = multiply(a.word[i], b.word[j], high);
                low += carry;
                high += low < carry;
                word[i + j] += low;
                carry = high + (word[i + j] < low);
            }
            word[i + 3] = carry;
        }
    }

    bool operator<=(const Product& other) const {
        for (int i = 5; i > 0; --i)
            if (word[i] != other.word[i]) return word[i] < other.word[i];
        return word[0] <= other.word[0];
    }
};

// floor(a * b / 2^160), also for a negative product.
inline Fixed scaled_product(const Fixed& a, const Fixed& b) {
    const Product product(a.negative() ? -a : a, b.negative() ? -b : b);
    const auto& word = product.word;
    const Fixed quotient{{(word[2] >> 32) | (word[3] << 32), (word[3] >> 32) | (word[4] << 32),
                          (word[4] >> 32) | (word[5] << 32)}};
    if (a.negative() == b.negative()) return quotient;
    const bool rest = word[0] | word[1] | (word[2] & 0xffffffffu);
    return -(rest ? quotient + wide(1) : quotient);
}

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
    out = wide(0);
    for (int i = 0; i < 24; ++i) out.word[2 - i / 8] = (out.word[2 - i / 8] << 8) | bytes[i];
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
static Fixed poly(const Fixed& x, const std::array<Fixed, N>& coefficients) {
    Fixed value = wide(0);
    for (const Fixed& c : coefficients) value = c + scaled_product(value, x);
    return value;
}

// Exact for the admitted nonzero magnitudes [2^-100,2^20].
static Fixed fixed(double x) {
    if (x == 0) return wide(0);
    int exponent;
    const auto word = static_cast<int64_t>(std::ldexp(std::frexp(std::abs(x), &exponent), 53));
    const Fixed value = wide(word) << (bits + exponent - 53);
    return x < 0 ? -value : value;
}

// Retain at least 55 significant bits and sticky before conversion. ldexp is
// exact here: all admitted nonzero outputs are normal binary64.
static int discarded_bits(const Fixed& magnitude) {
    int shift = bits;
    while (shift > 0 && (magnitude >> shift) < wide(int64_t{1} << 54)) shift -= 8;
    return shift;
}

static double binary64(const Fixed& value, int exponent = 0) {
    if (value.zero()) return 0.;
    const Fixed magnitude = value.negative() ? -value : value;
    const int shift = discarded_bits(magnitude);
    const Fixed kept = magnitude >> shift;
    uint64_t word = kept.word[0];
    if (!(magnitude - (kept << shift)).zero()) word |= 1;
    const double result = std::ldexp(static_cast<double>(word), exponent + shift - bits);
    return value.negative() ? -result : result;
}

static Fixed ratio(uint64_t n, uint64_t d) {
    // n < d < 2^54. Sixteen base-2^10 digits of floor(2^160 n/d).
    Fixed t = wide(0);
    for (int i = 0; i < 16; ++i) {
        n <<= 10;
        t = (t << 10) + wide(static_cast<int64_t>(n / d));
        n %= d;
    }
    return t;
}

static Fixed logarithm(double x) {
    int exponent;
    const uint64_t n = static_cast<uint64_t>(std::ldexp(std::frexp(x, &exponent), 53));
    const uint64_t cell = n >> 47;
    const uint64_t d = cell << 47;
    const Fixed t = ratio(n - d, n + d);
    const Fixed correction = scaled_product(t + t, poly(scaled_product(t, t), table.odd));
    return times(table.ln2, exponent - 1) + table.logs[cell - 32] + correction;
}

static PyObject* exponential(const Fixed& x) {
    // A binary estimate selects the table entry. Check the exact integer
    // inequalities before using it, deferring ambiguous boundaries to Python.
    const int cell = static_cast<int>(std::floor(binary64(x) * 46.16624130844683 + 0.5));
    const Fixed product = times(table.ln2, cell);
    const Fixed remainder = (x << 5) + (table.ln2 >> 1) - product;
    if (remainder.negative() || !(remainder < table.ln2)) Py_RETURN_NONE;
    const int index = (cell % 32 + 32) % 32;
    const Fixed reduced = x - (product >> 5);
    const Fixed scaled = scaled_product(table.exps[index], poly(reduced, table.taylor));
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
    return exponential(scaled_product(logarithm(fill), fixed(e)));
}

static Fixed cosine(const Fixed& angle) {
    int q = 0;
    while (!(angle + angle + (table.pi >> 1) < times(table.pi, q + 1))) ++q;
    const Fixed r = angle - (times(table.pi, q) >> 1);
    const Fixed square = scaled_product(r, r);
    const Fixed y = q % 2 ? scaled_product(poly(square, table.sine), r) : poly(square, table.cosine);
    return q == 1 || q == 2 ? -y : y;
}

static PyObject* fast_cos(PyObject*, PyObject* arg) {
    if (!PyFloat_CheckExact(arg)) Py_RETURN_NONE;
    const double x = PyFloat_AS_DOUBLE(arg);
    if (x < 0 || !supported(x, 0x1.921fb54442d18p+2)) Py_RETURN_NONE;
    return PyFloat_FromDouble(binary64(cosine(fixed(x))));
}

static bool confirmed_root(double x, double y) {
    const Fixed lo = fixed(y) + fixed(std::nextafter(y, 0.)) + wide(2);
    const Fixed hi = fixed(y) + fixed(std::nextafter(y, 10.));
    const Product radicand(fixed(x) << 2, wide(1) << bits);
    return Product(lo, lo) <= radicand && !(Product(hi, hi) <= radicand);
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
    if (count > 1024) Py_RETURN_NONE;  // the sum of 1024 admitted terms stays within 2^190
    Fixed total = wide(0);
    bool integers = true;
    for (Py_ssize_t i = 0; i < count; ++i) {
        double x;
        if (!component(PyTuple_GET_ITEM(args, i), x, integers)) Py_RETURN_NONE;
        total = total + fixed(x);
    }
    if (integers) return PyLong_FromLongLong(static_cast<int64_t>((total >> bits).word[0]));
    return PyFloat_FromDouble(binary64(total));
}

static bool install(PyObject* module) {
    if (!multiplies_exactly()) return true;  // without the functions Python calculates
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

// Exact shortcut for CPython round(float, places) on match values.
// Independent of the optional wide-integer numerical contract above.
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
