// Move one graph of ordinary Pydantic models between two processes of this engine.
//
// The sender numbers every distinct value once. Floats (by their bits), exact
// strings, integers, tuples and frozen models are equal by content; models that
// can change, lists and dicts only by identity. The receiver builds each number
// as one object. The classes come from the same table on both sides. A value
// outside that table declines the complete graph and nothing is sent.
#pragma once

#include "compact_values.hpp"
#include <memory>
#include <string>
#include <string_view>

namespace gen2_graph {
struct Declined {};
struct Damaged {};
using gen2_compact::Failed;
using gen2_compact::mix;

struct Release {
    void operator()(PyObject* object) const { Py_XDECREF(object); }
};
using Owned = std::unique_ptr<PyObject, Release>;

enum Op : unsigned char { kFloat = 1, kText, kInteger, kTuple, kList, kDict, kModel, kMember };
constexpr std::uint32_t kNone = 0, kFalse = 1, kTrue = 2, kFirst = 3;
constexpr size_t kMaxFields = 64;
constexpr int kMaxDepth = 100;

struct Slots {
    PyTypeObject* base = nullptr;
    Py_ssize_t names = 0, extra = 0, hidden = 0;
    static PyObject*& at(PyObject* model, Py_ssize_t offset) {
        return *reinterpret_cast<PyObject**>(reinterpret_cast<char*>(model) + offset);
    }
};

// A model or a slotted dataclass: its field names in order. An enum: its members.
// Only the binary guards know dataclasses, a transfer declines them.
struct Class {
    Owned type;
    Owned items;  // tuple of names or of members
    bool model = false, frozen = false, record = false;
    Owned blank;  // a dictionary of the names in order, each None
    std::unordered_map<std::uint64_t, std::pair<Owned, bool>> names;  // mask -> (set, shared by all)
    PyTypeObject* cls() const { return reinterpret_cast<PyTypeObject*>(type.get()); }
};

struct Table {
    Slots slots;
    std::vector<Class> classes;
    std::unordered_map<PyTypeObject*, std::uint32_t> index;
    std::unordered_map<PyObject*, std::pair<std::uint32_t, std::uint32_t>> members;
    Owned named;  // named(class, names) -> (set, shared by all)
    // Values equal across the graphs one receiver builds. They keep a reference.
    std::unordered_map<std::uint64_t, Owned> floats;
    std::unordered_map<std::string, Owned> texts;
};

constexpr const char* kCapsule = "beta_engine.gen2.graph_table";
inline Table* table_of(PyObject* capsule) { return static_cast<Table*>(PyCapsule_GetPointer(capsule, kCapsule)); }
inline void release_table(PyObject* capsule) { delete table_of(capsule); }

inline bool plain_models(PyTypeObject* type, PyTypeObject* base) {
    // Beside the slots and the dictionary only a list of weak references.
    return PyType_IsSubtype(type, base) && type->tp_itemsize == 0 &&
           type->tp_basicsize - base->tp_basicsize <= static_cast<Py_ssize_t>(sizeof(PyObject*));
}

// graph_table(classes, named, base, names, extra, private)
// classes: ((model, field names, frozen, shape class or None) | (dataclass, field names, None)
//           | (enum, members), ...)
inline PyObject* graph_table(PyObject*, PyObject* args) {
    PyObject *rows, *named, *base, *names, *extra, *hidden;
    if (!PyArg_ParseTuple(args, "O!OO!O!O!O!", &PyTuple_Type, &rows, &named, &PyType_Type, &base,
                          &PyMemberDescr_Type, &names, &PyMemberDescr_Type, &extra, &PyMemberDescr_Type, &hidden)) {
        return nullptr;
    }
    const auto invalid = []() -> PyObject* {
        if (!PyErr_Occurred()) PyErr_SetString(PyExc_TypeError, "Invalid class table");
        return nullptr;
    };
    try {
        auto table = std::make_unique<Table>();
        Slots& slots = table->slots;
        slots.base = reinterpret_cast<PyTypeObject*>(base);
        if (!gen2_compact::model_slot(names, slots.base, &slots.names) ||
            !gen2_compact::model_slot(extra, slots.base, &slots.extra) ||
            !gen2_compact::model_slot(hidden, slots.base, &slots.hidden) || !PyCallable_Check(named)) return invalid();
        table->named.reset(Py_NewRef(named));
        for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(rows); ++i) {
            PyObject* row = PyTuple_GET_ITEM(rows, i);
            if (!PyTuple_CheckExact(row) || PyTuple_GET_SIZE(row) < 2 || PyTuple_GET_SIZE(row) > 4 ||
                !PyType_Check(PyTuple_GET_ITEM(row, 0)) || !PyTuple_CheckExact(PyTuple_GET_ITEM(row, 1))) return invalid();
            Class entry;
            entry.type.reset(Py_NewRef(PyTuple_GET_ITEM(row, 0)));
            entry.items.reset(Py_NewRef(PyTuple_GET_ITEM(row, 1)));
            entry.model = PyTuple_GET_SIZE(row) == 4;
            entry.record = PyTuple_GET_SIZE(row) == 3;
            const Py_ssize_t count = PyTuple_GET_SIZE(entry.items.get());
            if (entry.model) {
                if (!plain_models(entry.cls(), slots.base) || count < 1 || static_cast<size_t>(count) > kMaxFields)
                    return invalid();
                entry.frozen = PyTuple_GET_ITEM(row, 2) == Py_True;
                PyObject* shape = PyTuple_GET_ITEM(row, 3);
                Owned model;
                if (shape != Py_None && count <= gen2_compact::kMaxSharedNames) {
                    if (!PyType_Check(shape)) return invalid();
                    const Owned empty(PyTuple_New(0));
                    if (!empty) return nullptr;
                    model.reset(PyBaseObject_Type.tp_new(reinterpret_cast<PyTypeObject*>(shape), empty.get(), nullptr));
                    if (!model) return nullptr;
                } else {
                    entry.blank.reset(PyDict_New());
                    if (!entry.blank) return nullptr;
                }
                for (Py_ssize_t k = 0; k < count; ++k) {
                    PyObject* name = PyTuple_GET_ITEM(entry.items.get(), k);
                    if (!PyUnicode_CheckExact(name)) return invalid();
                    if ((model ? PyObject_GenericSetAttr(model.get(), name, Py_None)
                               : PyDict_SetItem(entry.blank.get(), name, Py_None)) < 0) return nullptr;
                }
                if (model) entry.blank.reset(PyObject_GenericGetDict(model.get(), nullptr));
                if (!entry.blank || !PyDict_CheckExact(entry.blank.get()) || PyDict_GET_SIZE(entry.blank.get()) != count)
                    return invalid();
            } else if (entry.record) {
                if (entry.cls()->tp_dictoffset) return invalid();  // nothing but its slots
            } else {
                for (Py_ssize_t k = 0; k < count; ++k) {
                    PyObject* member = PyTuple_GET_ITEM(entry.items.get(), k);
                    if (Py_TYPE(member) != entry.cls()) return invalid();
                    table->members[member] = {static_cast<std::uint32_t>(i), static_cast<std::uint32_t>(k)};
                }
            }
            table->index[entry.cls()] = static_cast<std::uint32_t>(i);
            table->classes.push_back(std::move(entry));
        }
        PyObject* capsule = PyCapsule_New(table.get(), kCapsule, release_table);
        if (capsule) table.release();
        return capsule;
    } catch (...) {
        return PyErr_NoMemory();
    }
}

