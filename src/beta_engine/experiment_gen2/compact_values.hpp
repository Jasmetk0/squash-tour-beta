// Give equal deep-immutable values inside one private model graph one object,
// and give models a compact instance dictionary. Values never change.
#pragma once

#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <structmember.h>
#include <cstdint>
#include <cstring>
#include <functional>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace gen2_compact {

struct Failed {};  // a Python exception is set

// CPython keeps at most 30 names in the key table that instances of a class
// share. Wider models keep their dictionary.
constexpr Py_ssize_t kMaxSharedNames = 28;
constexpr int kMaxDepth = 200;

inline size_t mix(size_t seed, size_t value) {
    return seed ^ (value + 0x9e3779b97f4a7c15ULL + (seed << 6) + (seed >> 2));
}

struct FloatBits {
    static std::uint64_t bits(PyObject* value) {
        const double number = PyFloat_AS_DOUBLE(value);
        std::uint64_t out;
        std::memcpy(&out, &number, sizeof out);
        return out;
    }
};

// One pass sees hundreds of thousands of float occurrences. Keep only a
// pointer per occupied bucket, with the original 64 bits as the exact key.
// The graph and Pass::owned_ retain every representative until the pass ends.
class Floats {
    std::vector<PyObject*> table_;
    size_t count_ = 0;

    static size_t position(const std::vector<PyObject*>& table, std::uint64_t key) {
        const size_t mask = table.size() - 1;
        const std::uint64_t hash = (key ^ (key >> 32)) * 0x9e3779b97f4a7c15ULL;
        size_t at = static_cast<size_t>(hash ^ (hash >> 32)) & mask;
        while (table[at] && FloatBits::bits(table[at]) != key) at = (at + 1) & mask;
        return at;
    }

public:
    PyObject* intern(PyObject* value) {
        if (count_ * 2 >= table_.size()) {
            std::vector<PyObject*> larger(table_.empty() ? 256 : table_.size() * 2);
            for (auto* item : table_) {
                if (item) larger[position(larger, FloatBits::bits(item))] = item;
            }
            table_.swap(larger);
        }
        auto& entry = table_[position(table_, FloatBits::bits(value))];
        if (!entry) {
            entry = value;
            ++count_;
        }
        return entry;
    }
};

struct TextValue {
    size_t operator()(PyObject* value) const { return static_cast<size_t>(PyObject_Hash(value)); }
    bool operator()(PyObject* a, PyObject* b) const {
        return a == b || (PyUnicode_GET_LENGTH(a) == PyUnicode_GET_LENGTH(b) && PyUnicode_Compare(a, b) == 0);
    }
};

struct TupleItems {  // items are canonical already: identity decides
    size_t operator()(PyObject* value) const {
        size_t seed = static_cast<size_t>(PyTuple_GET_SIZE(value));
        for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(value); ++i) {
            seed = mix(seed, std::hash<void*>{}(PyTuple_GET_ITEM(value, i)));
        }
        return seed;
    }
    bool operator()(PyObject* a, PyObject* b) const {
        if (PyTuple_GET_SIZE(a) != PyTuple_GET_SIZE(b)) return false;
        for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(a); ++i) {
            if (PyTuple_GET_ITEM(a, i) != PyTuple_GET_ITEM(b, i)) return false;
        }
        return true;
    }
};

struct ModelRecord {
    PyObject* model;  // owned by the pass
    PyObject* fields;  // its current dictionary, owned by the pass
    PyObject* names;  // borrowed from the model
    size_t hash;
};

struct ModelContent {
    size_t operator()(const ModelRecord& value) const { return value.hash; }
    bool operator()(const ModelRecord& a, const ModelRecord& b) const {
        if (a.hash != b.hash || Py_TYPE(a.model) != Py_TYPE(b.model) || a.names != b.names ||
            PyDict_GET_SIZE(a.fields) != PyDict_GET_SIZE(b.fields)) {
            return false;
        }
        PyObject *key_a, *key_b, *value_a, *value_b;
        Py_ssize_t at_a = 0, at_b = 0;
        while (PyDict_Next(a.fields, &at_a, &key_a, &value_a)) {
            if (!PyDict_Next(b.fields, &at_b, &key_b, &value_b) || value_a != value_b) return false;
            if (key_a != key_b && !TextValue{}(key_a, key_b)) return false;
        }
        return true;
    }
};

