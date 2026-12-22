// Optional CPython 3.11/3.12 writer. Only exact, private JSON values enter this writer.
// The GIL stays held. Every reference and ordering plan expires on return.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "canonical_fields.hpp"
#include "shared_field_sets.hpp"
#include <charconv>
#include <cmath>
#include <cstring>
#include <memory>
#include <string>
#include <vector>

namespace {
using gen2_json::Layout;
using gen2_json::Unsupported;
using gen2_json::quoted;
using gen2_json::utf8;

constexpr size_t kInitialBufferBytes = 4096;
constexpr size_t kMaxRetainedBufferBytes = 256 * 1024;

inline PyObject* encode_integer_direct(PyObject* object) {
    int overflow = 0;
    long long val = PyLong_AsLongLongAndOverflow(object, &overflow);
    if (overflow || PyErr_Occurred()) throw Unsupported{};
    char buf[32];
    auto res = std::to_chars(buf, buf + sizeof(buf), val);
    if (res.ec != std::errc{}) throw Unsupported{};
    return PyBytes_FromStringAndSize(buf, static_cast<Py_ssize_t>(res.ptr - buf));
}

inline PyObject* encode_float_direct(double val) {
    if (!std::isfinite(val)) throw Unsupported{};
    std::unique_ptr<char, decltype(&PyMem_Free)> s(
        PyOS_double_to_string(val, 'r', 0, Py_DTSF_ADD_DOT_0, nullptr), PyMem_Free);
    if (!s) throw Unsupported{};
    const size_t len = std::strlen(s.get());
    if (len > PY_SSIZE_T_MAX) throw Unsupported{};
    return PyBytes_FromStringAndSize(s.get(), static_cast<Py_ssize_t>(len));
}

inline PyObject* encode_unicode_direct(PyObject* value) {
    const auto text = utf8(value);
    std::string tmp;
    tmp.reserve(text.size() + 2);
    quoted(tmp, text);
    if (tmp.size() > PY_SSIZE_T_MAX) throw Unsupported{};
    return PyBytes_FromStringAndSize(tmp.data(), static_cast<Py_ssize_t>(tmp.size()));
}

inline PyObject* try_encode_scalar(PyObject* value) {
    if (value == Py_None) return PyBytes_FromStringAndSize("null", 4);
    if (value == Py_True) return PyBytes_FromStringAndSize("true", 4);
    if (value == Py_False) return PyBytes_FromStringAndSize("false", 5);
    if (PyUnicode_CheckExact(value)) return encode_unicode_direct(value);
    if (PyLong_CheckExact(value)) return encode_integer_direct(value);
    if (PyFloat_CheckExact(value)) return encode_float_direct(PyFloat_AS_DOUBLE(value));
    return nullptr;
}

class Encoder {
    static constexpr unsigned max_depth = 64;
    std::vector<Layout> levels;
    unsigned max_used_depth = 0;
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

    Layout& layer_at(unsigned depth) {
        if (depth >= levels.size()) levels.resize(depth + 1);
        if (depth + 1 > max_used_depth) max_used_depth = depth + 1;
        return levels[depth];
    }

    void dict(PyObject* object, unsigned depth) {
        layer_at(depth).collect(object);
        out += '{';
        const size_t count = levels[depth].order.size();
        for (size_t k = 0; k < count; ++k) {
            if (k) out += ',';
            const auto& layer = levels[depth];
            const auto& field = layer.fields[layer.order[k]];
            quoted(out, field.key);
            out += ':';
            PyObject* child = field.value;
            write(child, depth + 1);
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
    Encoder() { out.reserve(kInitialBufferBytes); }

    void reset() {
        for (unsigned i = 0; i < max_used_depth; ++i) {
            levels[i].clear();
        }
        max_used_depth = 0;
        if (out.capacity() > kMaxRetainedBufferBytes) {
            std::string fresh;
            fresh.reserve(kInitialBufferBytes);
            out.swap(fresh);
        } else {
            out.clear();
        }
    }

    PyObject* encode(PyObject* value) {
        write(value, 0);
        if (out.size() > PY_SSIZE_T_MAX) throw Unsupported{};
        return PyBytes_FromStringAndSize(out.data(), static_cast<Py_ssize_t>(out.size()));
    }
};

struct ScratchGuard {
    Encoder& encoder;
    bool& in_use;
    bool owns;

    ScratchGuard(Encoder& enc, bool& flag) : encoder(enc), in_use(flag), owns(!flag) {
        if (owns) in_use = true;
    }

    ~ScratchGuard() {
        if (owns) {
            encoder.reset();
            in_use = false;
        }
    }
};

// Protected by CPython's GIL; re-entrant calls fall back to a stack Encoder.
Encoder& scratch_encoder() {
    static Encoder instance;
    return instance;
}

bool& scratch_in_use() {
    static bool flag = false;
    return flag;
}

PyObject* encode_container(PyObject* value) {
    ScratchGuard guard(scratch_encoder(), scratch_in_use());
    if (guard.owns) {
        return guard.encoder.encode(value);
    }
    Encoder fallback;
    return fallback.encode(value);
}

PyObject* encode(PyObject*, PyObject* value) {
    try {
        if (PyObject* scalar_bytes = try_encode_scalar(value)) {
            return scalar_bytes;
        }
        if (PyErr_Occurred()) return nullptr;
        return encode_container(value);
    } catch (const Unsupported&) {
        if (PyErr_Occurred()) return nullptr;
        Py_RETURN_NONE;
    } catch (...) {
        return PyErr_NoMemory();
    }
}

PyMethodDef methods[] = {
    {"encode", encode, METH_O, "Canonical bytes, or None for the ordinary serializer."},
    {"share_field_sets", gen2_fields::share_field_sets, METH_VARARGS, "Share equal field name sets of frozen models."},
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