class Writer {
public:
    explicit Writer(const Table& table) : table_(table) {}

    std::string take(PyObject* root) {
        const std::uint32_t last = visit(root, 0);
        put32(last);
        return std::move(out_);
    }

private:
    void put32(std::uint32_t value) { out_.append(reinterpret_cast<const char*>(&value), sizeof value); }
    void put64(std::uint64_t value) { out_.append(reinterpret_cast<const char*>(&value), sizeof value); }

    std::uint32_t integer(PyObject* value) {
        int overflow = 0;
        const long long number = PyLong_AsLongLongAndOverflow(value, &overflow);
        if (overflow) throw Declined{};
        if (number == -1 && PyErr_Occurred()) throw Failed{};
        const auto [entry, fresh] = integers_.try_emplace(number, next_);
        if (fresh) {
            out_ += static_cast<char>(kInteger);
            put64(static_cast<std::uint64_t>(number));
            ++next_;
        }
        return entry->second;
    }

    std::uint32_t floating(PyObject* value) {
        const std::uint64_t bits = gen2_compact::FloatBits::bits(value);
        const auto [entry, fresh] = floats_.try_emplace(bits, next_);
        if (fresh) {
            out_ += static_cast<char>(kFloat);
            put64(bits);
            ++next_;
        }
        return entry->second;
    }

