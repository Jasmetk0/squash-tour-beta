// Replace equal __pydantic_fields_set__ objects of frozen models by one shared set.
#pragma once

#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <structmember.h>
#include <vector>

namespace gen2_fields {

// A borrowed set of `known` equal to `current`, null when there is none.
inline PyObject* find_equal(PyObject* known, PyObject* current) {
    for (Py_ssize_t index = 0; index < PyTuple_GET_SIZE(known); ++index) {
        PyObject* candidate = PyTuple_GET_ITEM(known, index);
        if (candidate == current) return candidate;
        if (PySet_GET_SIZE(candidate) != PySet_GET_SIZE(current)) continue;
        const int equal = PyObject_RichCompareBool(candidate, current, Py_EQ);
        if (equal < 0) return nullptr;
        if (equal) return candidate;
    }
    return nullptr;
}

// Append a private copy of `current` to the class entry; returns it borrowed.
inline PyObject* remember(PyObject* table, PyObject* type, PyObject* known, PyObject* current) {
    const Py_ssize_t size = PyTuple_GET_SIZE(known);
    PyObject* copy = PySet_New(current);
    if (!copy) return nullptr;
    PyObject* entry = PyTuple_New(size + 1);
    if (!entry) {
        Py_DECREF(copy);
        return nullptr;
    }
    for (Py_ssize_t index = 0; index < size; ++index) {
        PyObject* item = PyTuple_GET_ITEM(known, index);
        Py_INCREF(item);
        PyTuple_SET_ITEM(entry, index, item);
    }
    PyTuple_SET_ITEM(entry, size, copy);
    const int failed = PyDict_SetItem(table, type, entry);
    Py_DECREF(entry);
    return failed < 0 ? nullptr : copy;
}

inline void push(std::vector<PyObject*>& pending, PyObject* value) {
    if (PyObject_IS_GC(value)) pending.push_back(value);
}

inline void push_values(std::vector<PyObject*>& pending, PyObject* dict) {
    PyObject *key, *value;
    Py_ssize_t position = 0;
    while (PyDict_Next(dict, &position, &key, &value)) push(pending, value);
}

// share_field_sets(root, table, base, slot, eligible) -> number of replaced sets
//
// Walks models, tuples, lists and dicts below `root`, which the caller owns.
// `table` maps a class to its shared sets, or to None when `eligible(class)`
// was false. A model that already holds a shared set was visited before, so
// its values are not walked again.
inline PyObject* share_field_sets(PyObject*, PyObject* args) {
    PyObject *root, *table, *base, *slot, *eligible;
    if (!PyArg_ParseTuple(args, "OO!O!O!O", &root, &PyDict_Type, &table, &PyType_Type, &base,
                          &PyMemberDescr_Type, &slot, &eligible)) {
        return nullptr;
    }
    const PyMemberDef* member = reinterpret_cast<PyMemberDescrObject*>(slot)->d_member;
    if (PyDescr_TYPE(slot) != reinterpret_cast<PyTypeObject*>(base) || member->type != T_OBJECT_EX) {
        PyErr_SetString(PyExc_TypeError, "Expected the object slot of the model base class");
        return nullptr;
    }
    try {
        std::vector<PyObject*> pending{root};
        Py_ssize_t replaced = 0;
        while (!pending.empty()) {
            PyObject* value = pending.back();
            pending.pop_back();
            PyTypeObject* type = Py_TYPE(value);
            if (type == &PyTuple_Type) {
                for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(value); ++i) push(pending, PyTuple_GET_ITEM(value, i));
                continue;
            }
            if (type == &PyList_Type) {
                for (Py_ssize_t i = 0; i < PyList_GET_SIZE(value); ++i) push(pending, PyList_GET_ITEM(value, i));
                continue;
            }
            if (type == &PyDict_Type) {
                push_values(pending, value);
                continue;
            }
            if (!PyType_IsSubtype(type, reinterpret_cast<PyTypeObject*>(base))) continue;
            PyObject* key = reinterpret_cast<PyObject*>(type);
            PyObject* known = PyDict_GetItemWithError(table, key);
            if (!known) {
                if (PyErr_Occurred()) return nullptr;
                PyObject* answer = PyObject_CallFunctionObjArgs(eligible, key, nullptr);
                if (!answer) return nullptr;
                const int allowed = PyObject_IsTrue(answer);
                Py_DECREF(answer);
                if (allowed < 0) return nullptr;
                PyObject* entry = allowed ? PyTuple_New(0) : Py_NewRef(Py_None);
                if (!entry) return nullptr;
                const int failed = PyDict_SetItem(table, key, entry);
                Py_DECREF(entry);
                if (failed < 0) return nullptr;
                known = PyDict_GetItemWithError(table, key);
                if (!known) return nullptr;
            }
            PyObject** field = reinterpret_cast<PyObject**>(reinterpret_cast<char*>(value) + member->offset);
            PyObject* current = *field;
            if (known != Py_None && current && Py_TYPE(current) == &PySet_Type) {
                PyObject* shared = find_equal(known, current);
                if (!shared && PyErr_Occurred()) return nullptr;
                if (shared == current) continue;
                if (!shared) shared = remember(table, key, known, current);
                if (!shared) return nullptr;
                Py_INCREF(shared);
                *field = shared;
                Py_DECREF(current);
                ++replaced;
            }
            PyObject* fields = PyObject_GenericGetDict(value, nullptr);
            if (!fields) return nullptr;
            push_values(pending, fields);
            Py_DECREF(fields);
        }
        return PyLong_FromSsize_t(replaced);
    } catch (...) {
        return PyErr_NoMemory();
    }
}

}  // namespace gen2_fields
