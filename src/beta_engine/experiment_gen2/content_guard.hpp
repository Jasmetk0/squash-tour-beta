// The complete current content of one graph of ordinary models as plain bytes.
//
// Two graphs give the same bytes only if every class, field, value, item and
// their order are the same: floats count by their bits, each value starts with
// its kind and each sequence with its length. How objects are shared does not
// matter. The bytes have no meaning outside of this process.
#pragma once

#include "graph_codec.hpp"

namespace gen2_guard {
using gen2_graph::Class;
using gen2_graph::Declined;
using gen2_graph::Failed;
using gen2_graph::Owned;
using gen2_graph::Slots;
using gen2_graph::Table;

// The bytes that were written for an object, by its address.
class Written {
public:
    struct Entry {
        PyObject* value = nullptr;
        size_t at = 0, size = 0;
    };
    Written() : entries_(1 << 12) {}

    Entry& of(PyObject* value) {
        if (used_ * 2 >= entries_.size()) grow();
        Entry& entry = find(value);
        if (!entry.value) ++used_;
        return entry;
    }

private:
    Entry& find(PyObject* value) {
        const size_t mask = entries_.size() - 1;
        size_t at = (reinterpret_cast<std::uintptr_t>(value) >> 4) * 0x9e3779b97f4a7c15ULL >> 20 & mask;
        while (entries_[at].value && entries_[at].value != value) at = (at + 1) & mask;
        return entries_[at];
    }
    void grow() {
        std::vector<Entry> old(entries_.size() * 2);
        old.swap(entries_);
        for (const Entry& entry : old) {
            if (entry.value) find(entry.value) = entry;
        }
    }
    std::vector<Entry> entries_;
    size_t used_ = 0;
};

class Content {
public:
    // ``buffer`` keeps its pages between calls, up to a limit. Its content is never read back.
    Content(const Table& table, std::vector<char>& buffer) : table_(table), out_(buffer) {
        if (out_.size() < (1 << 16)) out_.resize(1 << 16);
    }
    ~Content() {
        if (out_.size() > kRetained) std::vector<char>().swap(out_);
    }

    PyObject* take(PyObject* root) {
        visit(root, 0);
        return PyBytes_FromStringAndSize(out_.data(), static_cast<Py_ssize_t>(size_));
    }

private:
    char* room(size_t more) {
        if (size_ + more > out_.size()) out_.resize((size_ + more) * 2);
        char* at = out_.data() + size_;
        size_ += more;
        return at;
    }

    void put(char kind) { *room(1) = kind; }

    template <class T>
    void put(char kind, T value) {
        char* at = room(1 + sizeof value);
        *at = kind;
        std::memcpy(at + 1, &value, sizeof value);
    }

    void text(PyObject* value) {
        Py_ssize_t size;
        const char* data = PyUnicode_AsUTF8AndSize(value, &size);
        if (!data) {
            PyErr_Clear();
            throw Declined{};
        }
        put('s', static_cast<std::uint64_t>(size));
        std::memcpy(room(static_cast<size_t>(size)), data, static_cast<size_t>(size));
    }

    void visit(PyObject* value, int depth) {
        PyTypeObject* type = Py_TYPE(value);
        if (type == &PyFloat_Type) return put('f', gen2_compact::FloatBits::bits(value));
        if (type == &PyUnicode_Type) return text(value);
        if (value == Py_None) return put('n');
        if (value == Py_True) return put('y');
        if (value == Py_False) return put('z');
        if (type == &PyLong_Type) {
            int overflow = 0;
            const long long number = PyLong_AsLongLongAndOverflow(value, &overflow);
            if (overflow) throw Declined{};
            return put('i', number);
        }
        if (depth >= gen2_graph::kMaxDepth) throw Declined{};
        if (Py_REFCNT(value) == 1) return composite(value, type, depth + 1);  // nothing else leads here
        const Written::Entry known = written_.of(value);
        if (known.value) {
            // Its own bytes are complete, or the graph has a cycle.
            if (!known.size) throw Declined{};
            char* at = room(known.size);  // may move the buffer
            std::memcpy(at, out_.data() + known.at, known.size);
            return;
        }
        const size_t start = size_;
        written_.of(value) = {value, start, 0};
        composite(value, type, depth + 1);
        written_.of(value).size = size_ - start;
    }

