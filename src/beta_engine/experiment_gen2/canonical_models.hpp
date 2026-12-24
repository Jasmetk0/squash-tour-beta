// Class plans for encoding exact Pydantic model graphs without an intermediate dump.
// Python derives a plan from the classes once (model_encoding.py). A plan only says
// which exact types a member may hold. Any other value declines the whole model.
#pragma once

#include "canonical_fields.hpp"
#include <memory>
#include <unordered_map>
#include <utility>

namespace gen2_json {
struct Release {
    void operator()(PyObject* object) const { Py_XDECREF(object); }
};
using Owned = std::unique_ptr<PyObject, Release>;
using EnumMembers = std::unordered_map<PyObject*, std::string>;

struct Admitted {
    PyTypeObject* type;                         // kept alive by ModelPlans::keep
    size_t plan = 0;                            // index of a model plan
    bool opaque = false;                        // delegate to the ordinary serializer
    std::shared_ptr<const EnumMembers> members;  // an enum: member -> encoded value
};

// Exact scalar types a member may hold. JSON mode converts by the DECLARED type
// (an int in a float member is written as 1.0), so the value alone cannot decide.
enum Scalar : unsigned { kText = 1, kInteger = 2, kFloat = 4, kBool = 8, kNone = 16, kAllScalars = 31 };

inline unsigned scalar_kind(PyObject* value) {
    if (PyUnicode_CheckExact(value)) return kText;
    if (PyLong_CheckExact(value)) return kInteger;
    if (PyFloat_CheckExact(value)) return kFloat;
    if (PyBool_Check(value)) return kBool;
    return value == Py_None ? static_cast<unsigned>(kNone) : 0u;
}

struct PlannedField {
    Owned name;
    std::string prefix;  // a comma, the encoded key and its colon
    std::vector<Admitted> admitted;
    unsigned scalars = 0;
    Owned exclude_if;  // the field's own predicate, or null
    bool quiet = false;  // encoding any admitted value never calls Python
};

struct ModelPlan {
    bool attributes = false;           // a slotted dataclass, which has no instance state
    bool quiet = false;                // every field is quiet, so nothing can change while it is encoded
    size_t members = 0;                // exact size of the instance state, excluded fields included
    std::vector<PlannedField> fields;  // in canonical key order
    // The order in which the last looked up state held its members: the key,
    // and its position in ``fields``, or -1 for an excluded field.
    mutable std::vector<std::pair<Owned, Py_ssize_t>> layout;
};

// The current value of every planned field, in their order. Strong references,
// unless nothing below this model can call Python and so release a value.
class Members {
    static constexpr size_t kInline = 48;
    PyObject* near_[kInline];
    std::unique_ptr<PyObject*[]> far_;
    PyObject** values_ = near_;
    size_t count_;
    bool held_;

    PyObject* taken(PyObject* value) const { return held_ ? Py_NewRef(value) : value; }

    void clear() {
        if (!held_) return;
        for (size_t i = 0; i < count_; ++i) Py_CLEAR(values_[i]);
    }

    // Instances of one class nearly always hold their members in one order.
    // Compare every key with that order instead of looking each of them up.
    bool ordered(PyObject* state, const ModelPlan& plan) {
        if (plan.layout.size() != plan.members) return false;
        Py_ssize_t pos = 0;
        PyObject *key, *value;
        size_t i = 0, found = 0;
        while (PyDict_Next(state, &pos, &key, &value)) {
            if (i >= plan.layout.size()) return false;
            const auto& [name, index] = plan.layout[i++];
            if (key != name.get() && !(PyUnicode_CheckExact(key) && PyUnicode_Compare(key, name.get()) == 0))
                return false;
            if (index < 0) continue;
            values_[index] = taken(value);
            ++found;
        }
        return found == count_;
    }

