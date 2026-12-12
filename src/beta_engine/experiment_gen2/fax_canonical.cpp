// EXPERIMENT — DO NOT MERGE. CPython 3.11 only. Input is Pydantic's own compact
// serialization of a freshly validated private slot, NEVER the Saved bytes.
// Sort plain object keys and format floating point tokens exactly as CPython
// json.dumps. The second buffer is opaque and must match byte for byte.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <algorithm>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

namespace {
using View = std::string_view;
struct Unsupported {};
struct Field {
    View key;
    size_t begin, end;
};

class Canonical {
    View src;
    size_t pos = 0;
    std::string out, scratch;

    bool take(char c) {
        if (pos == src.size() || src[pos] != c) return false;
        ++pos;
        return true;
    }

    View string_token(bool key) {
        const auto start = pos;
        if (!take('"')) throw Unsupported{};
        while (pos < src.size()) {
            unsigned char c = src[pos++];
            if (c == '"') return src.substr(start, pos - start);
            if (c < 32) throw Unsupported{};
            if (c == '\\') {
                // Plain UTF-8 keys sort by codepoint. Only short JSON escapes
                // have a single canonical spelling in our accepted values.
                if (key || pos == src.size() || View("\"\\bfnrt").find(src[pos++]) == View::npos)
                    throw Unsupported{};
            }
        }
        throw Unsupported{};
    }

    void scalar() {
        auto start = pos;
        while (pos < src.size() && src[pos] != ',' && src[pos] != ']' && src[pos] != '}') ++pos;
        auto token = src.substr(start, pos - start);
        if (token.empty()) throw Unsupported{};
        if (token == "null" || token == "true" || token == "false") {
            out += token;
            return;
        }
        auto digits = token;
        if (digits.front() == '-') digits.remove_prefix(1);
        if (digits.empty() || digits.front() < '0' || digits.front() > '9') throw Unsupported{};
        if (digits.find_first_not_of("0123456789") == View::npos) {
            if ((digits.size() > 1 && digits.front() == '0') || token == "-0") throw Unsupported{};
            out += token;
            return;
        }
        if (token.find_first_not_of("+-.0123456789eE") != View::npos) throw Unsupported{};
        // A Pydantic f64 round-trips but e.g. 0.00001 must become 1e-05.
        // Match the exact CPython encoder, including signed zero and exponents.
        char* end = nullptr;
        double d = PyOS_string_to_double(token.data(), &end, nullptr);
        if (PyErr_ExceptionMatches(PyExc_ValueError)) {
            PyErr_Clear();
            throw Unsupported{};
        }
        if (PyErr_Occurred() || end != token.data() + token.size() || !Py_IS_FINITE(d))
            throw Unsupported{};
        std::unique_ptr<char, decltype(&PyMem_Free)> s(
            PyOS_double_to_string(d, 'r', 0, Py_DTSF_ADD_DOT_0, nullptr), PyMem_Free);
        if (!s) throw Unsupported{};
        out += s.get();
    }

    void object(unsigned depth) {
        out += '{';
        if (!take('}')) {
            std::vector<Field> fields;
            const auto offset = out.size();
            do {
                auto key = string_token(true);
                if (!take(':')) throw Unsupported{};
                const auto begin = out.size();
                value(depth + 1);
                fields.push_back({key.substr(1, key.size() - 2), begin, out.size()});
            } while (take(','));
            if (!take('}')) throw Unsupported{};
            std::sort(fields.begin(), fields.end(), [](const Field& a, const Field& b) {
                return a.key < b.key;
            });
            scratch.clear();
            for (size_t i = 0; i < fields.size(); ++i) {
                const auto& f = fields[i];
                if (i && f.key == fields[i - 1].key) throw Unsupported{};
                if (i) scratch += ',';
                scratch += '"';
                scratch += f.key;
                scratch += "\":";
                scratch.append(out, f.begin, f.end - f.begin);
            }
            out.resize(offset);
            out += scratch;
        }
        out += '}';
    }

    void value(unsigned depth) {
        if (depth > 96 || pos == src.size()) throw Unsupported{};
        if (take('{')) {
            object(depth);
        } else if (take('[')) {
            out += '[';
            if (!take(']')) {
                value(depth + 1);
                while (take(',')) {
                    out += ',';
                    value(depth + 1);
                }
                if (!take(']')) throw Unsupported{};
            }
            out += ']';
        } else if (src[pos] == '"') {
            out += string_token(false);
        } else {
            scalar();
        }
    }

public:
    bool matches(View direct, View reference) {
        src = direct;
        out.reserve(src.size());
        value(0);
        return pos == src.size() && out == reference;
    }
};

PyObject* compare(PyObject*, PyObject* args) {
    PyObject *direct, *reference;
    if (!PyArg_ParseTuple(args, "UU", &direct, &reference)) return nullptr;
    Py_ssize_t n, m;
    const char* a = PyUnicode_AsUTF8AndSize(direct, &n);
    if (!a) return nullptr;
    const char* b = PyUnicode_AsUTF8AndSize(reference, &m);
    if (!b) return nullptr;
    try {
        return PyBool_FromLong(Canonical().matches(View(a, n), View(b, m)));
    } catch (const Unsupported&) {
        if (PyErr_Occurred()) return nullptr;
        Py_RETURN_FALSE;
    } catch (...) {
        return PyErr_NoMemory();
    }
}

PyMethodDef methods[] = {{"compare", compare, METH_VARARGS, nullptr}, {nullptr, nullptr, 0, nullptr}};
PyModuleDef module = {PyModuleDef_HEAD_INIT, "_fax_canonical", nullptr, -1, methods};
}  // namespace

PyMODINIT_FUNC PyInit__fax_canonical() { return PyModule_Create(&module); }