class Pass {
public:
    Pass(PyTypeObject* base, Py_ssize_t names, Py_ssize_t extra, Py_ssize_t hidden, PyObject* classes,
         PyObject* describe)
        : base_(base), names_(names), extra_(extra), hidden_(hidden), classes_(classes), describe_(describe),
          sizeof_(PyUnicode_InternFromString("__sizeof__")) {
        if (!sizeof_) throw Failed{};
    }
    Pass(const Pass&) = delete;
    Pass& operator=(const Pass&) = delete;
    ~Pass() {
        Py_DECREF(sizeof_);
        // Replaced values die here, after every table that names them.
        for (PyObject* value : owned_) Py_DECREF(value);
    }

    // Leave this value and everything below it as it is.
    void finished(PyObject* value) {
        keep(value);
        seen_.emplace(value, value);
    }

    // The canonical object for `value`, borrowed. `root` keeps its identity.
    PyObject* visit(PyObject* value, bool root = false) {
        PyTypeObject* type = Py_TYPE(value);
        if (type == &PyFloat_Type) return floats_.intern(value);
        if (type == &PyUnicode_Type) {
            if (PyUnicode_READY(value) < 0 || PyObject_Hash(value) == -1) throw Failed{};
            return *texts_.insert(value).first;
        }
        if (!PyObject_IS_GC(value)) return value;
        const bool model = PyType_IsSubtype(type, base_);
        if (!model && type != &PyTuple_Type && type != &PyList_Type && type != &PyDict_Type) return value;
        // An unaliased child cannot occur elsewhere. Check before keep()
        // adds our own reference. Shared containers still use the full map.
        const bool shared = Py_REFCNT(value) > 1;
        if (shared) {
            const auto known = seen_.find(value);
            if (known != seen_.end()) return known->second;
        }
        if (++depth_ > kMaxDepth) {
            PyErr_SetString(PyExc_RecursionError, "Model graph is too deep to compact");
            throw Failed{};
        }
        keep(value);
        PyObject* result = model ? visit_model(value, root) : visit_container(value, root);
        if (result != value) ++merged_;
        if (shared) seen_.emplace(value, result);
        --depth_;
        return result;
    }

