// Experimental CPython batch of exactly seven first draws, derived independently
// from the MT19937 recurrence and tested against random.Random on each target.
// No RNG state, sports logic, seeds or Python references outlive this call.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <array>
#include <cstdint>

namespace {
using Word = std::uint32_t;
constexpr int count = 624;
constexpr int lanes = 7;
constexpr int digest_bytes = 16;
using Row = std::array<Word, 8>;  // A padding lane for a pair of 128-bit vectors.
using State = std::array<Row, count>;
using Keys = std::array<Row, 4>;
constexpr Word mix(Word previous) { return previous ^ (previous >> 30); }

// All integer seeds start with this same expansion before key mixing.
constexpr std::array<Word, count> initial() {
    std::array<Word, count> state{};
    state[0] = 19650218U;
    for (int i = 1; i < count; ++i)
        state[i] = 1812433253U * mix(state[i - 1]) + static_cast<Word>(i);
    return state;
}
constexpr auto prefix = initial();

// The 16-byte digest is big-endian. CPython mixes least significant words first.
// A short integer uses a different key length and goes through Python instead.
bool unpack(const unsigned char* data, Keys& keys) {
    for (int lane = 0; lane < lanes; ++lane) {
        for (int word = 0; word < 4; ++word) {
            const auto* p = data + digest_bytes * lane + 12 - 4 * word;
            keys[word][lane] = (Word{p[0]} << 24) | (Word{p[1]} << 16) | (Word{p[2]} << 8) | Word{p[3]};
        }
        if (keys[3][lane] == 0) return false;
    }
    return true;
}

void seed(State& s, const Keys& keys) {
    // Word 1 is visited twice during key mixing. At each wrap the previous
    // word is the last in the array. Every column is an independent stream.
    s[0].fill(prefix[0]);
    for (int i = 1; i < count; ++i) {
        const int k = (i - 1) & 3;
        for (int j = 0; j < 8; ++j)
            s[i][j] = (prefix[i] ^ (1664525U * mix(s[i - 1][j]))) + keys[k][j] + Word(k);
    }
    for (int j = 0; j < 8; ++j)
        s[1][j] = (s[1][j] ^ (1664525U * mix(s[count - 1][j]))) + keys[3][j] + 3U;
    for (int i = 2; i < count; ++i)
        for (int j = 0; j < 8; ++j)
            s[i][j] = (s[i][j] ^ (1566083941U * mix(s[i - 1][j]))) - Word(i);
    for (int j = 0; j < 8; ++j)
        s[1][j] = (s[1][j] ^ (1566083941U * mix(s[count - 1][j]))) - 1U;
    s[0].fill(0x80000000U);
}

// Only the first two outputs are needed for random(). Their dependencies
// are still in the seeded state, so the remaining 622 twists are unnecessary.
Word output(const State& state, int i, int lane) {
    const Word combined = (state[i][lane] & 0x80000000U) | (state[i + 1][lane] & 0x7fffffffU);
    Word value = state[i + 397][lane] ^ (combined >> 1) ^ ((0U - (combined & 1U)) & 0x9908b0dfU);
    value ^= value >> 11;
    value ^= (value << 7) & 0x9d2c5680U;
    value ^= (value << 15) & 0xefc60000U;
    return value ^ (value >> 18);
}

PyObject* first_draws(PyObject*, PyObject* input) {
    if (!PyBytes_CheckExact(input) || PyBytes_GET_SIZE(input) != lanes * digest_bytes) {
        PyErr_SetString(PyExc_ValueError, "Expected seven 128-bit match seed digests");
        return nullptr;
    }
    Keys keys{};
    const auto* bytes = reinterpret_cast<const unsigned char*>(PyBytes_AS_STRING(input));
    if (!unpack(bytes, keys)) Py_RETURN_NONE;
    State state;
    seed(state, keys);
    PyObject* results = PyTuple_New(lanes);
    if (!results) return nullptr;
    for (int lane = 0; lane < lanes; ++lane) {
        const auto high = static_cast<std::uint64_t>(output(state, 0, lane) >> 5);
        const auto low = output(state, 1, lane) >> 6;
        const double first = static_cast<double>((high << 26) | low) / 9007199254740992.0;
        PyObject* value = PyFloat_FromDouble(first);
        if (!value) {
            Py_DECREF(results);
            return nullptr;
        }
        PyTuple_SET_ITEM(results, lane, value);
    }
    return results;
}

PyMethodDef methods[] = {
    {"first_draws", first_draws, METH_O, "First 53-bit draw for each of seven independent keys."},
    {nullptr, nullptr, 0, nullptr}
};
PyModuleDef module = {PyModuleDef_HEAD_INIT, "_g2_segment", nullptr, -1, methods};
}  // namespace

PyMODINIT_FUNC PyInit__g2_segment() {
    PyObject* result = PyModule_Create(&module);
    if (!result) return nullptr;
    if (PyModule_AddIntConstant(result, "SAMPLER_API", 1) < 0 ||
        PyModule_AddIntConstant(result, "PY_MINOR", PY_MINOR_VERSION) < 0) {
        Py_DECREF(result);
        return nullptr;
    }
    return result;
}
