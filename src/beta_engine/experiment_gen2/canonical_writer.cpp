// Optional CPython 3.11/3.12 writer. Only exact, private JSON values enter this writer.
// The GIL stays held. Every reference and ordering plan expires on return.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <algorithm>
#include <array>
#include <charconv>
#include <cmath>
#include <memory>
#include <numeric>
#include <string>
#include <string_view>
#include <vector>

namespace {
struct Unsupported {};
using View = std::string_view;

View utf8(PyObject* value) {
    if (!PyUnicode_CheckExact(value)) throw Unsupported{};
    Py_ssize_t size;
    const char* data = PyUnicode_AsUTF8AndSize(value, &size);
    if (!data) throw Unsupported{};
    return View(data, static_cast<size_t>(size));
}

struct Field {
    View key;
    PyObject* value;
};

// At a given nesting depth, consecutive records often have identical keys.
// Use a previous permutation only after comparing every key in traversal order.
struct Layout {
    std::vector<Field> fields;
    std::vector<size_t> order;

    void collect(PyObject* object) {
        const size_t count = static_cast<size_t>(PyDict_Size(object));
        bool same = fields.size() == count;
        fields.resize(count);
        Py_ssize_t pos = 0;
        PyObject *key, *item;
        size_t i = 0;
        while (PyDict_Next(object, &pos, &key, &item)) {
            if (i >= count) throw Unsupported{};
            const auto name = utf8(key);
            same = same && fields[i].key == name;
            fields[i++] = {name, item};
        }
        if (i != count) throw Unsupported{};
        if (!same) sort_keys();
    }

    void sort_keys() {
        order.resize(fields.size());
        std::iota(order.begin(), order.end(), size_t{0});
        std::sort(order.begin(), order.end(), [this](size_t a, size_t b) {
            return fields[a].key < fields[b].key;
        });
    }
};

// JSON uses a short escape for seven bytes. All remaining control bytes
// are written as lowercase \u00xx. Valid UTF-8 bytes pass through unchanged.
constexpr auto short_escapes() {
    std::array<char, 256> table{};
    table['"'] = '"';
    table['\\'] = '\\';
    table['\b'] = 'b';
    table['\f'] = 'f';
    table['\n'] = 'n';
    table['\r'] = 'r';
    table['\t'] = 't';
    return table;
}

void append_escape(std::string& out, unsigned char c, char code) {
    constexpr char hex[] = "0123456789abcdef";
    out += '\\';
    if (code) {
        out += code;
        return;
    }
    out += "u00";
    out += hex[c >> 4];
    out += hex[c & 15];
}

void quoted(std::string& out, View text) {
    static constexpr auto escapes = short_escapes();
    out += '"';
    size_t start = 0;
    for (size_t i = 0; i < text.size(); ++i) {
        const unsigned char c = text[i];
        const char code = escapes[c];
        if (c >= 32 && !code) continue;
        out.append(text.data() + start, i - start);
        append_escape(out, c, code);
        start = i + 1;
    }
    out.append(text.data() + start, text.size() - start);
    out += '"';
}

class Encoder {
    static constexpr unsigned max_depth = 64;
    std::vector<Layout> levels;
    std::string out;

    void integer(PyObject* object) {
        int overflow = 0;
        long long val = PyLong_AsLongLongAndOverflow(object, &overflow);
        if (overflow || PyErr_Occurred()) throw Unsupported{};
        char buf[32];
        auto res = std::to_chars(buf, buf + sizeof(buf), val);
        if (res.ec != std::errc{}) throw Unsupported{};
        out.append(buf, res.ptr - buf);
    }

    void floating(double val) {
        if (!std::isfinite(val)) throw Unsupported{};
        // Same CPython representation as json.dumps, including signed zero.
        std::unique_ptr<char, decltype(&PyMem_Free)> s(
            PyOS_double_to_string(val, 'r', 0, Py_DTSF_ADD_DOT_0, nullptr), PyMem_Free);
        if (!s) throw Unsupported{};
        out += s.get();
    }

    void dict(PyObject* object, unsigned depth) {
        Layout& layer = levels[depth];
        layer.collect(object);
        out += '{';
        bool first = true;
        for (size_t i : layer.order) {
            if (!first) out += ',';
            first = false;
            const auto& field = layer.fields[i];
            quoted(out, field.key);
            out += ':';
            write(field.value, depth + 1);
        }
        out += '}';
    }

    void array(PyObject* object, unsigned depth) {
        out += '[';
        for (Py_ssize_t i = 0; i < PySequence_Fast_GET_SIZE(object); ++i) {
            if (i) out += ',';
            write(PySequence_Fast_GET_ITEM(object, i), depth + 1);
        }
        out += ']';
    }

    void scalar(PyObject* value) {
        if (PyUnicode_CheckExact(value)) quoted(out, utf8(value));
        else if (PyLong_CheckExact(value)) integer(value);
        else if (PyFloat_CheckExact(value)) floating(PyFloat_AS_DOUBLE(value));
        else if (value == Py_None) out += "null";
        else if (value == Py_True) out += "true";
        else if (value == Py_False) out += "false";
        else throw Unsupported{};
    }

    void write(PyObject* value, unsigned depth) {
        if (depth >= max_depth) throw Unsupported{};
        if (PyDict_CheckExact(value)) dict(value, depth);
        else if (PyList_CheckExact(value) || PyTuple_CheckExact(value)) array(value, depth);
        else scalar(value);
    }

public:
    Encoder() : levels(max_depth) { out.reserve(4096); }
    PyObject* encode(PyObject* value) {
        write(value, 0);
        if (out.size() > PY_SSIZE_T_MAX) throw Unsupported{};
        return PyBytes_FromStringAndSize(out.data(), static_cast<Py_ssize_t>(out.size()));
    }
};

PyObject* encode(PyObject*, PyObject* value) {
    try {
        return Encoder().encode(value);
    } catch (const Unsupported&) {
        if (PyErr_Occurred()) return nullptr;
        Py_RETURN_NONE;
    } catch (...) {
        return PyErr_NoMemory();
    }
}

PyMethodDef methods[] = {
    {"encode", encode, METH_O, "Canonical bytes, or None for the ordinary serializer."},
    {nullptr, nullptr, 0, nullptr}
};
PyModuleDef module = {PyModuleDef_HEAD_INIT, "_g2_canonical", nullptr, -1, methods};
}  // namespace

PyMODINIT_FUNC PyInit__g2_canonical() {
    PyObject* result = PyModule_Create(&module);
    if (!result) return nullptr;
    if (PyModule_AddIntConstant(result, "WRITER_API", 1) < 0 ||
        PyModule_AddIntConstant(result, "PY_MINOR", PY_MINOR_VERSION) < 0) {
        Py_DECREF(result);
        return nullptr;
    }
    return result;
}
