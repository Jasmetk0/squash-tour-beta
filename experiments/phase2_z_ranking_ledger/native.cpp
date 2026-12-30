// I1 ranking candidate input only. CPython 3.11/12, GIL held throughout.
// No digest or sporting arithmetic here. No references survive the call.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <string.h>

namespace {
constexpr Py_ssize_t kChunk = 512;
constexpr size_t kCapacity = 1u << 20;
constexpr int kAbi = 1;

struct Owned {
    PyObject* ptr = nullptr;
    Owned() = default;
    explicit Owned(PyObject* p) : ptr(p) {}
    Owned(const Owned&) = delete;
    Owned& operator=(const Owned&) = delete;
    ~Owned() { Py_XDECREF(ptr); }
};

struct Output {
    char* buf = static_cast<char*>(PyMem_Malloc(kCapacity));
    size_t size = 0;
    Output() = default;
    Output(const Output&) = delete;
    Output& operator=(const Output&) = delete;
    ~Output() { PyMem_Free(buf); }

    bool append(const char* p, size_t n) {
        if (n > kCapacity - size) return false;
        memcpy(buf + size, p, n);
        size += n;
        return true;
    }

    template<size_t N> bool literal(const char (&s)[N]) {
        return append(s, N - 1);
    }

    bool unicode_unit(Py_UCS4 c) {
        constexpr char hex[] = "0123456789abcdef";
        char u[] = {'\\', 'u', hex[c >> 12], hex[(c >> 8) & 15],
                    hex[(c >> 4) & 15], hex[c & 15]};
        return append(u, sizeof u);
    }

    bool escape(Py_UCS4 c) {
        switch (c) {
            case '"': return literal("\\\"");
            case '\\': return literal("\\\\");
            case '\b': return literal("\\b");
            case '\f': return literal("\\f");
            case '\n': return literal("\\n");
            case '\r': return literal("\\r");
            case '\t': return literal("\\t");
        }
        if (c >= 0xd800 && c <= 0xdfff) return false;
        if (c <= 0xffff) return unicode_unit(c);
        c -= 0x10000;
        return unicode_unit(0xd800 + (c >> 10)) && unicode_unit(0xdc00 + (c & 1023));
    }

    bool text(PyObject* v) {
        if (!PyUnicode_CheckExact(v)) return false;
#if PY_VERSION_HEX < 0x030C0000
        if (PyUnicode_READY(v) < 0) return false;
#endif
        const auto n = PyUnicode_GET_LENGTH(v);
        if (!n || !literal("\"") || static_cast<size_t>(n) > kCapacity - size) return false;
        auto kind = PyUnicode_KIND(v);
        auto data = PyUnicode_DATA(v);
        for (Py_ssize_t i = 0; i < n; ++i) {
            auto c = PyUnicode_READ(kind, data, i);
            if (c >= 32 && c <= 126 && c != '"' && c != '\\') {
                if (size == kCapacity) return false;
                buf[size++] = static_cast<char>(c);
            } else if (!escape(c)) {
                return false;
            }
        }
        return literal("\"");
    }

    bool number(PyObject* v, int minimum = 0) {
        if (!PyLong_CheckExact(v)) return false;  // True and False are not numbers
        int overflow = 0;
        auto value = PyLong_AsLongLongAndOverflow(v, &overflow);
        if (overflow || value < minimum || PyErr_Occurred()) return false;
        char digits[32];  // signed 64-bit nonnegative decimal needs <= 19 digits
        char* end = digits + sizeof digits;
        char* p = end;
        do {
            *--p = static_cast<char>('0' + value % 10);
            value /= 10;
        } while (value);
        return append(p, static_cast<size_t>(end - p));
    }

    bool boolean(PyObject* v) {
        return v == Py_True ? literal("true") : v == Py_False && literal("false");
    }
};

enum Index {
    Season, Week, Player, Retired, Token, Entered, Completed, Edition, Published,
    Main, Qualification, Ranked, Source, Status, Validity, Count
};
constexpr const char* names[] = {
    "season_index", "week", "player_id", "retired", "tie_break_token", "tour_entry_week",
    "completed_week", "edition_id", "first_publication_week", "main_points",
    "qualification_points", "ranked", "source_fingerprint", "terminal_status", "validity_weeks"
};
static_assert(sizeof names / sizeof *names == Count);

struct Writer {
    Output out;
    Owned keys[Count];
    PyObject* week_type = nullptr;

    bool init(PyObject* week) {
        week_type = week;
        for (int i = 0; i < Count; ++i) {
            keys[i].ptr = PyUnicode_FromString(names[i]);
            if (!keys[i].ptr) return false;
        }
        return true;
    }