    void looked_up(PyObject* state, const ModelPlan& plan) {
        for (size_t i = 0; i < count_; ++i) {
            PyObject* const value = PyDict_GetItemWithError(state, plan.fields[i].name.get());
            if (!value) throw Unsupported{};
            values_[i] = taken(value);
        }
        std::vector<std::pair<Owned, Py_ssize_t>> layout;
        Py_ssize_t pos = 0;
        PyObject *key, *value;
        while (PyDict_Next(state, &pos, &key, &value)) {
            if (!PyUnicode_CheckExact(key)) return;
            const auto name = utf8(key);
            const auto field = std::lower_bound(plan.fields.begin(), plan.fields.end(), name,
                [](const PlannedField& known, View wanted) { return utf8(known.name.get()) < wanted; });
            const bool planned = field != plan.fields.end() && utf8(field->name.get()) == name;
            layout.emplace_back(Py_NewRef(key), planned ? field - plan.fields.begin() : -1);
        }
        plan.layout.swap(layout);
    }

public:
    Members(PyObject* object, const ModelPlan& plan) : count_(plan.fields.size()), held_(!plan.quiet) {
        if (count_ > kInline) {
            far_.reset(new PyObject*[count_]);
            values_ = far_.get();
        }
        std::fill_n(values_, count_, nullptr);
        try {
            if (plan.attributes) {
                for (size_t i = 0; i < count_; ++i) {
                    values_[i] = PyObject_GetAttr(object, plan.fields[i].name.get());
                    if (!values_[i]) throw Unsupported{};
                }
                return;
            }
            const Owned state(PyObject_GenericGetDict(object, nullptr));
            if (!state || !PyDict_CheckExact(state.get()) ||
                static_cast<size_t>(PyDict_Size(state.get())) != plan.members) throw Unsupported{};
            if (!ordered(state.get(), plan)) {
                clear();
                if (PyErr_Occurred()) throw Unsupported{};
                looked_up(state.get(), plan);
            }
        } catch (...) {
            clear();
            throw;
        }
    }
    Members(const Members&) = delete;
    Members& operator=(const Members&) = delete;
    ~Members() { clear(); }

    PyObject* operator[](size_t index) const { return values_[index]; }
};

struct ModelPlans {
    PyTypeObject* root = nullptr;
    std::vector<ModelPlan> models;
    Owned dump;
    Owned keep;  // the whole Python specification
};

constexpr const char* kPlanCapsule = "beta_engine.gen2.model_plan";

inline const ModelPlans* model_plans(PyObject* capsule) {
    return static_cast<const ModelPlans*>(PyCapsule_GetPointer(capsule, kPlanCapsule));
}

inline void require(bool condition, const char* message) {
    if (condition) return;
    if (!PyErr_Occurred()) PyErr_SetString(PyExc_TypeError, message);
    throw Unsupported{};
}

// admitted: (type, None) opaque | (type, int) model | (type, {member: str}) enum
inline Admitted compile_admitted(PyObject* row, size_t model_count) {
    require(PyTuple_CheckExact(row) && PyTuple_GET_SIZE(row) == 2, "Invalid admitted type");
    PyObject* type = PyTuple_GET_ITEM(row, 0);
    PyObject* how = PyTuple_GET_ITEM(row, 1);
    require(PyType_Check(type), "Invalid admitted type");
    Admitted result{reinterpret_cast<PyTypeObject*>(type), 0, false, nullptr};
    if (how == Py_None) {
        result.opaque = true;
    } else if (PyLong_CheckExact(how)) {
        const Py_ssize_t index = PyLong_AsSsize_t(how);
        require(index >= 0 && static_cast<size_t>(index) < model_count, "Invalid model plan index");
        result.plan = static_cast<size_t>(index);
    } else {
        require(PyDict_CheckExact(how), "Invalid admitted type");
        auto members = std::make_shared<EnumMembers>();
        Py_ssize_t pos = 0;
        PyObject *member, *value;
        while (PyDict_Next(how, &pos, &member, &value)) {
            require(PyUnicode_CheckExact(value), "Invalid enum value");
            quoted((*members)[member], utf8(value));
        }
        result.members = std::move(members);
    }
    return result;
}

// model: (state size or None, ((name, (admitted, ...), exclude_if, scalars), ...)), names in canonical order
inline ModelPlan compile_model(PyObject* row, size_t model_count) {
    require(PyTuple_CheckExact(row) && PyTuple_GET_SIZE(row) == 2, "Invalid model plan");
    ModelPlan plan;
    PyObject* size = PyTuple_GET_ITEM(row, 0);
    plan.attributes = size == Py_None;
    const Py_ssize_t members = plan.attributes ? 0 : PyLong_AsSsize_t(size);
    PyObject* fields = PyTuple_GET_ITEM(row, 1);
    require(members >= 0 && PyTuple_CheckExact(fields), "Invalid model plan");
    plan.members = static_cast<size_t>(members);
    for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(fields); ++i) {
        PyObject* item = PyTuple_GET_ITEM(fields, i);
        require(PyTuple_CheckExact(item) && PyTuple_GET_SIZE(item) == 4 &&
                PyTuple_CheckExact(PyTuple_GET_ITEM(item, 1)), "Invalid model field");
        PlannedField field;
        const View name = utf8(PyTuple_GET_ITEM(item, 0));
        require(plan.fields.empty() || utf8(plan.fields.back().name.get()) < name, "Unordered model fields");
        field.name.reset(Py_NewRef(PyTuple_GET_ITEM(item, 0)));
        field.prefix = ',';
        quoted(field.prefix, name);
        field.prefix += ':';
        PyObject* admitted = PyTuple_GET_ITEM(item, 1);
        for (Py_ssize_t k = 0; k < PyTuple_GET_SIZE(admitted); ++k)
            field.admitted.push_back(compile_admitted(PyTuple_GET_ITEM(admitted, k), model_count));
        PyObject* predicate = PyTuple_GET_ITEM(item, 2);
        require(predicate == Py_None || PyCallable_Check(predicate), "Invalid model field");
        if (predicate != Py_None) field.exclude_if.reset(Py_NewRef(predicate));
        const long scalars = PyLong_AsLong(PyTuple_GET_ITEM(item, 3));
        require(scalars >= 0 && scalars <= kAllScalars, "Invalid model field");
        field.scalars = static_cast<unsigned>(scalars);
        plan.fields.push_back(std::move(field));
    }
    return plan;
}