    std::uint32_t text(PyObject* value) {
        const auto same = objects_.find(value);
        if (same != objects_.end()) return same->second;
        Py_ssize_t size;
        const char* data = PyUnicode_AsUTF8AndSize(value, &size);
        if (!data) {
            PyErr_Clear();
            throw Declined{};
        }
        const auto [entry, fresh] = texts_.try_emplace(std::string_view(data, static_cast<size_t>(size)), next_);
        if (fresh) {
            if (static_cast<size_t>(size) > UINT32_MAX) throw Declined{};
            out_ += static_cast<char>(kText);
            put32(static_cast<std::uint32_t>(size));
            out_.append(data, static_cast<size_t>(size));
            ++next_;
        }
        objects_.emplace(value, entry->second);
        return entry->second;
    }

    // Number the record that was appended to ``out_`` at ``start``. An equal
    // earlier record takes its place if the value can be shared.
    std::uint32_t finish(PyObject* value, const std::string& record, bool shared) {
        if (shared) {
            const auto [entry, fresh] = records_.try_emplace(record, next_);
            if (!fresh) {
                objects_.emplace(value, entry->second);
                return entry->second;
            }
        }
        out_ += record;
        objects_.emplace(value, next_);
        return next_++;
    }

    static void add32(std::string& record, std::uint32_t value) {
        record.append(reinterpret_cast<const char*>(&value), sizeof value);
    }

    std::uint32_t sequence(PyObject* value, int depth) {
        const bool fixed = PyTuple_CheckExact(value);
        std::string record(1, static_cast<char>(fixed ? kTuple : kList));
        const Py_ssize_t count = PySequence_Fast_GET_SIZE(value);
        add32(record, static_cast<std::uint32_t>(count));
        for (Py_ssize_t i = 0; i < count; ++i) add32(record, visit(PySequence_Fast_GET_ITEM(value, i), depth));
        return finish(value, record, fixed);
    }

    std::uint32_t mapping(PyObject* value, int depth) {
        std::string record(1, static_cast<char>(kDict));
        add32(record, static_cast<std::uint32_t>(PyDict_GET_SIZE(value)));
        PyObject *key, *item;
        Py_ssize_t at = 0;
        while (PyDict_Next(value, &at, &key, &item)) {
            if (!PyUnicode_CheckExact(key)) throw Declined{};
            add32(record, visit(key, depth));
            add32(record, visit(item, depth));
        }
        return finish(value, record, false);
    }

