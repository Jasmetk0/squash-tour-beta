// Optional CPython 3.11/3.12 writer. Only exact, private JSON values enter this writer.
// The GIL stays held. Every reference and ordering plan expires on return.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "canonical_fields.hpp"
#include "canonical_models.hpp"
#include "canonical_text.hpp"
#include "encoded_objects.hpp"
#include "match_rng.hpp"
#include "match_rng_v3.hpp"
#include "math_fast.hpp"
#include <charconv>
#include <cmath>
#include <cstring>
#include <memory>
#include <string>
#include <vector>
#include "compact_values.hpp"
#include "content_guard.hpp"
#include "graph_codec.hpp"
#include "shared_field_sets.hpp"

namespace {
using gen2_json::EncodedObjects;
using gen2_json::Layout;
using gen2_json::ModelPlan;
using gen2_json::ModelPlans;
using gen2_json::Owned;
using gen2_json::PlannedField;
using gen2_json::Text;
using gen2_json::Unsupported;
using gen2_json::append_plain_float;
using gen2_json::quoted;
using gen2_json::utf8;

constexpr size_t kInitialBufferBytes = 4096;
// One ordinary match takes one to two megabytes. A kept buffer needs no fresh pages for it.
constexpr size_t kMaxRetainedBufferBytes = 4 * 1024 * 1024;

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
    Text out;
    EncodedObjects objects;

    void integer(PyObject* object) {
        int overflow = 0;
        long long val = PyLong_AsLongLongAndOverflow(object, &overflow);
        if (overflow || PyErr_Occurred()) throw Unsupported{};
        char* const target = out.room(32);
        const auto res = std::to_chars(target, target + 32, val);
        if (res.ec != std::errc{}) throw Unsupported{};
        out.advance(static_cast<size_t>(res.ptr - target));
    }

