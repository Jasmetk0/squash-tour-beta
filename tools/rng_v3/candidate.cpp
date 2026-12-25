// Standalone test extension. Keep the production writer, loader and ABI unchanged.
#include "match_rng.hpp"
#include <cmath>
#include <limits>
#include <stdexcept>
#ifndef V3_WRITER_TEST
#include "math_fast.hpp"
#endif

namespace v3 {
namespace base = gen2_rng;
using base::MatchRng;
using base::Seed128;
using base::method;
static_assert(sizeof(long long) == 8 && std::numeric_limits<double>::is_iec559 &&
              std::numeric_limits<double>::digits == 53);
static PyTypeObject *candidate, *scope_type, *seed_type;
static PyObject* from_bytes;

static MatchRng* create(const Seed128& seed) {
    auto* rng = PyObject_New(MatchRng, candidate);
    if (!rng) return nullptr;
    rng->seed = seed;
    rng->drawn = false;
    rng->generator = nullptr;
    return rng;
}

static PyObject* factory(PyObject*, PyObject* seed) {
    if (Py_TYPE(seed) != seed_type) {
        PyErr_SetString(PyExc_TypeError, "expected Seed(int)");
        return nullptr;
    }
    // Use the existing exact 128-bit decoder and typed Seed result constructor.
    PyObject* original = base::match_rng(nullptr, seed);
    if (!original) return nullptr;
    if (original == Py_None) {
        Py_DECREF(original);
        PyObject* number = PyObject_GetAttrString(seed, "value");
        if (!number) return nullptr;
        PyErr_SetString(PyLong_CheckExact(number) ? PyExc_ValueError : PyExc_TypeError,
                        "expected an unsigned 128-bit seed");
        Py_DECREF(number);
        return nullptr;
    }
    MatchRng* result = v3::create(reinterpret_cast<MatchRng*>(original)->seed);
    Py_DECREF(original);
    return reinterpret_cast<PyObject*>(result);
}

static void big(std::string& out, uint64_t value, int bytes) {
    for (int i = bytes - 1; i >= 0; --i)
        out.push_back(static_cast<char>((value >> (i * 8)) & 255));
}

static bool append_string(std::string& out, PyObject* part) {
    Py_ssize_t size;
    const char* text = PyUnicode_AsUTF8AndSize(part, &size);
    if (!text) return false;
    if (static_cast<uint64_t>(size) > UINT32_MAX) {
        PyErr_SetString(PyExc_OverflowError, "coordinate too long");
        return false;
    }
    out += 's';
    big(out, static_cast<uint64_t>(size), 4);
    out.append(text, static_cast<size_t>(size));
    return true;
}

static bool append_coordinate(std::string& out, PyObject* part) {
    if (PyUnicode_CheckExact(part)) return append_string(out, part);
    if (!PyLong_CheckExact(part)) {
        PyErr_SetString(PyExc_TypeError, "expected an exact str or int coordinate");
        return false;
    }
    const long long value = PyLong_AsLongLong(part);
    if (value == -1 && PyErr_Occurred()) return false;
    out += 'i';
    big(out, static_cast<uint64_t>(value), 8);
    return true;
}

static bool child(std::string& text, PyObject* const* args, Py_ssize_t n, Seed128* seed) {
    for (Py_ssize_t i = 0; i < n; ++i)
        if (!append_coordinate(text, args[i])) return false;
    *seed = base::text_seed(text);
    return true;
}

static bool children(std::string& text, PyObject* const* args, Py_ssize_t n, Seed128* seeds) {
    const size_t prefix = text.size();
    for (Py_ssize_t i = 0; i < n; ++i) {
        PyObject* tuple = args[i];
        if (!PyTuple_CheckExact(tuple)) {
            PyErr_SetString(PyExc_TypeError, "expected a tuple of coordinates");
            return false;
        }
        text.resize(prefix);
        const auto count = PyTuple_GET_SIZE(tuple);
        auto** coords = count ? &PyTuple_GET_ITEM(tuple, 0) : nullptr;
        if (!child(text, coords, count, seeds + i)) return false;
    }
    return true;
}

static bool key_prefix(std::string& text, const Seed128& seed, PyObject* scope) {
    text.reserve(128);
    text += "sport-rng.v3/match";
    text += '\0';
    for (int i = 3; i >= 0; --i) big(text, seed.word[i], 4);
    if (!base::append_utf8(text, scope)) return false;
    text += '\0';
    return true;
}

template<bool batch>
static bool derive_seeds(PyObject* obj, PyObject* const* args, Py_ssize_t n, Seed128* seeds) {
    if (!n || Py_TYPE(args[0]) != scope_type) {
        PyErr_SetString(PyExc_TypeError, "expected SeedScope");
        return false;
    }
    try {
        std::string text;
        if (!key_prefix(text, reinterpret_cast<MatchRng*>(obj)->seed, args[0])) return false;
        if constexpr (batch) return children(text, args + 1, n - 1, seeds);
        return child(text, args + 1, n - 1, seeds);
    } catch (const std::bad_alloc&) {
        PyErr_NoMemory();
    } catch (const std::length_error&) {
        PyErr_SetString(PyExc_OverflowError, "child key too long");
    }
    return false;
}

// Avoid formatting four words as hex and then parsing the number again.
static PyObject* typed_seed(const Seed128& seed) {
    unsigned char bytes[16];
    for (int i = 0; i < 16; ++i)
        bytes[15 - i] = static_cast<unsigned char>(seed.word[i / 4] >> (8 * (i % 4)));
    PyObject* data = PyBytes_FromStringAndSize(reinterpret_cast<const char*>(bytes), 16);
    if (!data) return nullptr;
    // int.from_bytes defaults to big-endian on all supported Python versions (3.11+).
    PyObject* number = PyObject_CallOneArg(from_bytes, data);
    Py_DECREF(data);
    if (!number) return nullptr;
    PyObject* result = PyObject_CallOneArg(reinterpret_cast<PyObject*>(seed_type), number);
    Py_DECREF(number);
    return result;
}

static PyObject* get_seed(PyObject* obj, void*) {
    return typed_seed(reinterpret_cast<MatchRng*>(obj)->seed);
}

static PyObject* branch(PyObject* obj, PyObject* const* args, Py_ssize_t n) {
    Seed128 seed;
    if (!derive_seeds<false>(obj, args, n, &seed)) return nullptr;
    return reinterpret_cast<PyObject*>(v3::create(seed));
}

static PyObject* derive(PyObject* obj, PyObject* const* args, Py_ssize_t n) {
    Seed128 seed;
    return derive_seeds<false>(obj, args, n, &seed) ? typed_seed(seed) : nullptr;
}

static PyObject* first_randoms(PyObject* obj, PyObject* const* args, Py_ssize_t n) {
    if (n > 33) {
        PyErr_SetString(PyExc_ValueError, "at most 32 children");
        return nullptr;
    }
    Seed128 seeds[32];
    double values[32];
    if (!derive_seeds<true>(obj, args, n, seeds)) return nullptr;
    base::draw_first(seeds, static_cast<int>(n - 1), values);
    return base::float_tuple(values, n - 1);
}

static PyObject* word(PyObject* obj, PyObject*) {
    auto* gen = base::generator_of(reinterpret_cast<MatchRng*>(obj));
    return gen ? PyLong_FromUnsignedLong(gen->next()) : nullptr;
}

static uint64_t full_width(base::Generator& gen) {
    uint64_t value;
    do {
        value = gen.next();
        value |= uint64_t{gen.next()} << 32;
    } while (gen.next() >> 31);
    return value;
}

static uint64_t wide(base::Generator& gen, uint64_t limit) {
    unsigned bits = 32;
    for (uint64_t high = limit >> 32; high; high >>= 1) ++bits;
    uint64_t value;
    do {
        value = gen.next();
        if (bits > 32) value |= uint64_t{gen.next() >> (64 - bits)} << 32;
    } while (value >= limit);
    return value;
}

// Here only, limit=0 represents 2^64. Never compute a signed width.
static bool sample(PyObject* obj, uint64_t limit, uint64_t& offset) {
    auto* rng = reinterpret_cast<MatchRng*>(obj);
    if (limit && limit <= (uint64_t{1} << 31)) {
        uint32_t small;
        if (!base::below(rng, static_cast<uint32_t>(limit), &small)) return false;
        offset = small;
        return true;
    }
    auto* gen = base::generator_of(rng);
    if (!gen) return false;
    offset = limit ? wide(*gen, limit) : full_width(*gen);
    return true;
}

static PyObject* randbelow(PyObject* obj, PyObject* arg) {
    if (!PyLong_CheckExact(arg)) {
        PyErr_SetString(PyExc_TypeError, "expected an integer limit");
        return nullptr;
    }
    uint64_t n = PyLong_AsUnsignedLongLong(arg);
    if (PyErr_Occurred()) {
        PyErr_Clear();
        PyObject* full = PyLong_FromString("18446744073709551616", nullptr, 10);
        if (!full) return nullptr;
        const int equal = PyObject_RichCompareBool(arg, full, Py_EQ);
        Py_DECREF(full);
        if (equal < 0) return nullptr;
        if (!equal) {
            PyErr_SetString(PyExc_ValueError, "limit outside [1, 2**64]");
            return nullptr;
        }
        n = 0;
    } else if (!n) {
        PyErr_SetString(PyExc_ValueError, "empty range");
        return nullptr;
    }
    uint64_t offset;
    return sample(obj, n, offset) ? PyLong_FromUnsignedLongLong(offset) : nullptr;
}

static bool bound(PyObject* arg, long long& value) {
    int overflow;
    value = PyLong_AsLongLongAndOverflow(arg, &overflow);
    if (overflow) PyErr_SetString(PyExc_ValueError, "expected signed 64-bit bounds");
    return !PyErr_Occurred();
}

static bool bounds(PyObject* const* args, long long& a, long long& b) {
    if (!PyLong_CheckExact(args[0]) || !PyLong_CheckExact(args[1])) {
        PyErr_SetString(PyExc_TypeError, "expected integer bounds");
        return false;
    }
    return bound(args[0], a) && bound(args[1], b);
}

static PyObject* randint(PyObject* obj, PyObject* const* args, Py_ssize_t n) {
    if (n != 2) {
        PyErr_SetString(PyExc_TypeError, "expected two integer bounds");
        return nullptr;
    }
    long long a, b;
    if (!bounds(args, a, b)) return nullptr;
    if (a > b) {
        PyErr_SetString(PyExc_ValueError, "expected ordered bounds");
        return nullptr;
    }
    uint64_t offset;
    if (!sample(obj, static_cast<uint64_t>(b) - static_cast<uint64_t>(a) + 1, offset)) return nullptr;
    const uint64_t value = static_cast<uint64_t>(a) + offset;
    return PyLong_FromLongLong(value <= INT64_MAX ? static_cast<long long>(value)
                                                 : -1LL - static_cast<long long>(~value));
}

static bool supported_sequence(PyObject* obj) {
    for (auto* type : {&PyList_Type, &PyTuple_Type, &PyUnicode_Type, &PyBytes_Type, &PyRange_Type})
        if (Py_TYPE(obj) == type) return true;
    return false;
}

static PyObject* choice(PyObject* obj, PyObject* sequence) {
    if (!supported_sequence(sequence)) {
        PyErr_SetString(PyExc_TypeError, "expected a built-in sequence");
        return nullptr;
    }
    const auto size = PySequence_Size(sequence);
    if (size < 0) return nullptr;
    if (!size) {
        PyErr_SetString(PyExc_IndexError, "empty choice");
        return nullptr;
    }
    uint64_t i;
    return sample(obj, size, i) ? PySequence_GetItem(sequence, static_cast<Py_ssize_t>(i)) : nullptr;
}

static PyObject* shuffle(PyObject* obj, PyObject* seq) {
    if (!PyList_CheckExact(seq)) {
        PyErr_SetString(PyExc_TypeError, "expected a list");
        return nullptr;
    }
    for (Py_ssize_t i = PyList_GET_SIZE(seq) - 1; i > 0; --i) {
        uint64_t j;
        if (!sample(obj, i + 1, j)) return nullptr;
        // Transfer both existing references without a decrement or Python callback.
        auto* tmp = PyList_GET_ITEM(seq, i);
        PyList_SET_ITEM(seq, i, PyList_GET_ITEM(seq, j));
        PyList_SET_ITEM(seq, j, tmp);
    }
    Py_RETURN_NONE;
}

static PyObject* uniform(PyObject* obj, PyObject* const* args, Py_ssize_t n) {
    if (n != 2) {
        PyErr_SetString(PyExc_TypeError, "expected two bounds");
        return nullptr;
    }
    double a, b;
    if (!base::as_bound(args[0], &a) || !base::as_bound(args[1], &b)) return nullptr;
    if (!std::isfinite(b-a)) {
        PyErr_SetString(PyExc_ValueError, "expected finite span");
        return nullptr;
    }
    return base::uniform(obj, args, n);
}

static PyMethodDef methods[] = {
    {"branch", method(branch), METH_FASTCALL, nullptr},
    {"derive", method(derive), METH_FASTCALL, nullptr},
    {"first_randoms", method(first_randoms), METH_FASTCALL, nullptr},
    {"word", word, METH_NOARGS, nullptr},
    {"random", base::random, METH_NOARGS, nullptr},
    {"uniform", method(uniform), METH_FASTCALL, nullptr},
    {"randbelow", randbelow, METH_O, nullptr},
    {"randint", method(randint), METH_FASTCALL, nullptr},
    {"choice", choice, METH_O, nullptr},
    {"shuffle", shuffle, METH_O, nullptr},
    {nullptr, nullptr, 0, nullptr}};

#ifndef V3_WRITER_TEST
static PyObject* legacy(PyObject*, PyObject* seed) {
    if (Py_TYPE(seed) != seed_type) {
        PyErr_SetString(PyExc_TypeError, "expected Seed");
        return nullptr;
    }
    return base::match_rng(nullptr, seed);
}

static PyMethodDef factories[] = {
    {"make", factory, METH_O, nullptr},
    {"legacy", legacy, METH_O, nullptr},
    {nullptr, nullptr, 0, nullptr}};
static PyModuleDef module = {PyModuleDef_HEAD_INIT, "_rng_v3", nullptr, -1, factories};

#endif

static bool prepare() {
    PyObject* types = PyImport_ImportModule("beta_engine.core.types");
    if (!types) return false;
    seed_type = reinterpret_cast<PyTypeObject*>(PyObject_GetAttrString(types, "Seed"));
    scope_type = reinterpret_cast<PyTypeObject*>(PyObject_GetAttrString(types, "SeedScope"));
    Py_DECREF(types);
    if (!seed_type || !scope_type) return false;
#ifndef V3_WRITER_TEST
    if (!base::prepare_type()) return false;
#endif
    from_bytes = PyObject_GetAttrString(reinterpret_cast<PyObject*>(&PyLong_Type), "from_bytes");
    if (!from_bytes) return false;
    static PyGetSetDef properties[] = {{"seed", get_seed, nullptr, nullptr, nullptr},
                                      {nullptr, nullptr, nullptr, nullptr, nullptr}};
    static PyType_Slot slots[] = {{Py_tp_dealloc, reinterpret_cast<void*>(base::dealloc)},
                                  {Py_tp_methods, methods}, {Py_tp_getset, properties}, {0, nullptr}};
    static PyType_Spec spec = {"_rng_v3.Candidate", sizeof(MatchRng), 0,
                               Py_TPFLAGS_DEFAULT | Py_TPFLAGS_DISALLOW_INSTANTIATION, slots};
    candidate = reinterpret_cast<PyTypeObject*>(PyType_FromSpec(&spec));
    return candidate != nullptr;
}

static bool register_api(PyObject* module) {
    static PyMethodDef api[] = {{"match_rng_v3", factory, METH_O, nullptr}, {nullptr, nullptr, 0, nullptr}};
    if (!prepare()) return false;
#ifndef V3_WRITER_TEST
    if (!sport_math::install(module)) return false;
#endif
    if (PyModule_AddFunctions(module, api) < 0) return false;
    return PyModule_AddIntConstant(module, "MATCH_RNG_V3_API", 1) == 0;
}

static PyObject* install(PyObject* module) {
    if (!module) return nullptr;
    if (!register_api(module)) {
        Py_DECREF(module);
        return nullptr;
    }
    return module;
}
}  // namespace v3

#ifndef V3_WRITER_TEST
PyMODINIT_FUNC PyInit__rng_v3() { return v3::install(PyModule_Create(&v3::module)); }
#endif
