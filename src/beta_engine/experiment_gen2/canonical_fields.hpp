// Per-call UTF-8 field order and exact JSON string escaping.
#pragma once

#include <Python.h>
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <numeric>
#include <string>
#include <string_view>
#include <vector>

namespace gen2_json {
struct Unsupported {};
using View = std::string_view;

inline View utf8(PyObject* value) {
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

    void clear() {
        fields.clear();
        order.clear();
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
// are written as lowercase Unicode escapes. Valid UTF-8 bytes pass through unchanged.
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

template <class Out>
inline void append_escape(Out& out, unsigned char c, char code) {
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

// Do these eight bytes hold a control byte, a quote or a backslash?
inline bool needs_escape(const char* text) {
    constexpr uint64_t ones = 0x0101010101010101ull, high = 0x8080808080808080ull;
    uint64_t word;
    std::memcpy(&word, text, sizeof(word));
    const uint64_t quote = word ^ (ones * '"'), backslash = word ^ (ones * '\\');
    return (((word - ones * 32) & ~word) | ((quote - ones) & ~quote) | ((backslash - ones) & ~backslash)) & high;
}

template <class Out>
inline void quoted(Out& out, View text) {
    static constexpr auto escapes = short_escapes();
    out += '"';
    size_t start = 0;
    for (size_t i = 0; i < text.size(); ++i) {
        while (text.size() - i > 8 && !needs_escape(text.data() + i)) i += 8;
        // The last eight bytes may overlap what was already checked.
        if (text.size() >= 8 && text.size() - i <= 8 && !needs_escape(text.data() + text.size() - 8)) break;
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
}  // namespace gen2_json