    void floating(double val) {
        if (append_plain_float(out, val)) return;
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

    // ---- exact frozen model graphs, admitted by a plan built from their classes
    // Members, the array item holder or the dict snapshot owns a reference
    // in addition to the parent. With just these two, encoding directly
    // avoids a table entry for every single-use model of a large slot.
    // A missed reuse only writes the value again.
    void shared_model(PyObject* object, const ModelPlan& plan, const ModelPlans& plans, unsigned depth) {
        if (Py_REFCNT(object) <= 2) return planned_model(object, plan, plans, depth);
        if (const auto* const known = objects.known(object, &plan)) {
            const size_t at = known->at, size = known->size;
            char* const target = out.room(size);  // may move the text
            std::memcpy(target, out.data() + at, size);
            out.advance(size);
            return;
        }
        const size_t start = out.size();
        const auto round = objects.round();
        planned_model(object, plan, plans, depth);
        if (objects.round() == round) objects.remember(object, &plan, start, out.size() - start);
    }

    void planned_model(PyObject* object, const ModelPlan& plan, const ModelPlans& plans, unsigned depth) {
        // Predicates and opaque descendants can run Python code, so hold every
        // value on the current path instead of relying on its container.
        const gen2_json::Members members(object, plan);
        out += '{';
        bool first = true;
        for (size_t i = 0; i < plan.fields.size(); ++i) {
            const PlannedField& field = plan.fields[i];
            PyObject* const child = members[i];
            if (field.exclude_if && excluded(field, child)) continue;
            out.append(field.prefix.data() + first, field.prefix.size() - first);
            first = false;
            planned_value(child, field, plans, depth + 1);
        }
        out += '}';
    }

    bool excluded(const PlannedField& field, PyObject* value) {
        objects.forget();
        const Owned answer(PyObject_CallOneArg(field.exclude_if.get(), value));
        const int truth = answer ? PyObject_IsTrue(answer.get()) : -1;
        if (truth < 0) throw Unsupported{};
        return truth == 1;
    }

    void planned_array(PyObject* value, const PlannedField& field, const ModelPlans& plans, unsigned depth) {
        out += '[';
        for (Py_ssize_t i = 0; i < PySequence_Fast_GET_SIZE(value); ++i) {
            if (i) out += ',';
            const Owned item(Py_NewRef(PySequence_Fast_GET_ITEM(value, i)));
            planned_value(item.get(), field, plans, depth + 1);
        }
        out += ']';
    }

    void planned_dict(PyObject* value, const PlannedField& field, const ModelPlans& plans, unsigned depth) {
        // Nested members reuse the per-depth layouts, and an opaque one may
        // change this dict. Iterate over a private snapshot.
        const Owned snapshot(PyDict_Copy(value));
        if (!snapshot) throw Unsupported{};
        Layout layout;
        layout.collect(snapshot.get());
        out += '{';
        for (size_t k = 0; k < layout.order.size(); ++k) {
            if (k) out += ',';
            const auto& entry = layout.fields[layout.order[k]];
            quoted(out, entry.key);
            out += ':';
            planned_value(entry.value, field, plans, depth + 1);
        }
        out += '}';
    }

    void planned_value(PyObject* value, const PlannedField& field, const ModelPlans& plans, unsigned depth) {
        if (depth >= max_depth) throw Unsupported{};
        PyTypeObject* type = Py_TYPE(value);
        // Most members are plain numbers and texts, which no class plan holds.
        if (type == &PyFloat_Type && (field.scalars & gen2_json::kFloat)) return floating(PyFloat_AS_DOUBLE(value));
        if (type == &PyUnicode_Type && (field.scalars & gen2_json::kText)) return quoted(out, utf8(value));
        for (const auto& admitted : field.admitted) {
            if (admitted.type != type) continue;
            if (admitted.members) {
                const auto known = admitted.members->find(value);
                if (known == admitted.members->end()) throw Unsupported{};
                out += known->second;
            } else if (admitted.opaque) {
                opaque_model(value, plans, depth);
            } else {
                shared_model(value, plans.models[admitted.plan], plans, depth);
            }
            return;
        }
        if (is_array(value)) planned_array(value, field, plans, depth);
        else if (PyDict_CheckExact(value)) planned_dict(value, field, plans, depth);
        else if (field.scalars & gen2_json::scalar_kind(value)) scalar(value);
        else throw Unsupported{};
    }

    void opaque_model(PyObject* value, const ModelPlans& plans, unsigned depth) {
        // Custom serializers stay authoritative. The callback may reenter this
        // module, which then uses its own Encoder (see ScratchGuard).
        objects.forget();
        const Owned body(PyObject_CallOneArg(plans.dump.get(), value));
        if (!body) throw Unsupported{};
        write(body.get(), depth);
        // The layouts from here down refer to keys of ``body``, which is
        // released now. The next record must not be compared with them.
        for (unsigned i = depth; i < max_used_depth; ++i) levels[i].clear();
    }

public:
    Encoder() { out.reserve(kInitialBufferBytes); }

    PyObject* encode_model(PyObject* value, const ModelPlans& plans) {
        if (Py_TYPE(value) != plans.root) throw Unsupported{};
        planned_model(value, plans.models.front(), plans, 0);
        if (out.size() > PY_SSIZE_T_MAX) throw Unsupported{};
        return PyBytes_FromStringAndSize(out.data(), static_cast<Py_ssize_t>(out.size()));
    }

    void reset() {
        for (unsigned i = 0; i < max_used_depth; ++i) {
            levels[i].clear();
        }
        max_used_depth = 0;
        objects.forget();
        if (out.capacity() > kMaxRetainedBufferBytes) {
            out.release();
            out.reserve(kInitialBufferBytes);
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

PyObject* encode_model(PyObject*, PyObject* const* args, Py_ssize_t count) {
    if (count != 2) {
        PyErr_SetString(PyExc_TypeError, "encode_model expects a plan and a model");
        return nullptr;
    }
    const ModelPlans* plans = gen2_json::model_plans(args[0]);
    if (!plans) return nullptr;
    try {
        ScratchGuard guard(scratch_encoder(), scratch_in_use());
        if (guard.owns) return guard.encoder.encode_model(args[1], *plans);
        Encoder fallback;
        return fallback.encode_model(args[1], *plans);
    } catch (const Unsupported&) {
        // Text without a UTF-8 form: the ordinary serializer decides.
        if (PyErr_Occurred() && PyErr_ExceptionMatches(PyExc_UnicodeEncodeError)) PyErr_Clear();
        if (PyErr_Occurred()) return nullptr;
        Py_RETURN_NONE;
    } catch (...) {
        return PyErr_NoMemory();
    }
}

// The isolated -I build probe has no application imports. Load coefficient
// tables only after the verified writer has been admitted by native_module.
PyObject* enable_math(PyObject* self, PyObject*) {
    if (!PyObject_HasAttrString(self, "fast_total") && !sport_math::install(self)) return nullptr;
    return PyBool_FromLong(PyObject_HasAttrString(self, "fast_total"));
}

PyMethodDef methods[] = {
    {"round_places", reinterpret_cast<PyCFunction>(reinterpret_cast<void (*)()>(sport_math::round_places)),
     METH_FASTCALL, "CPython decimal rounding for match values, or None to defer to Python."},
    {"enable_sport_math", enable_math, METH_NOARGS, "Bind optional sport-math.v3 tables."},
    {"match_rng", gen2_rng::match_rng, METH_O, "Compiled equivalent of DeterministicRng(seed), or None."},
    {"model_plan", gen2_json::compile_model_plans, METH_VARARGS, "Compile a class plan for encode_model."},
    {"encode_model", reinterpret_cast<PyCFunction>(reinterpret_cast<void (*)()>(encode_model)), METH_FASTCALL,
     "Canonical bytes of an exact planned model, or None for the ordinary serializer."},
    {"encode", encode, METH_O, "Canonical bytes, or None for the ordinary serializer."},
    {"share_field_sets", gen2_fields::share_field_sets, METH_VARARGS, "Share equal field name sets of models."},
    {"compact_values", gen2_compact::compact_values, METH_VARARGS, "Share equal immutable values of one graph."},
    {"graph_table", gen2_graph::graph_table, METH_VARARGS, "Class table for encode_graph and decode_graph."},
    {"encode_graph", gen2_graph::encode_graph, METH_VARARGS, "One model graph for another process, or None."},
    {"decode_graph", gen2_graph::decode_graph, METH_VARARGS, "The model graph of encode_graph."},
    {"content_bytes", gen2_guard::content_bytes, METH_VARARGS, "The complete current content of one model graph, or None."},
    {nullptr, nullptr, 0, nullptr}
};
PyModuleDef module = {PyModuleDef_HEAD_INIT, "_g2_canonical", nullptr, -1, methods};
}  // namespace

PyMODINIT_FUNC PyInit__g2_canonical() {
    PyObject* result = PyModule_Create(&module);
    if (!result) return nullptr;
    if (!gen2_rng::prepare_type() || !v3::register_api(result)) {
        Py_DECREF(result);
        return nullptr;
    }
    if (PyModule_AddIntConstant(result, "SPORT_MATH_API", 1) < 0 ||
        PyModule_AddIntConstant(result, "WRITER_API", 1) < 0 ||
        PyModule_AddIntConstant(result, "MODEL_API", 1) < 0 ||
        PyModule_AddIntConstant(result, "PY_MINOR", PY_MINOR_VERSION) < 0) {
        Py_DECREF(result);
        return nullptr;
    }
    return result;
}