    Py_ssize_t merged() const { return merged_; }
    Py_ssize_t compacted() const { return compacted_; }

private:
    PyObject* visit_tuple(PyObject* value, bool root) {
        for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(value); ++i) {
            PyObject* item = PyTuple_GET_ITEM(value, i);
            PyObject* canonical = visit(item);
            if (canonical == item) continue;
            // Transfer the tuple's old reference to the pass before replacement.
            owned_.push_back(item);
            Py_INCREF(canonical);
            PyTuple_SET_ITEM(value, i, canonical);
        }
        if (root || !PyTuple_GET_SIZE(value)) return value;
        return *tuples_.insert(value).first;
    }

    PyObject* visit_container(PyObject* value, bool root) {
        if (PyTuple_CheckExact(value)) return visit_tuple(value, root);
        // Containers that can change are never merged or rewritten.
        if (PyList_CheckExact(value)) descend_list(value);
        else descend_dict(value);
        return value;
    }

    void descend_list(PyObject* value) {
        for (Py_ssize_t i = 0; i < PyList_GET_SIZE(value); ++i) descend(PyList_GET_ITEM(value, i));
    }

    void descend_dict(PyObject* value) {
        PyObject *key, *item;
        Py_ssize_t at = 0;
        while (PyDict_Next(value, &at, &key, &item)) descend(item);
    }

    void keep(PyObject* value) {
        owned_.push_back(value);
        Py_INCREF(value);
    }

    void descend(PyObject* value) {
        if (PyObject_IS_GC(value)) visit(value);
    }

    PyObject*& slot(PyObject* model, Py_ssize_t offset) const {
        return *reinterpret_cast<PyObject**>(reinterpret_cast<char*>(model) + offset);
    }

    // The remembered (frozen, shape) of a model class. A frozen class may have
    // equal values as one object. `shape` is an empty private class.
    PyObject* described(PyTypeObject* type) {
        PyObject* key = reinterpret_cast<PyObject*>(type);
        PyObject* known = PyDict_GetItemWithError(classes_, key);
        if (known) return known;
        if (PyErr_Occurred()) throw Failed{};
        PyObject* answer = PyObject_CallFunctionObjArgs(describe_, key, nullptr);
        if (!answer) throw Failed{};
        const bool valid = PyTuple_CheckExact(answer) && PyTuple_GET_SIZE(answer) == 2 &&
                           PyBool_Check(PyTuple_GET_ITEM(answer, 0)) && PyType_Check(PyTuple_GET_ITEM(answer, 1)) &&
                           PyType_HasFeature(reinterpret_cast<PyTypeObject*>(PyTuple_GET_ITEM(answer, 1)),
                                             Py_TPFLAGS_HEAPTYPE);
        if (!valid) PyErr_SetString(PyExc_TypeError, "Expected (frozen, shape class) for a model class");
        const int failed = valid ? PyDict_SetItem(classes_, key, answer) : -1;
        Py_DECREF(answer);  // the dictionary keeps it
        if (failed < 0) throw Failed{};
        return answer;
    }

    Py_ssize_t size_of(PyObject* value) {
        PyObject* number = PyObject_CallMethodNoArgs(value, sizeof_);
        if (!number) throw Failed{};
        const Py_ssize_t size = PyLong_AsSsize_t(number);
        Py_DECREF(number);
        if (size == -1 && PyErr_Occurred()) throw Failed{};
        return size;
    }

    // The same names, order and value objects over the key table that all
    // instances of the shape class share, or the given dictionary if that is
    // not smaller. The model class itself cannot serve: pydantic-core creates
    // instances without attributes, and CPython shrinks a table left unused.
    // Only public operations of an ordinary instance are used.
    PyObject* narrow(PyObject* model, PyObject* fields, PyObject* shape, size_t held) {
        const Py_ssize_t count = PyDict_GET_SIZE(fields);
        PyTypeObject* type = reinterpret_cast<PyTypeObject*>(shape);
        if (count < 1 || count > kMaxSharedNames) return fields;
        PyObject* blank = PyBaseObject_Type.tp_new(type, empty(), nullptr);
        if (!blank) throw Failed{};
        PyObject* made = PyObject_GenericGetDict(blank, nullptr);
        Py_DECREF(blank);
        if (!made) throw Failed{};
        owned_.push_back(made);
        PyObject *key, *item;
        Py_ssize_t at = 0;
        while (PyDict_Next(fields, &at, &key, &item)) {
            if (PyDict_SetItem(made, key, item) < 0) throw Failed{};
        }
        PyObject *made_key, *made_item;
        Py_ssize_t made_at = 0;
        at = 0;
        bool same = PyDict_CheckExact(made) && PyDict_GET_SIZE(made) == count;
        while (same && PyDict_Next(fields, &at, &key, &item)) {
            same = PyDict_Next(made, &made_at, &made_key, &made_item) && made_item == item &&
                   (made_key == key || TextValue{}(made_key, key));
        }
        if (!same || size_of(made) >= size_of(fields)) {
            owned_.pop_back();
            Py_DECREF(made);
            return fields;
        }
        if (PyObject_GenericSetDict(model, made, nullptr) < 0) throw Failed{};
        // Identical values remain owned by made. Keep exactly the dictionary
        // used for later model comparisons, before publishing a ModelRecord.
        owned_[held] = made;
        owned_.pop_back();
        Py_DECREF(fields);
        ++compacted_;
        return made;
    }

    PyObject* visit_model(PyObject* model, bool root) {
        PyObject* fields = PyObject_GenericGetDict(model, nullptr);
        if (!fields) throw Failed{};
        const size_t held = owned_.size();
        owned_.push_back(fields);
        if (!PyDict_CheckExact(fields)) return model;
        PyObject* known = described(Py_TYPE(model));
        const bool immutable = PyTuple_GET_ITEM(known, 0) == Py_True;
        PyObject* shape = PyTuple_GET_ITEM(known, 1);
        PyObject *key, *item;
        Py_ssize_t at = 0;
        size_t hash = std::hash<void*>{}(Py_TYPE(model));
        bool plain = true;
        while (PyDict_Next(fields, &at, &key, &item)) {
            if (!PyUnicode_CheckExact(key)) {
                plain = false;
                descend(item);
                continue;
            }
            PyObject* canonical = visit(item);
            if (canonical != item) {
                keep(item);
                // An existing name gets an equal value: the table keeps its shape.
                if (PyDict_SetItem(fields, key, canonical) < 0) throw Failed{};
            }
            hash = mix(hash, std::hash<void*>{}(canonical));
        }
        PyObject* names = slot(model, names_);
        PyObject* extra = slot(model, extra_);
        PyObject* hidden = slot(model, hidden_);
        if (!plain) return model;
        if (!root && immutable && names && (!extra || extra == Py_None) && (!hidden || hidden == Py_None)) {
            const ModelRecord record{model, fields, names, mix(hash, std::hash<void*>{}(names))};
            const auto entry = models_.find(record);
            if (entry != models_.end()) return entry->model;
            PyObject* small = narrow(model, fields, shape, held);
            models_.insert(ModelRecord{model, small, names, record.hash});
            return model;
        }
        narrow(model, fields, shape, held);
        return model;
    }

    static PyObject* empty() {
        static PyObject* value = PyTuple_New(0);
        if (!value) throw Failed{};
        return value;
    }

    PyTypeObject* base_;
    Py_ssize_t names_, extra_, hidden_;
    PyObject *classes_, *describe_, *sizeof_;
    Floats floats_;
    std::unordered_set<PyObject*, TextValue, TextValue> texts_;
    std::unordered_set<PyObject*, TupleItems, TupleItems> tuples_;
    std::unordered_set<ModelRecord, ModelContent, ModelContent> models_;
    std::unordered_map<PyObject*, PyObject*> seen_;
    std::vector<PyObject*> owned_;
    Py_ssize_t merged_ = 0, compacted_ = 0;
    int depth_ = 0;
};