    // Reject non-exact keys before lookup. No arbitrary Python comparison
    // callbacks may run while borrowed children are held.
    template<size_t N>
    bool fields(PyObject* dict, const Index (&plan)[N], PyObject* (&values)[N]) {
        if (!dict || !PyDict_CheckExact(dict) || PyDict_Size(dict) != N) return false;
        Py_ssize_t pos = 0;
        PyObject* key;
        PyObject* value;
        while (PyDict_Next(dict, &pos, &key, &value)) {
            if (!PyUnicode_CheckExact(key)) return false;
        }
        for (size_t i = 0; i < N; ++i) {
            values[i] = PyDict_GetItemWithError(dict, keys[plan[i]].ptr);
            if (!values[i]) return false;
        }
        return true;
    }

    bool week(PyObject* model) {
        if (reinterpret_cast<PyObject*>(Py_TYPE(model)) != week_type) return false;
        Owned dict(PyObject_GenericGetDict(model, nullptr));
        constexpr Index plan[] = {Season, Week};
        PyObject* v[2];
        return fields(dict.ptr, plan, v)
            && out.literal("{\"season_index\":") && out.number(v[0])
            && out.literal(",\"week\":") && out.number(v[1], 1)
            && out.literal("}");
    }

    bool player(PyObject* dict) {
        constexpr Index plan[] = {Player, Retired, Token, Entered};
        PyObject* v[4];
        return fields(dict, plan, v)
            && out.literal("{\"player_id\":") && out.text(v[0])
            && out.literal(",\"retired\":") && out.boolean(v[1])
            && out.literal(",\"tie_break_token\":") && out.text(v[2])
            && out.literal(",\"tour_entry_week\":") && week(v[3])
            && out.literal("}");
    }

    bool result(PyObject* dict) {
        constexpr Index plan[] = {Completed, Edition, Published, Main, Player,
                                  Qualification, Ranked, Source, Status, Validity};
        PyObject* v[10];
        return fields(dict, plan, v)
            && out.literal("{\"completed_week\":") && week(v[0])
            && out.literal(",\"edition_id\":") && out.text(v[1])
            && out.literal(",\"first_publication_week\":") && week(v[2])
            && out.literal(",\"main_points\":") && out.number(v[3])
            && out.literal(",\"player_id\":") && out.text(v[4])
            && out.literal(",\"qualification_points\":") && out.number(v[5])
            && out.literal(",\"ranked\":") && out.boolean(v[6])
            && out.literal(",\"source_fingerprint\":") && out.text(v[7])
            && out.literal(",\"terminal_status\":") && out.text(v[8])
            && (PyUnicode_CompareWithASCIIString(v[8], "completed") == 0
                || PyUnicode_CompareWithASCIIString(v[8], "abandoned") == 0)
            && out.literal(",\"validity_weeks\":")
            && (v[9] == Py_None ? out.literal("null") : out.number(v[9], 1))
            && out.literal("}");
    }
};

PyObject* encode(PyObject*, PyObject* args) {
    PyObject *items, *kind, *record_type, *week_type;
    if (!PyArg_UnpackTuple(args, "encode", 4, 4, &items, &kind, &record_type, &week_type))
        return nullptr;
    if (!PyTuple_CheckExact(items) || PyTuple_GET_SIZE(items) > kChunk
        || !PyBool_Check(kind) || !PyType_Check(record_type) || !PyType_Check(week_type))
        Py_RETURN_NONE;
    if (PyErr_CheckSignals() < 0) return nullptr;
    Writer writer;
    if (!writer.out.buf) return PyErr_NoMemory();
    if (!writer.init(week_type)) return nullptr;
    for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(items); ++i) {
        auto* item = PyTuple_GET_ITEM(items, i);
        if (reinterpret_cast<PyObject*>(Py_TYPE(item)) != record_type) Py_RETURN_NONE;
        Owned dict(PyObject_GenericGetDict(item, nullptr));
        if ((i && !writer.out.literal(","))
            || !(kind == Py_True ? writer.result(dict.ptr) : writer.player(dict.ptr))) {
            if (PyErr_Occurred()) return nullptr;
            Py_RETURN_NONE;
        }
    }
    if (PyErr_CheckSignals() < 0) return nullptr;
    return PyBytes_FromStringAndSize(writer.out.buf, static_cast<Py_ssize_t>(writer.out.size));
}

PyMethodDef methods[] = {
    {"encode", encode, METH_VARARGS, "Encode a bounded ordered tuple of I1 records or decline."},
    {nullptr, nullptr, 0, nullptr}
};
PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_zproof", nullptr, -1, methods, nullptr, nullptr, nullptr, nullptr
};
}  // namespace

PyMODINIT_FUNC PyInit__zproof() {
    PyObject* m = PyModule_Create(&module);
    if (!m) return nullptr;
    if (PyModule_AddIntConstant(m, "ABI", kAbi) < 0
        || PyModule_AddIntConstant(m, "PY_MINOR", PY_MINOR_VERSION) < 0
        || PyModule_AddIntConstant(m, "CHUNK", kChunk) < 0
        || PyModule_AddIntConstant(m, "CAPACITY", kCapacity) < 0) {
        Py_DECREF(m);
        return nullptr;
    }
    return m;
}