    void composite(PyObject* value, PyTypeObject* type, int depth) {
        if (type == &PyTuple_Type || type == &PyList_Type) {
            const Py_ssize_t count = PySequence_Fast_GET_SIZE(value);
            put(type == &PyTuple_Type ? 't' : 'l', static_cast<std::uint64_t>(count));
            for (Py_ssize_t i = 0; i < count; ++i) visit(PySequence_Fast_GET_ITEM(value, i), depth);
            return;
        }
        if (type == &PyDict_Type) {
            put('d', static_cast<std::uint64_t>(PyDict_GET_SIZE(value)));
            PyObject *key, *item;
            Py_ssize_t at = 0;
            while (PyDict_Next(value, &at, &key, &item)) {
                visit(key, depth);
                visit(item, depth);
            }
            return;
        }
        const std::uint32_t index = index_of(type);
        const Class& cls = table_.classes[index];
        if (cls.record) {
            put('c', index);
            for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(cls.items.get()); ++i) {
                const Owned item(PyObject_GenericGetAttr(value, PyTuple_GET_ITEM(cls.items.get(), i)));
                if (!item) {
                    if (!PyErr_ExceptionMatches(PyExc_AttributeError)) throw Failed{};
                    PyErr_Clear();
                    throw Declined{};
                }
                visit(item.get(), depth);
            }
            return;
        }
        if (!cls.model) {
            const auto member = table_.members.find(value);
            if (member == table_.members.end()) throw Declined{};
            put('e', index);
            return put('e', member->second.second);
        }
        const Slots& slots = table_.slots;
        PyObject* extra = Slots::at(value, slots.extra);
        PyObject* hidden = Slots::at(value, slots.hidden);
        if ((extra && extra != Py_None) || (hidden && hidden != Py_None)) throw Declined{};
        const Owned fields(PyObject_GenericGetDict(value, nullptr));
        if (!fields) throw Failed{};
        const Py_ssize_t count = PyTuple_GET_SIZE(cls.items.get());
        if (!PyDict_CheckExact(fields.get()) || PyDict_GET_SIZE(fields.get()) != count) throw Declined{};
        put('m', index);
        PyObject *key, *item;
        Py_ssize_t at = 0;
        for (Py_ssize_t i = 0; PyDict_Next(fields.get(), &at, &key, &item); ++i) {
            PyObject* name = PyTuple_GET_ITEM(cls.items.get(), i);
            if (key != name && !(PyUnicode_CheckExact(key) && PyUnicode_Compare(key, name) == 0)) throw Declined{};
            visit(item, depth);
        }
    }

    std::uint32_t index_of(PyTypeObject* type) {
        auto& [last, index] = recent_[reinterpret_cast<std::uintptr_t>(type) >> 5 & 63];
        if (last != type) {
            const auto known = table_.index.find(type);
            if (known == table_.index.end()) throw Declined{};
            last = type;
            index = known->second;
        }
        return index;
    }

    const Table& table_;
    std::pair<PyTypeObject*, std::uint32_t> recent_[64] = {};
    static constexpr size_t kRetained = 4 * 1024 * 1024;
    std::vector<char>& out_;
    size_t size_ = 0;
    Written written_;
};

// content_bytes(table, root) -> bytes, or None if the graph holds anything else.
inline PyObject* content_bytes(PyObject*, PyObject* args) {
    PyObject *capsule, *root;
    if (!PyArg_ParseTuple(args, "OO", &capsule, &root)) return nullptr;
    const Table* table = gen2_graph::table_of(capsule);
    if (!table) return nullptr;
    try {
        // Protected by the GIL. A call from inside another one, which a finalizer
        // could make, takes a buffer of its own.
        static std::vector<char> kept;
        std::vector<char> buffer;
        buffer.swap(kept);
        PyObject* const bytes = Content(*table, buffer).take(root);
        kept.swap(buffer);
        return bytes;
    } catch (const Declined&) {
        Py_RETURN_NONE;
    } catch (const Failed&) {
        return nullptr;
    } catch (...) {
        return PyErr_NoMemory();
    }
}
}  // namespace gen2_guard
