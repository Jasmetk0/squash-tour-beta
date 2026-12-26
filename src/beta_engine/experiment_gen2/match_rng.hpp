// A compiled equivalent of beta_engine.core.rng.DeterministicRng for one match.
//
// Seeds are derived with BLAKE2b (RFC 7693, 16 byte digest) and every generator
// is CPython's own random.Random(seed): MT19937 seeded by init_by_array. All of
// it is integer arithmetic except the final conversions, which repeat CPython's
// expressions one operation at a time. The Python class stays the reference.
#pragma once

#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <charconv>
#include <cstdint>
#include <cstring>
#include <new>
#include <string>

namespace gen2_rng {

// ---------------------------------------------------------------- BLAKE2b, 16 byte digest
constexpr uint64_t kBlakeIv[8] = {
    0x6a09e667f3bcc908ULL, 0xbb67ae8584caa73bULL, 0x3c6ef372fe94f82bULL, 0xa54ff53a5f1d36f1ULL,
    0x510e527fade682d1ULL, 0x9b05688c2b3e6c1fULL, 0x1f83d9abfb41bd6bULL, 0x5be0cd19137e2179ULL};
constexpr uint8_t kSigma[10][16] = {
    {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15},
    {14, 10, 4, 8, 9, 15, 13, 6, 1, 12, 0, 2, 11, 7, 5, 3},
    {11, 8, 12, 0, 5, 2, 15, 13, 10, 14, 3, 6, 7, 1, 9, 4},
    {7, 9, 3, 1, 13, 12, 11, 14, 2, 6, 5, 10, 4, 0, 15, 8},
    {9, 0, 5, 7, 2, 4, 10, 15, 14, 1, 11, 12, 6, 8, 3, 13},
    {2, 12, 6, 10, 0, 11, 8, 3, 4, 13, 7, 5, 15, 14, 1, 9},
    {12, 5, 1, 15, 14, 13, 4, 10, 0, 7, 6, 3, 9, 2, 8, 11},
    {13, 11, 7, 14, 12, 1, 3, 9, 5, 0, 15, 4, 8, 6, 2, 10},
    {6, 15, 14, 9, 11, 3, 0, 8, 12, 2, 13, 7, 1, 4, 10, 5},
    {10, 2, 8, 4, 7, 6, 1, 5, 15, 11, 9, 14, 3, 12, 13, 0}};

inline uint64_t rotate(uint64_t value, int bits) { return (value >> bits) | (value << (64 - bits)); }

inline void mix(uint64_t* v, int a, int b, int c, int d, uint64_t x, uint64_t y) {
    v[a] += v[b] + x;
    v[d] = rotate(v[d] ^ v[a], 32);
    v[c] += v[d];
    v[b] = rotate(v[b] ^ v[c], 24);
    v[a] += v[b] + y;
    v[d] = rotate(v[d] ^ v[a], 16);
    v[c] += v[d];
    v[b] = rotate(v[b] ^ v[c], 63);
}

inline void compress(uint64_t* h, const uint8_t* block, uint64_t total, bool last) {
    uint64_t m[16], v[16];
    for (int i = 0; i < 16; ++i) {
        m[i] = 0;
        for (int byte = 7; byte >= 0; --byte) m[i] = (m[i] << 8) | block[8 * i + byte];
    }
    for (int i = 0; i < 8; ++i) {
        v[i] = h[i];
        v[i + 8] = kBlakeIv[i];
    }
    v[12] ^= total;  // far below 2**64, so the high counter word stays zero
    if (last) v[14] = ~v[14];
    for (int round = 0; round < 12; ++round) {
        const uint8_t* s = kSigma[round % 10];
        mix(v, 0, 4, 8, 12, m[s[0]], m[s[1]]);
        mix(v, 1, 5, 9, 13, m[s[2]], m[s[3]]);
        mix(v, 2, 6, 10, 14, m[s[4]], m[s[5]]);
        mix(v, 3, 7, 11, 15, m[s[6]], m[s[7]]);
        mix(v, 0, 5, 10, 15, m[s[8]], m[s[9]]);
        mix(v, 1, 6, 11, 12, m[s[10]], m[s[11]]);
        mix(v, 2, 7, 8, 13, m[s[12]], m[s[13]]);
        mix(v, 3, 4, 9, 14, m[s[14]], m[s[15]]);
    }
    for (int i = 0; i < 8; ++i) h[i] ^= v[i] ^ v[i + 8];
}

inline void blake2b_16(const std::string& text, uint8_t* digest) {
    uint64_t h[8];
    std::memcpy(h, kBlakeIv, sizeof h);
    h[0] ^= 0x01010000ULL ^ 16ULL;
    const auto* data = reinterpret_cast<const uint8_t*>(text.data());
    size_t left = text.size();
    uint64_t total = 0;
    while (left > 128) {
        total += 128;
        compress(h, data, total, false);
        data += 128;
        left -= 128;
    }
    uint8_t block[128] = {};
    std::memcpy(block, data, left);
    compress(h, block, total + left, true);
    for (int i = 0; i < 16; ++i) digest[i] = static_cast<uint8_t>(h[i / 8] >> (8 * (i % 8)));
}

// ---------------------------------------------------------------- MT19937 as random.Random(int)
constexpr int kWords = 624;

struct BaseState {
    uint32_t word[kWords];
    BaseState() {  // init_genrand(19650218), the constant start of init_by_array
        word[0] = 19650218U;
        for (uint32_t i = 1; i < kWords; ++i)
            word[i] = 1812433253U * (word[i - 1] ^ (word[i - 1] >> 30)) + i;
    }
};

struct Seed128 {
    uint32_t word[4];  // least significant first, the key order of random.Random(int)
};

inline void seed_state(uint32_t* mt, const Seed128& seed) {
    static const BaseState base;
    std::memcpy(mt, base.word, sizeof base.word);
    uint32_t length = 4;
    while (length > 1 && seed.word[length - 1] == 0) --length;
    uint32_t previous = mt[0], i = 1, j = 0;
    for (int k = 0; k < kWords; ++k) {
        previous = mt[i] = (mt[i] ^ ((previous ^ (previous >> 30)) * 1664525U)) + seed.word[j] + j;
        if (++i >= kWords) {
            mt[0] = previous;
            i = 1;
        }
        if (++j >= length) j = 0;
    }
    for (int k = 0; k < kWords - 1; ++k) {
        previous = mt[i] = (mt[i] ^ ((previous ^ (previous >> 30)) * 1566083941U)) - i;
        if (++i >= kWords) {
            mt[0] = previous;
            i = 1;
        }
    }
    mt[0] = 0x80000000U;
}

inline uint32_t twist(uint32_t upper, uint32_t lower, uint32_t distant) {
    const uint32_t y = (upper & 0x80000000U) | (lower & 0x7fffffffU);
    return distant ^ (y >> 1) ^ ((y & 1U) ? 0x9908b0dfU : 0U);
}

inline uint32_t temper(uint32_t y) {
    y ^= y >> 11;
    y ^= (y << 7) & 0x9d2c5680U;
    y ^= (y << 15) & 0xefc60000U;
    return y ^ (y >> 18);
}

inline double as_double(uint32_t first, uint32_t second) {
    const uint32_t a = first >> 5, b = second >> 6;
    return (a * 67108864.0 + b) * (1.0 / 9007199254740992.0);  // exact: fewer than 53 bits
}

// The reference twists all words before it gives the first of them. Each word
// depends only on itself, the next one and one that lies ahead or, further on,
// was twisted before. Twisting a word when it is drawn gives the same sequence.
struct Generator {
    uint32_t mt[kWords];
    int index;