    std::uint32_t model(PyObject* value, std::uint32_t index, int depth) {
        const Class& cls = table_.classes[index];
        const Slots& slots = table_.slots;
        PyObject* names = Slots::at(value, slots.names);
        if (Slots::at(value, slots.extra) != Py_None || Slots::at(value, slots.hidden) != Py_None || !names ||
            !PySet_CheckExact(names)) throw Declined{};
        const Owned fields(PyObject_GenericGetDict(value, nullptr));
        if (!fields) throw Failed{};
        const Py_ssize_t count = PyTuple_GET_SIZE(cls.items.get());
        if (!PyDict_CheckExact(fields.get()) || PyDict_GET_SIZE(fields.get()) != count) throw Declined{};
        std::string record(1, static_cast<char>(kModel));
        add32(record, index);
        const std::uint64_t mask = mask_of(cls, names, count);
        record.append(reinterpret_cast<const char*>(&mask), sizeof mask);
        PyObject *key, *item;
        Py_ssize_t at = 0;
        for (Py_ssize_t i = 0; PyDict_Next(fields.get(), &at, &key, &item); ++i) {
            PyObject* name = PyTuple_GET_ITEM(cls.items.get(), i);
            if (key != name && !(PyUnicode_CheckExact(key) && PyUnicode_Compare(key, name) == 0)) throw Declined{};
            add32(record, visit(item, depth));
        }
        return finish(value, record, cls.frozen);
    }

    std::uint64_t mask_of(const Class& cls, PyObject* names, Py_ssize_t count) {
        std::uint64_t mask = 0;
        Py_ssize_t found = 0;
        for (Py_ssize_t i = 0; i < count; ++i) {
            const int present = PySet_Contains(names, PyTuple_GET_ITEM(cls.items.get(), i));
            if (present < 0) throw Failed{};
            if (present) {
                mask |= std::uint64_t{1} << i;
                ++found;
            }
        }
        if (found != PySet_GET_SIZE(names)) throw Declined{};
        return mask;
    }

    std::uint32_t visit(PyObject* value, int depth) {
        PyTypeObject* type = Py_TYPE(value);
        if (type == &PyFloat_Type) return floating(value);
        if (type == &PyUnicode_Type) return text(value);
        if (value == Py_None) return kNone;
        if (value == Py_False) return kFalse;
        if (value == Py_True) return kTrue;
        if (type == &PyLong_Type) return integer(value);
        const auto same = objects_.find(value);
        if (same != objects_.end()) return same->second;
        if (depth >= kMaxDepth) throw Declined{};
        if (type == &PyTuple_Type || type == &PyList_Type) return sequence(value, depth + 1);
        if (type == &PyDict_Type) return mapping(value, depth + 1);
        const auto known = table_.index.find(type);
        if (known == table_.index.end()) throw Declined{};
        if (table_.classes[known->second].model) return model(value, known->second, depth + 1);
        const auto member = table_.members.find(value);
        if (member == table_.members.end()) throw Declined{};
        out_ += static_cast<char>(kMember);
        put32(member->second.first);
        put32(member->second.second);
        objects_.emplace(value, next_);
        return next_++;
    }

    const Table& table_;
    std::string out_;
    std::uint32_t next_ = kFirst;
    std::unordered_map<std::uint64_t, std::uint32_t> floats_;
    std::unordered_map<long long, std::uint32_t> integers_;
    std::unordered_map<std::string_view, std::uint32_t> texts_;  // the caller's graph keeps the bytes
    std::unordered_map<std::string, std::uint32_t> records_;
    std::unordered_map<PyObject*, std::uint32_t> objects_;
};

class Reader {
public:
    Reader(Table& table, const char* data, size_t size) : table_(table), at_(data), end_(data + size) {
        for (PyObject* value : {Py_None, Py_False, Py_True}) values_.emplace_back(Py_NewRef(value));
    }

    PyObject* take() {
        while (static_cast<size_t>(end_ - at_) > sizeof(std::uint32_t)) values_.push_back(next());
        PyObject* root = value(get<std::uint32_t>());
        if (at_ != end_) throw Damaged{};
        return Py_NewRef(root);
    }

private:
    template <class T>
    T get() {
        if (static_cast<size_t>(end_ - at_) < sizeof(T)) throw Damaged{};
        T result;
        std::memcpy(&result, at_, sizeof result);
        at_ += sizeof result;
        return result;
    }