// Start from "all quiet" and withdraw it until nothing changes: classes may contain themselves.
inline void mark_quiet(std::vector<ModelPlan>& models) {
    for (ModelPlan& plan : models) plan.quiet = !plan.attributes;
    for (bool changed = true; changed;) {
        changed = false;
        for (ModelPlan& plan : models) {
            bool all = !plan.attributes;
            for (PlannedField& field : plan.fields) {
                field.quiet = !field.exclude_if && std::all_of(field.admitted.begin(), field.admitted.end(),
                    [&models](const Admitted& row) { return row.members || (!row.opaque && models[row.plan].quiet); });
                all = all && field.quiet;
            }
            changed = changed || plan.quiet != all;
            plan.quiet = all;
        }
    }
}

inline void release_plans(PyObject* capsule) {
    delete static_cast<ModelPlans*>(PyCapsule_GetPointer(capsule, kPlanCapsule));
}

inline PyObject* compile_model_plans(PyObject*, PyObject* args) {
    PyObject *root, *models, *dump;
    if (!PyArg_ParseTuple(args, "O!O!O", &PyType_Type, &root, &PyTuple_Type, &models, &dump)) return nullptr;
    try {
        auto plans = std::make_unique<ModelPlans>();
        const size_t count = static_cast<size_t>(PyTuple_GET_SIZE(models));
        require(count > 0 && PyCallable_Check(dump), "Invalid model plans");
        plans->root = reinterpret_cast<PyTypeObject*>(root);
        plans->dump.reset(Py_NewRef(dump));
        plans->keep.reset(Py_NewRef(args));
        for (size_t i = 0; i < count; ++i)
            plans->models.push_back(compile_model(PyTuple_GET_ITEM(models, static_cast<Py_ssize_t>(i)), count));
        mark_quiet(plans->models);
        PyObject* capsule = PyCapsule_New(plans.get(), kPlanCapsule, release_plans);
        if (capsule) plans.release();
        return capsule;
    } catch (const Unsupported&) {
        if (!PyErr_Occurred()) PyErr_SetString(PyExc_TypeError, "Invalid model plans");
        return nullptr;
    } catch (...) {
        return PyErr_NoMemory();
    }
}
}  // namespace gen2_json
