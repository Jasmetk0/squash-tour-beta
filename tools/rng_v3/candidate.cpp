// Standalone test extension. Keep the production writer, loader and ABI unchanged.
#include "match_rng.hpp"
#include <cmath>
#include <limits>
#include <stdexcept>

namespace v3 {
namespace base = gen2_rng;
using base::MatchRng;
using base::Seed128;
using base::method;
static_assert(sizeof(long long) == 8 && std::numeric_limits<double>::is_iec559 &&
              std::numeric_limits<double>::digits == 53);
static PyTypeObject *candidate, *scope_type, *seed_type;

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

static bool parts(std::string& out, PyObject* const* args, Py_ssize_t n) {
    for (Py_ssize_t i = 0; i < n; ++i) {
        PyObject* part = args[i];
        if (PyLong_CheckExact(part)) {
            const long long value = PyLong_AsLongLong(part);
            if (value == -1 && PyErr_Occurred()) return false;
            out += 'i';
            big(out, static_cast<uint64_t>(value), 8);
        } else if (PyUnicode_CheckExact(part)) {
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
        } else {
            PyErr_SetString(PyExc_TypeError, "expected an exact str or int coordinate");
            return false;
        }
    }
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
        text.reserve(128);
        text += "sport-rng.v3/match";
        text += '\0';
        const auto& seed = reinterpret_cast<MatchRng*>(obj)->seed;
        for (int i = 3; i >= 0; --i) big(text, seed.word[i], 4);
        if (!base::append_utf8(text, args[0])) return false;
        text += '\0';
        if constexpr (!batch) {
            if (!parts(text, args + 1, n - 1)) return false;
            seeds[0] = base::text_seed(text);
        } else {
            const size_t prefix = text.size();
            for (Py_ssize_t i = 1; i < n; ++i) {
                PyObject* child = args[i];
                if (!PyTuple_CheckExact(child)) {
                    PyErr_SetString(PyExc_TypeError, "expected a tuple of coordinates");
                    return false;
                }
                text.resize(prefix);
                const auto count = PyTuple_GET_SIZE(child);
                if (count && !parts(text, &PyTuple_GET_ITEM(child, 0), count)) return false;
                seeds[i-1] = base::text_seed(text);
            }
        }
        return true;
    } catch (const std::bad_alloc&) {
        PyErr_NoMemory();
    } catch (const std::length_error&) {
        PyErr_SetString(PyExc_OverflowError, "child key too long");
    }
    return false;
}

static PyObject* branch(PyObject* obj, PyObject* const* args, Py_ssize_t n) {
    Seed128 seed;
    if (!derive_seeds<false>(obj, args, n, &seed)) return nullptr;
    return reinterpret_cast<PyObject*>(v3::create(seed));
}

static PyObject* derive(PyObject* obj, PyObject* const* args, Py_ssize_t n) {
    Seed128 seed;
    return derive_seeds<false>(obj, args, n, &seed) ? base::seed_object(seed) : nullptr;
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
    if (!limit) {
        do {
            offset = gen->next();
            offset |= uint64_t{gen->next()} << 32;
        } while (gen->next() >> 31);
    } else {
        unsigned bits = 32;
        for (uint64_t high = limit >> 32; high; high >>= 1) ++bits;
        do {
            offset = gen->next();
            if (bits > 32) offset |= uint64_t{gen->next() >> (64 - bits)} << 32;
        } while (offset >= limit);
    }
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

static PyObject* randint(PyObject* obj, PyObject* const* args, Py_ssize_t n) {
    if (n != 2 || !PyLong_CheckExact(args[0]) || !PyLong_CheckExact(args[1])) {
        PyErr_SetString(PyExc_TypeError, "expected two integer bounds");
        return nullptr;
    }
    int over_a, over_b;
    const auto a = PyLong_AsLongLongAndOverflow(args[0], &over_a);
    const auto b = PyLong_AsLongLongAndOverflow(args[1], &over_b);
    if (PyErr_Occurred()) return nullptr;
    if (over_a || over_b || a > b) {
        PyErr_SetString(PyExc_ValueError, "expected ordered signed 64-bit bounds");
        return nullptr;
    }
    uint64_t offset;
    if (!sample(obj, static_cast<uint64_t>(b) - static_cast<uint64_t>(a) + 1, offset)) return nullptr;
    // Convert back without an out-of-range unsigned-to-signed cast (C++17).
    const uint64_t value = static_cast<uint64_t>(a) + offset;
    return PyLong_FromLongLong(value <= INT64_MAX ? static_cast<long long>(value)
                                                 : -1LL - static_cast<long long>(~value));
}

static PyObject* choice(PyObject* obj, PyObject* sequence) {
    if (!PyList_CheckExact(sequence) && !PyTuple_CheckExact(sequence) && !PyUnicode_CheckExact(sequence)
            && !PyBytes_CheckExact(sequence) && Py_TYPE(sequence) != &PyRange_Type) {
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

static PyObject* init() {
    PyObject* types = PyImport_ImportModule("beta_engine.core.types");
    if (!types) return nullptr;
    seed_type = reinterpret_cast<PyTypeObject*>(PyObject_GetAttrString(types, "Seed"));
    scope_type = reinterpret_cast<PyTypeObject*>(PyObject_GetAttrString(types, "SeedScope"));
    Py_DECREF(types);
    if (!seed_type || !scope_type || !base::prepare_type()) return nullptr;
    static PyGetSetDef properties[] = {{"seed", base::get_seed, nullptr, nullptr, nullptr},
                                      {nullptr, nullptr, nullptr, nullptr, nullptr}};
    static PyType_Slot slots[] = {{Py_tp_dealloc, reinterpret_cast<void*>(base::dealloc)},
                                  {Py_tp_methods, methods}, {Py_tp_getset, properties}, {0, nullptr}};
    static PyType_Spec spec = {"_rng_v3.Candidate", sizeof(MatchRng), 0,
                               Py_TPFLAGS_DEFAULT | Py_TPFLAGS_DISALLOW_INSTANTIATION, slots};
    candidate = reinterpret_cast<PyTypeObject*>(PyType_FromSpec(&spec));
    return candidate ? PyModule_Create(&module) : nullptr;
}
}  // namespace v3

PyMODINIT_FUNC PyInit__rng_v3() { return v3::init(); }