inline bool model_slot(PyObject* descriptor, PyTypeObject* base, Py_ssize_t* offset) {
    const PyMemberDef* member = reinterpret_cast<PyMemberDescrObject*>(descriptor)->d_member;
    if (PyDescr_TYPE(descriptor) != base || member->type != T_OBJECT_EX) return false;
    *offset = member->offset;
    return true;
}

// compact_values(root, classes, describe, base, names, extra, private[, finished])
//     -> (merged values, compacted dictionaries)
//
// The caller owns the complete graph below `root` and equal field name sets
// are one object already (share_field_sets). `classes` remembers the answers
// of `describe(class)`. The models of the tuple `finished` are compact already
// and not walked again. Everything else is forgotten on return.
inline PyObject* compact_values(PyObject*, PyObject* args) {
    PyObject *root, *classes, *describe, *base, *names, *extra, *hidden, *finished = nullptr;
    if (!PyArg_ParseTuple(args, "OO!OO!O!O!O!|O!", &root, &PyDict_Type, &classes, &describe, &PyType_Type, &base,
                          &PyMemberDescr_Type, &names, &PyMemberDescr_Type, &extra, &PyMemberDescr_Type, &hidden,
                          &PyTuple_Type, &finished)) {
        return nullptr;
    }
    PyTypeObject* type = reinterpret_cast<PyTypeObject*>(base);
    Py_ssize_t at_names, at_extra, at_hidden;
    if (!model_slot(names, type, &at_names) || !model_slot(extra, type, &at_extra) ||
        !model_slot(hidden, type, &at_hidden)) {
        PyErr_SetString(PyExc_TypeError, "Expected the object slots of the model base class");
        return nullptr;
    }
    try {
        Pass pass(type, at_names, at_extra, at_hidden, classes, describe);
        for (Py_ssize_t i = 0; finished && i < PyTuple_GET_SIZE(finished); ++i) {
            pass.finished(PyTuple_GET_ITEM(finished, i));
        }
        pass.visit(root, true);
        return Py_BuildValue("nn", pass.merged(), pass.compacted());
    } catch (const Failed&) {
        return nullptr;
    } catch (...) {
        return PyErr_NoMemory();
    }
}

}  // namespace gen2_compact