    PyObject* value(std::uint32_t number) const {
        if (number >= values_.size()) throw Damaged{};
        return values_[number].get();
    }

    // References that follow are four bytes each, so a count is bounded by the rest.
    size_t count(size_t each) {
        const size_t result = get<std::uint32_t>();
        if (result * each * sizeof(std::uint32_t) > static_cast<size_t>(end_ - at_)) throw Damaged{};
        return result;
    }

    // A finished graph has no cycle, so the collector never needs to walk it.
    // CPython tracks a dictionary again as soon as it is changed.
    static Owned acyclic(Owned object) {
        PyObject_GC_UnTrack(object.get());
        return object;
    }

    static Owned required(PyObject* object) {
        if (!object) throw Failed{};
        return Owned(object);
    }

    Owned next() {
        switch (get<unsigned char>()) {
            case kFloat: {
                const auto bits = get<std::uint64_t>();
                Owned& known = table_.floats[bits];
                if (!known) {
                    double number;
                    std::memcpy(&number, &bits, sizeof number);
                    known = required(PyFloat_FromDouble(number));
                }
                return Owned(Py_NewRef(known.get()));
            }
            case kInteger: return required(PyLong_FromLongLong(static_cast<long long>(get<std::uint64_t>())));
            case kText: return text();
            case kTuple: {
                const size_t size = count(1);
                Owned made = required(PyTuple_New(static_cast<Py_ssize_t>(size)));
                for (size_t i = 0; i < size; ++i)
                    PyTuple_SET_ITEM(made.get(), static_cast<Py_ssize_t>(i), Py_NewRef(value(get<std::uint32_t>())));
                return size ? acyclic(std::move(made)) : std::move(made);
            }
            case kList: {
                const size_t size = count(1);
                Owned made = required(PyList_New(static_cast<Py_ssize_t>(size)));
                for (size_t i = 0; i < size; ++i)
                    PyList_SET_ITEM(made.get(), static_cast<Py_ssize_t>(i), Py_NewRef(value(get<std::uint32_t>())));
                return made;  // it can change, so it stays an ordinary tracked object
            }
            case kDict: {
                const size_t size = count(2);
                Owned made = required(PyDict_New());
                for (size_t i = 0; i < size; ++i) {
                    PyObject* key = value(get<std::uint32_t>());
                    if (PyDict_SetItem(made.get(), key, value(get<std::uint32_t>())) < 0) throw Failed{};
                }
                return made;
            }
            case kModel: return model();
            case kMember: {
                const auto index = get<std::uint32_t>(), member = get<std::uint32_t>();
                if (index >= table_.classes.size() || table_.classes[index].model ||
                    table_.classes[index].record) throw Damaged{};
                PyObject* members = table_.classes[index].items.get();
                if (member >= static_cast<size_t>(PyTuple_GET_SIZE(members))) throw Damaged{};
                return Owned(Py_NewRef(PyTuple_GET_ITEM(members, member)));
            }
            default: throw Damaged{};
        }
    }

    Owned text() {
        const size_t size = get<std::uint32_t>();
        if (size > static_cast<size_t>(end_ - at_)) throw Damaged{};
        std::string key(at_, size);
        at_ += size;
        Owned& known = table_.texts[std::move(key)];
        if (!known) known = required(PyUnicode_DecodeUTF8(at_ - size, static_cast<Py_ssize_t>(size), nullptr));
        return Owned(Py_NewRef(known.get()));
    }

