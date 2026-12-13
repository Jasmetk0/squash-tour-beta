// Optional CPython 3.11/3.12 writer. Only exact, private JSON values enter this writer.
// The GIL stays held. Every reference and ordering plan expires on return.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "canonical_fields.hpp"
#include <charconv>
#include <cmath>
#include <memory>
#include <string>
#include <vector>

namespace {
using gen2_json::Layout;
using gen2_json::Unsupported;
using gen2_json::quoted;
using gen2_json::utf8;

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
        // Recursion holds references into earlier levels. Reserve the full
        // depth bound before the first reference, construct just the used prefix.
        if (depth >= levels.size()) {
            if (levels.empty()) levels.reserve(max_depth);
            levels.resize(depth + 1);
        }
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

    void literal(PyObject* value) {
        if (value == Py_None) out += "null";
        else if (value == Py_True) out += "true";
        else if (value == Py_False) out += "false";
        else throw Unsupported{};
    }

    void scalar(PyObject* value) {
        if (PyUnicode_CheckExact(value)) quoted(out, utf8(value));
        else if (PyLong_CheckExact(value)) integer(value);
        else if (PyFloat_CheckExact(value)) floating(PyFloat_AS_DOUBLE(value));
        else literal(value);
    }

    static bool is_array(PyObject* value) {
        return PyList_CheckExact(value) || PyTuple_CheckExact(value);
    }

    void write(PyObject* value, unsigned depth) {
        if (depth >= max_depth) throw Unsupported{};
        if (PyDict_CheckExact(value)) dict(value, depth);
        else if (is_array(value)) array(value, depth);
        else scalar(value);
    }

public:
    PyObject* encode(PyObject* value) {
        if (PyDict_CheckExact(value) || is_array(value)) out.reserve(4096);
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