    explicit Generator(const Seed128& seed) : index(0) { seed_state(mt, seed); }

    uint32_t next() {
        const int k = index;
        index = k + 1 < kWords ? k + 1 : 0;
        return temper(mt[k] = twist(mt[k], mt[index], mt[k < kWords - 397 ? k + 397 : k + 397 - kWords]));
    }
    double random() {
        const uint32_t first = next();
        return as_double(first, next());
    }
};

// The first random() of a generator without producing its other 622 words.
inline double first_random(const Seed128& seed) {
    uint32_t mt[kWords];
    seed_state(mt, seed);
    return as_double(temper(twist(mt[0], mt[1], mt[397])), temper(twist(mt[1], mt[2], mt[398])));
}

// The same for several generators. Every step of a seeding waits for the one
// before, so one seeding leaves most of the processor idle and up to eight side
// by side take little more time than one. They are kept as ordinary integers:
// without a cheap vector multiplication SIMD code is slower here.
constexpr int kLanes = 8;

#if defined(__GNUC__) && !defined(__clang__)
#pragma GCC push_options
#pragma GCC optimize("no-tree-vectorize", "no-tree-slp-vectorize")
#endif
template <int Lanes>
using Row = uint32_t[Lanes];

// One step of every seeding: ``old`` and ``added`` give the two other terms of a lane.
template <int Lanes, class Old, class Added>
inline void mix_row(Row<Lanes>& row, Row<Lanes>& previous, uint32_t factor, Old old, Added added) {
    for (int lane = 0; lane < Lanes; ++lane)
        row[lane] = previous[lane] =
            (old(lane) ^ ((previous[lane] ^ (previous[lane] >> 30)) * factor)) + added(lane);
}

template <int Lanes>
inline void seed_rows(const Seed128* seeds, Row<Lanes>* mt, Row<Lanes>& previous) {
    static const BaseState base;
    for (int lane = 0; lane < Lanes; ++lane) previous[lane] = base.word[0];
    const auto key = [seeds](int lane, uint32_t j) { return seeds[lane].word[j] + j; };
    for (int i = 1; i < kWords; ++i) {
        const uint32_t word = base.word[i], j = static_cast<uint32_t>(i - 1) % 4;
        mix_row<Lanes>(mt[i], previous, 1664525U, [word](int) { return word; },
                       [&key, j](int lane) { return key(lane, j); });
    }
    // The last of 624 steps comes back to the second word.
    mix_row<Lanes>(mt[1], previous, 1664525U, [mt](int lane) { return mt[1][lane]; },
                   [&key](int lane) { return key(lane, 3); });
    for (uint32_t i = 2; i < kWords; ++i)
        mix_row<Lanes>(mt[i], previous, 1566083941U, [mt, i](int lane) { return mt[i][lane]; },
                       [i](int) { return 0U - i; });
}

template <int Lanes>
inline void first_randoms_of(const Seed128* seeds, double* values) {
    Row<Lanes> mt[kWords], previous, second;
    seed_rows<Lanes>(seeds, mt, previous);
    mix_row<Lanes>(second, previous, 1566083941U, [&mt](int lane) { return mt[1][lane]; },
                   [](int) { return 0U - 1U; });
    for (int lane = 0; lane < Lanes; ++lane)
        values[lane] = as_double(temper(twist(0x80000000U, second[lane], mt[397][lane])),
                                 temper(twist(second[lane], mt[2][lane], mt[398][lane])));
}
#if defined(__GNUC__) && !defined(__clang__)
#pragma GCC pop_options
#endif

inline void draw_first(const Seed128* seeds, int count, double* values) {
    bool full = true;  // a key of four words, as nearly every seed has
    for (int i = 0; i < count; ++i) full = full && seeds[i].word[3] != 0;
    if (!full) {
        for (int i = 0; i < count; ++i) values[i] = first_random(seeds[i]);
        return;
    }
    switch (count) {
        case 0: return;
        case 1: values[0] = first_random(seeds[0]); return;
        case 2: first_randoms_of<2>(seeds, values); return;
        case 3: first_randoms_of<3>(seeds, values); return;
        case 4: first_randoms_of<4>(seeds, values); return;
        case 5: first_randoms_of<5>(seeds, values); return;
        case 6: first_randoms_of<6>(seeds, values); return;
        case 7: first_randoms_of<7>(seeds, values); return;
        default:
            first_randoms_of<kLanes>(seeds, values);
            draw_first(seeds + kLanes, count - kLanes, values + kLanes);
    }
}

// ---------------------------------------------------------------- Python type
struct MatchRng {
    PyObject_HEAD
    Seed128 seed;
    bool drawn;            // the first random() was produced without a Generator
    Generator* generator;  // created by any other or later draw
};

inline PyTypeObject* rng_type = nullptr;
inline PyObject* seed_class = nullptr;

inline MatchRng* create(const Seed128& seed) {
    auto* self = PyObject_New(MatchRng, rng_type);
    if (!self) return nullptr;
    self->seed = seed;
    self->drawn = false;
    self->generator = nullptr;
    return self;
}

inline void dealloc(PyObject* object) {
    PyTypeObject* type = Py_TYPE(object);
    delete reinterpret_cast<MatchRng*>(object)->generator;
    PyObject_Free(object);
    Py_DECREF(type);
}

inline Generator* generator_of(MatchRng* self) {
    if (!self->generator) {
        self->generator = new (std::nothrow) Generator(self->seed);
        if (!self->generator) {
            PyErr_NoMemory();
            return nullptr;
        }
        if (self->drawn) self->generator->random();
    }
    return self->generator;
}

inline bool draw(MatchRng* self, double* value) {
    if (!self->drawn && !self->generator) {
        self->drawn = true;
        *value = first_random(self->seed);
        return true;
    }
    Generator* generator = generator_of(self);
    if (!generator) return false;
    *value = generator->random();
    return true;
}

inline void append_decimal(std::string& out, const Seed128& seed) {
    uint32_t left[4] = {seed.word[0], seed.word[1], seed.word[2], seed.word[3]};
    char digits[45];
    int at = 45;
    do {  // nine decimal digits per round, least significant first
        uint64_t rest = 0;
        for (int i = 3; i >= 0; --i) {
            rest = (rest << 32) | left[i];
            left[i] = static_cast<uint32_t>(rest / 1000000000U);
            rest %= 1000000000U;
        }
        for (int i = 0; i < 9; ++i) {
            digits[--at] = static_cast<char>('0' + rest % 10);
            rest /= 10;
        }
    } while (left[0] | left[1] | left[2] | left[3]);
    while (at < 44 && digits[at] == '0') ++at;
    out.append(digits + at, static_cast<size_t>(45 - at));
}

inline bool append_utf8(std::string& out, PyObject* text) {
    Py_ssize_t size = 0;
    const char* data = PyUnicode_AsUTF8AndSize(text, &size);
    if (!data) return false;
    out.append(data, static_cast<size_t>(size));
    return true;
}

inline bool append_part(std::string& out, PyObject* part) {
    if (PyUnicode_CheckExact(part)) return append_utf8(out, part);
    if (PyLong_CheckExact(part)) {
        int overflow = 0;
        const long long value = PyLong_AsLongLongAndOverflow(part, &overflow);
        if (value == -1 && PyErr_Occurred()) return false;
        if (!overflow) {
            char buffer[24];
            const auto end = std::to_chars(buffer, buffer + sizeof buffer, value).ptr;
            out.append(buffer, static_cast<size_t>(end - buffer));
            return true;
        }
    }
    PyObject* text = PyObject_Str(part);
    if (!text) return false;
    const bool done = append_utf8(out, text);
    Py_DECREF(text);
    return done;
}

// The text before the parts of DeterministicRng.derive(scope, *parts). SeedScope
// is a str whose own text is its value.
inline bool append_prefix(std::string& text, MatchRng* self, PyObject* const* args, Py_ssize_t count) {
    if (count < 1 || !PyUnicode_Check(args[0])) {
        PyErr_SetString(PyExc_TypeError, "a seed scope is required");
        return false;
    }
    text = "v1|";
    text.reserve(160);
    if (!append_utf8(text, args[0])) return false;
    text += '|';
    append_decimal(text, self->seed);
    return true;
}

inline Seed128 text_seed(const std::string& text) {
    uint8_t digest[16];
    blake2b_16(text, digest);
    Seed128 seed;
    for (int word = 0; word < 4; ++word) {  // the digest is a big-endian integer
        const uint8_t* bytes = digest + 12 - 4 * word;
        seed.word[word] = (uint32_t{bytes[0]} << 24) | (uint32_t{bytes[1]} << 16) |
                          (uint32_t{bytes[2]} << 8) | bytes[3];
    }
    return seed;
}

inline bool append_parts(std::string& text, PyObject* const* parts, Py_ssize_t count) {
    for (Py_ssize_t i = 0; i < count; ++i) {
        text += '|';
        if (!append_part(text, parts[i])) return false;
    }
    return true;
}

inline bool derive_seed(MatchRng* self, PyObject* const* args, Py_ssize_t count, Seed128* seed) {
    try {
        std::string text;
        if (!append_prefix(text, self, args, count) || !append_parts(text, args + 1, count - 1)) return false;
        *seed = text_seed(text);
        return true;
    } catch (const std::bad_alloc&) {
        PyErr_NoMemory();
        return false;
    }
}

inline PyObject* seed_object(const Seed128& seed) {
    char hex[33];
    PyOS_snprintf(hex, sizeof hex, "%08lx%08lx%08lx%08lx", static_cast<unsigned long>(seed.word[3]),
                  static_cast<unsigned long>(seed.word[2]), static_cast<unsigned long>(seed.word[1]),
                  static_cast<unsigned long>(seed.word[0]));
    PyObject* value = PyLong_FromString(hex, nullptr, 16);
    if (!value) return nullptr;
    PyObject* result = PyObject_CallOneArg(seed_class, value);
    Py_DECREF(value);
    return result;
}

inline PyObject* branch(PyObject* object, PyObject* const* args, Py_ssize_t count) {
    Seed128 seed;
    if (!derive_seed(reinterpret_cast<MatchRng*>(object), args, count, &seed)) return nullptr;
    return reinterpret_cast<PyObject*>(create(seed));
}

inline PyObject* derive(PyObject* object, PyObject* const* args, Py_ssize_t count) {
    Seed128 seed;
    if (!derive_seed(reinterpret_cast<MatchRng*>(object), args, count, &seed)) return nullptr;
    return seed_object(seed);
}

inline PyObject* random(PyObject* object, PyObject*) {
    double value;
    return draw(reinterpret_cast<MatchRng*>(object), &value) ? PyFloat_FromDouble(value) : nullptr;
}

// The seed of one child, given as the tuple of its parts, behind ``prefix`` bytes of ``text``.
inline bool child_seed(std::string& text, size_t prefix, PyObject* child, Seed128* seed) {
    if (!PyTuple_CheckExact(child)) {
        PyErr_SetString(PyExc_TypeError, "a child is the tuple of its parts");
        return false;
    }
    text.resize(prefix);
    // A part may run Python code, but nothing can change this tuple.
    if (!append_parts(text, &PyTuple_GET_ITEM(child, 0), PyTuple_GET_SIZE(child))) return false;
    *seed = text_seed(text);
    return true;
}

inline bool child_seeds(MatchRng* self, PyObject* const* args, Py_ssize_t count, Seed128* seeds) {
    try {
        std::string text;
        if (!append_prefix(text, self, args, count)) return false;
        const size_t prefix = text.size();
        for (Py_ssize_t i = 1; i < count; ++i)
            if (!child_seed(text, prefix, args[i], &seeds[i - 1])) return false;
        return true;
    } catch (const std::bad_alloc&) {
        PyErr_NoMemory();
        return false;
    }
}

inline PyObject* float_tuple(const double* values, Py_ssize_t count) {
    PyObject* result = PyTuple_New(count);
    for (Py_ssize_t i = 0; result && i < count; ++i) {
        PyObject* value = PyFloat_FromDouble(values[i]);
        if (value) PyTuple_SET_ITEM(result, i, value);
        else Py_CLEAR(result);
    }
    return result;
}

// first_randoms(scope, *children): branch(scope, *child).random() for every child.
inline PyObject* first_randoms(PyObject* object, PyObject* const* args, Py_ssize_t count) {
    constexpr Py_ssize_t kMost = 32;
    if (count > kMost + 1) {
        PyErr_SetString(PyExc_ValueError, "too many children for first_randoms()");
        return nullptr;
    }
    Seed128 seeds[kMost]{};
    double values[kMost];
    if (!child_seeds(reinterpret_cast<MatchRng*>(object), args, count, seeds)) return nullptr;
    draw_first(seeds, static_cast<int>(count - 1), values);
    return float_tuple(values, count - 1);
}

// A float or an integer that a double holds exactly together with its differences.
inline bool as_bound(PyObject* object, double* value) {
    if (PyFloat_CheckExact(object)) {
        *value = PyFloat_AS_DOUBLE(object);
        return true;
    }
    if (PyLong_CheckExact(object)) {
        int overflow = 0;
        const long long number = PyLong_AsLongLongAndOverflow(object, &overflow);
        if (number == -1 && PyErr_Occurred()) return false;
        constexpr long long kExact = 1LL << 51;
        if (!overflow && number >= -kExact && number <= kExact) {
            *value = static_cast<double>(number);
            return true;
        }
    }
    PyErr_SetString(PyExc_TypeError, "uniform() takes floats or small integers");
    return false;
}

inline PyObject* uniform(PyObject* object, PyObject* const* args, Py_ssize_t count) {
    double low, high, value;
    if (count != 2) {
        PyErr_SetString(PyExc_TypeError, "uniform() takes two bounds");
        return nullptr;
    }
    if (!as_bound(args[0], &low) || !as_bound(args[1], &high)) return nullptr;
    if (!draw(reinterpret_cast<MatchRng*>(object), &value)) return nullptr;
    // Python rounds the product before the sum. The volatile keeps compilers
    // that contract expressions (ARM64) from fusing both into one rounding.
    volatile double product = (high - low) * value;
    return PyFloat_FromDouble(low + product);
}

// random.Random._randbelow(limit) for 1 <= limit <= 2**31
inline bool below(MatchRng* self, uint32_t limit, uint32_t* value) {
    Generator* generator = generator_of(self);
    if (!generator) return false;
    int bits = 0;
    while (bits < 32 && (uint64_t{1} << bits) <= limit) ++bits;
    do *value = generator->next() >> (32 - bits);
    while (*value >= limit);
    return true;
}

inline PyObject* choice(PyObject* object, PyObject* sequence) {
    const Py_ssize_t size = PySequence_Size(sequence);
    if (size < 0) return nullptr;
    if (size == 0) {
        PyErr_SetString(PyExc_IndexError, "Cannot choose from an empty sequence");
        return nullptr;
    }
    if (size > (Py_ssize_t{1} << 31)) {
        PyErr_SetString(PyExc_OverflowError, "sequence is too long");
        return nullptr;
    }
    uint32_t index;
    if (!below(reinterpret_cast<MatchRng*>(object), static_cast<uint32_t>(size), &index)) return nullptr;
    return PySequence_GetItem(sequence, static_cast<Py_ssize_t>(index));
}

inline PyObject* randint(PyObject* object, PyObject* const* args, Py_ssize_t count) {
    if (count != 2 || !PyLong_CheckExact(args[0]) || !PyLong_CheckExact(args[1])) {
        PyErr_SetString(PyExc_TypeError, "randint() takes two integers");
        return nullptr;
    }
    int low_overflow = 0, high_overflow = 0;
    const long long low = PyLong_AsLongLongAndOverflow(args[0], &low_overflow);
    const long long high = PyLong_AsLongLongAndOverflow(args[1], &high_overflow);
    if (PyErr_Occurred()) return nullptr;
    constexpr long long kBound = 1LL << 30;
    if (low_overflow || high_overflow || low < -kBound || high >= kBound || low > high) {
        PyErr_SetString(PyExc_ValueError, "empty or too wide range for randint()");
        return nullptr;
    }
    uint32_t offset;
    if (!below(reinterpret_cast<MatchRng*>(object), static_cast<uint32_t>(high - low + 1), &offset)) return nullptr;
    return PyLong_FromLongLong(low + offset);
}

inline PyObject* get_seed(PyObject* object, void*) {
    return seed_object(reinterpret_cast<MatchRng*>(object)->seed);
}

template <typename Function>
inline PyCFunction method(Function function) {
    return reinterpret_cast<PyCFunction>(reinterpret_cast<void (*)()>(function));
}

// match_rng(seed) -> generator, or None for a seed outside 0 .. 2**128 - 1
inline PyObject* match_rng(PyObject*, PyObject* seed) {
    PyObject* number = PyObject_GetAttrString(seed, "value");
    if (!number) return nullptr;
    if (!PyLong_CheckExact(number)) {
        Py_DECREF(number);
        Py_RETURN_NONE;
    }
    PyObject* raw = PyObject_CallMethod(number, "to_bytes", "is", 16, "little");
    Py_DECREF(number);
    if (!raw) {
        if (!PyErr_ExceptionMatches(PyExc_OverflowError)) return nullptr;
        PyErr_Clear();
        Py_RETURN_NONE;
    }
    const auto* bytes = reinterpret_cast<const uint8_t*>(PyBytes_AS_STRING(raw));
    Seed128 value;
    for (int word = 0; word < 4; ++word) {
        value.word[word] = 0;
        for (int byte = 3; byte >= 0; --byte) value.word[word] = (value.word[word] << 8) | bytes[4 * word + byte];
    }
    Py_DECREF(raw);
    Py_INCREF(Py_TYPE(seed));
    Py_XSETREF(seed_class, reinterpret_cast<PyObject*>(Py_TYPE(seed)));
    return reinterpret_cast<PyObject*>(create(value));
}

// Creates the type once per process. Returns false with an exception set.
inline bool prepare_type() {
    if (rng_type) return true;
    static PyMethodDef methods[] = {
        {"branch", method(branch), METH_FASTCALL, "branch(scope, *parts) -> child generator"},
        {"derive", method(derive), METH_FASTCALL, "derive(scope, *parts) -> child seed"},
        {"first_randoms", method(first_randoms), METH_FASTCALL, "first_randoms(scope, *children) -> first random() of each"},
        {"random", random, METH_NOARGS, "random() -> float in [0.0, 1.0)"},
        {"uniform", method(uniform), METH_FASTCALL, "uniform(a, b) -> float"},
        {"choice", choice, METH_O, "choice(sequence) -> element"},
        {"randint", method(randint), METH_FASTCALL, "randint(a, b) -> int"},
        {nullptr, nullptr, 0, nullptr}};
    static PyGetSetDef properties[] = {{"seed", get_seed, nullptr, "typed seed", nullptr},
                                       {nullptr, nullptr, nullptr, nullptr, nullptr}};
    static PyType_Slot slots[] = {{Py_tp_dealloc, reinterpret_cast<void*>(dealloc)},
                                  {Py_tp_methods, methods},
                                  {Py_tp_getset, properties},
                                  {0, nullptr}};
    static PyType_Spec spec = {"beta_engine.experiment_gen2._g2_canonical.MatchRng", sizeof(MatchRng), 0,
                               Py_TPFLAGS_DEFAULT | Py_TPFLAGS_DISALLOW_INSTANTIATION, slots};
    rng_type = reinterpret_cast<PyTypeObject*>(PyType_FromSpec(&spec));
    return rng_type != nullptr;
}

}  // namespace gen2_rng