    Owned model() {
        const auto index = get<std::uint32_t>();
        const auto mask = get<std::uint64_t>();
        if (index >= table_.classes.size() || !table_.classes[index].model) throw Damaged{};
        Class& cls = table_.classes[index];
        const Py_ssize_t size = PyTuple_GET_SIZE(cls.items.get());
        Owned fields = required(PyDict_Copy(cls.blank.get()));
        for (Py_ssize_t i = 0; i < size; ++i) {
            if (PyDict_SetItem(fields.get(), PyTuple_GET_ITEM(cls.items.get(), i), value(get<std::uint32_t>())) < 0)
                throw Failed{};
        }
        fields = acyclic(std::move(fields));
        Owned names = names_of(cls, mask);
        static PyObject* const empty = PyTuple_New(0);
        Owned made = required(PyBaseObject_Type.tp_new(cls.cls(), empty, nullptr));
        if (PyObject_GenericSetDict(made.get(), fields.get(), nullptr) < 0) throw Failed{};
        const Slots& slots = table_.slots;
        Py_XSETREF(Slots::at(made.get(), slots.names), names.release());
        Py_XSETREF(Slots::at(made.get(), slots.extra), Py_NewRef(Py_None));
        Py_XSETREF(Slots::at(made.get(), slots.hidden), Py_NewRef(Py_None));
        return acyclic(std::move(made));
    }

    Owned names_of(Class& cls, std::uint64_t mask) {
        auto known = cls.names.find(mask);
        if (known == cls.names.end()) {
            const Py_ssize_t size = PyTuple_GET_SIZE(cls.items.get());
            if (static_cast<size_t>(size) < kMaxFields && mask >> size) throw Damaged{};
            const Owned names = required(PySet_New(nullptr));
            for (Py_ssize_t i = 0; i < size; ++i) {
                if ((mask >> i & 1) && PySet_Add(names.get(), PyTuple_GET_ITEM(cls.items.get(), i)) < 0) throw Failed{};
            }
            const Owned answer = required(PyObject_CallFunctionObjArgs(table_.named.get(), cls.type.get(), names.get(), nullptr));
            if (!PyTuple_CheckExact(answer.get()) || PyTuple_GET_SIZE(answer.get()) != 2 ||
                !PySet_CheckExact(PyTuple_GET_ITEM(answer.get(), 0))) {
                PyErr_SetString(PyExc_TypeError, "Expected (set, shared) for the field names of a model");
                throw Failed{};
            }
            known = cls.names.emplace(mask, std::make_pair(Owned(Py_NewRef(PyTuple_GET_ITEM(answer.get(), 0))),
                                                           PyTuple_GET_ITEM(answer.get(), 1) == Py_True)).first;
        }
        const auto& [names, shared] = known->second;
        return shared ? Owned(Py_NewRef(names.get())) : required(PySet_New(names.get()));
    }

    Table& table_;
    const char* at_;
    const char* end_;
    std::vector<Owned> values_;
};

// encode_graph(table, root) -> bytes, or None if the graph holds anything else.
inline PyObject* encode_graph(PyObject*, PyObject* args) {
    PyObject *capsule, *root;
    if (!PyArg_ParseTuple(args, "OO", &capsule, &root)) return nullptr;
    const Table* table = table_of(capsule);
    if (!table) return nullptr;
    try {
        const std::string data = Writer(*table).take(root);
        return PyBytes_FromStringAndSize(data.data(), static_cast<Py_ssize_t>(data.size()));
    } catch (const Declined&) {
        Py_RETURN_NONE;
    } catch (const Failed&) {
        return nullptr;
    } catch (...) {
        return PyErr_NoMemory();
    }
}

// decode_graph(table, bytes) -> the graph
inline PyObject* decode_graph(PyObject*, PyObject* args) {
    PyObject* capsule;
    const char* data;
    Py_ssize_t size;
    if (!PyArg_ParseTuple(args, "Oy#", &capsule, &data, &size)) return nullptr;
    Table* table = table_of(capsule);
    if (!table) return nullptr;
    try {
        return Reader(*table, data, static_cast<size_t>(size)).take();
    } catch (const Damaged&) {
        PyErr_SetString(PyExc_ValueError, "Damaged model graph");
        return nullptr;
    } catch (const Failed&) {
        return nullptr;
    } catch (...) {
        return PyErr_NoMemory();
    }
}
}  // namespace gen2_graph
