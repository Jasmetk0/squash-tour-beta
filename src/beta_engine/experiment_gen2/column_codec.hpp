// Lay one canonical JSON text out by columns, and give back exactly that text.
//
// This is only an envelope of a stored text (see ``column_body.py``, which also
// holds the same decoder in Python and describes the layout). Values with the
// same place in the same kind of object stand next to each other, names of
// fields are written once, a longer object or list that already occurred is a
// reference to it, and a SHA-256 text is written once as 32 bytes. Nothing is
// parsed to numbers or characters: every value keeps its bytes.
//
// No Python object is touched, so the GIL is released for the whole work.
#pragma once
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <memory>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

namespace gen2_columns {
struct Declined {};  // not a text this layout can hold; it is stored as before
struct Damaged {};

constexpr std::uint32_t kNone = 0xFFFFFFFFU;
constexpr size_t kRepeat = 48;  // shortest object or list that may be a reference
constexpr size_t kPlaces = 5;   // the first four places of a list, then all others
constexpr int kMaxDepth = 128;
constexpr size_t kMaxText = size_t{1} << 31;
constexpr size_t kDigest = 32;
enum Stream { kShape, kCount, kBack, kHash, kText, kStreams };

inline std::uint64_t mixed(std::uint64_t seed, std::uint64_t value) {
    std::uint64_t h = (seed ^ value) * 0x9E3779B97F4A7C15ULL;
    h ^= h >> 32;
    h *= 0xD6E8FEB86659FD93ULL;
    return h ^ (h >> 29);
}

inline std::uint64_t hashed(std::uint64_t seed, const char* data, size_t size) {
    seed = mixed(seed, size);
    for (; size >= 8; data += 8, size -= 8) {
        std::uint64_t word;
        std::memcpy(&word, data, 8);
        seed = mixed(seed, word);
    }
    std::uint64_t word = 0;
    std::memcpy(&word, data, size);
    return mixed(seed, word);
}

inline void put(std::string& out, std::uint64_t value) {
    for (; value > 127; value >>= 7) out.push_back(static_cast<char>((value & 127) | 128));
    out.push_back(static_cast<char>(value));
}

inline std::uint64_t folded(std::int64_t value) {
    return (static_cast<std::uint64_t>(value) << 1) ^ static_cast<std::uint64_t>(value >> 63);
}

inline int digit(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
}

// ---------------------------------------------------------------- write

struct Column {
    std::string kinds;
    std::array<std::string, kStreams> data;
    std::int64_t back = 0, hash = 0;
    std::array<std::uint32_t, kPlaces> places;
    Column() { places.fill(kNone); }
};

class Encoder {
public:
    Encoder(const char* text, size_t size) : text_(text), end_(text + size) {}

    void run(std::string& hashes, std::string& streams) {
        if (static_cast<size_t>(end_ - text_) > kMaxText) throw Declined{};
        const char* at = text_;
        scan(at, 0);
        if (at != end_) throw Declined{};
        at = text_;
        next_ = 0;
        write(at, column());
        put(streams, order_.size());
        for (const std::uint32_t shape : order_) {
            put(streams, shapes_[shape].names.size());
            for (const auto& name : shapes_[shape].names) streams.append(name).push_back('\n');
        }
        put(streams, columns_.size());
        for (const auto& column : columns_) {
            const std::string& kinds = column->kinds;
            const bool same = kinds.find_first_not_of(kinds[0]) == std::string::npos;
            put(streams, (static_cast<std::uint64_t>(kinds.size()) << 1) | (same ? 1U : 0U));
            if (same) streams.push_back(kinds[0]);
            for (const auto& data : column->data) put(streams, data.size());
        }
        for (const auto& column : columns_) {
            const std::string& kinds = column->kinds;
            if (kinds.find_first_not_of(kinds[0]) != std::string::npos) streams.append(kinds);
        }
        for (const auto& column : columns_) {
            for (const auto& data : column->data) streams.append(data);
        }
        hashes.swap(hashes_);
    }

private:
    struct Node {
        size_t size;
        std::uint64_t hash;
        std::uint32_t next, shape;  // for a list its length
    };
    struct Shape {
        std::vector<std::string_view> names;
        std::uint32_t number = kNone;
        std::vector<std::uint32_t> columns;
    };
    using Digest = std::array<char, kDigest>;
    struct DigestHash {
        size_t operator()(const Digest& value) const {
            std::uint64_t word;
            std::memcpy(&word, value.data(), 8);
            return static_cast<size_t>(word);
        }
    };

    // End of one string, number or constant.
    const char* scalar(const char* at) const {
        if (at == end_) throw Declined{};
        if (*at == '"') {
            for (++at;; ++at) {
                if (at == end_ || static_cast<unsigned char>(*at) < 0x20) throw Declined{};
                if (*at == '"') return at + 1;
                if (*at == '\\' && ++at == end_) throw Declined{};
            }
        }
        const char* start = at;
        while (at != end_ && ((*at >= '0' && *at <= '9') || (*at >= 'a' && *at <= 'z') || (*at >= 'A' && *at <= 'Z') ||
                              *at == '-' || *at == '+' || *at == '.')) ++at;
        if (at == start) throw Declined{};
        return at;
    }

    std::uint64_t scan(const char*& at, int depth) {
        if (at == end_ || depth > kMaxDepth) throw Declined{};
        if (*at != '{' && *at != '[') {
            const char* start = at;
            at = scalar(at);
            return hashed(3, start, static_cast<size_t>(at - start));
        }
        const bool object = *at == '{';
        const char* start = at++;
        const size_t index = nodes_.size();
        nodes_.push_back({0, 0, 0, 0});
        const size_t base = names_.size();
        std::uint64_t hash = object ? 1 : 2, names = 0;
        const char close = object ? '}' : ']';
        if (at != end_ && *at == close) {
            ++at;
        } else {
            for (std::uint32_t count = 1;; ++at, ++count) {
                if (object) {
                    const char* name = at;
                    if (at == end_ || *at != '"') throw Declined{};
                    at = scalar(at);
                    if (at == end_ || *at != ':') throw Declined{};
                    names_.emplace_back(name, static_cast<size_t>(at - name));
                    names = hashed(names, name, static_cast<size_t>(at - name));
                    ++at;
                }
                hash = mixed(hash, scan(at, depth + 1));
                if (at == end_) throw Declined{};
                if (*at == close) {
                    nodes_[index].shape = count;
                    break;
                }
                if (*at != ',') throw Declined{};
            }
            ++at;
        }
        if (object) {
            nodes_[index].shape = shape(names, base);
            hash = mixed(hash, names);
        }
        names_.resize(base);
        nodes_[index].size = static_cast<size_t>(at - start);
        nodes_[index].hash = hash;
        nodes_[index].next = static_cast<std::uint32_t>(nodes_.size());
        return hash;
    }

    std::uint32_t shape(std::uint64_t hash, size_t base) {
        const auto [found, fresh] = known_.try_emplace(hash, static_cast<std::uint32_t>(shapes_.size()));
        const auto first = names_.begin() + static_cast<std::ptrdiff_t>(base);
        if (fresh) {
            shapes_.emplace_back();
            shapes_.back().names.assign(first, names_.end());
            shapes_.back().columns.assign(names_.size() - base, kNone);
        } else if (!std::equal(first, names_.end(), shapes_[found->second].names.begin(), shapes_[found->second].names.end())) {
            throw Declined{};
        }
        return found->second;
    }

    std::uint32_t column() {
        columns_.push_back(std::make_unique<Column>());
        return static_cast<std::uint32_t>(columns_.size() - 1);
    }

    void write(const char*& at, std::uint32_t place) {
        Column& to = *columns_[place];
        if (*at != '{' && *at != '[') {
            const char* start = at;
            at = scalar(at);
            const auto size = static_cast<size_t>(at - start);
            if (size == 2 * kDigest + 2 && *start == '"' && digest(start + 1)) {
                const auto [found, fresh] = seen_hashes_.try_emplace(digest_, static_cast<std::int64_t>(seen_hashes_.size()));
                if (fresh) {
                    to.kinds.push_back('N');
                    hashes_.append(digest_.data(), kDigest);
                } else {
                    to.kinds.push_back('H');
                    const std::int64_t back = static_cast<std::int64_t>(seen_hashes_.size()) - found->second;
                    put(to.data[kHash], folded(back - to.hash));
                    to.hash = back;
                }
                return;
            }
            to.kinds.push_back('V');
            to.data[kText].append(start, size).push_back('\n');
            return;
        }
        const Node node = nodes_[next_];
        const char* start = at;
        const bool repeats = node.size >= kRepeat;
        if (repeats) {
            const auto found = seen_.find(node.hash);
            if (found != seen_.end() && found->second.size == node.size &&
                std::memcmp(found->second.start, start, node.size) == 0) {
                to.kinds.push_back('R');
                const std::int64_t back = written_ - found->second.number;
                put(to.data[kBack], folded(back - to.back));
                to.back = back;
                at += node.size;
                next_ = node.next;
                return;
            }
        }
        ++next_;
        const bool object = *at++ == '{';
        if (object) {
            Shape& shape = shapes_[node.shape];
            if (shape.number == kNone) {
                shape.number = static_cast<std::uint32_t>(order_.size());
                order_.push_back(node.shape);
            }
            to.kinds.push_back('O');
            put(to.data[kShape], shape.number);
            for (size_t i = 0; i < shape.names.size(); ++i) {
                at += shape.names[i].size() + 1;
                if (shape.columns[i] == kNone) shape.columns[i] = column();
                write(at, shape.columns[i]);
                ++at;  // the comma or the end
            }
            if (shape.names.empty()) ++at;
        } else {
            to.kinds.push_back('A');
            put(to.data[kCount], node.shape);
            for (size_t count = 0; count < node.shape; ++count) {
                const size_t i = std::min(count, kPlaces - 1);
                if (to.places[i] == kNone) to.places[i] = column();
                write(at, to.places[i]);
                ++at;  // the comma or the end
            }
            if (!node.shape) ++at;
        }
        if (repeats) seen_[node.hash] = {start, node.size, written_++};
    }

    bool digest(const char* text) {
        for (size_t i = 0; i < kDigest; ++i) {
            const int high = digit(text[2 * i]), low = digit(text[2 * i + 1]);
            if (high < 0 || low < 0) return false;
            digest_[i] = static_cast<char>(high * 16 + low);
        }
        return true;
    }

    struct Seen {
        const char* start;
        size_t size;
        std::int64_t number;
    };

    const char* text_;
    const char* end_;
    std::vector<Node> nodes_;
    std::uint32_t next_ = 0;
    std::vector<std::string_view> names_;
    std::vector<Shape> shapes_;
    std::unordered_map<std::uint64_t, std::uint32_t> known_;
    std::vector<std::uint32_t> order_;
    std::vector<std::unique_ptr<Column>> columns_;
    std::unordered_map<std::uint64_t, Seen> seen_;
    std::int64_t written_ = 0;
    Digest digest_{};
    std::unordered_map<Digest, std::int64_t, DigestHash> seen_hashes_;
    std::string hashes_;
};

// ----------------------------------------------------------------- read

struct Cursor {
    const char* at = nullptr;
    const char* end = nullptr;

    size_t left() const { return static_cast<size_t>(end - at); }
    char byte() {
        if (at == end) throw Damaged{};
        return *at++;
    }
    std::uint64_t number() {
        std::uint64_t value = 0;
        for (int shift = 0; shift < 63; shift += 7) {
            const auto part = static_cast<unsigned char>(byte());
            value |= static_cast<std::uint64_t>(part & 127) << shift;
            if (part < 128) return value;
        }
        throw Damaged{};
    }
    std::int64_t difference() {
        const std::uint64_t value = number();
        return static_cast<std::int64_t>(value >> 1) ^ -static_cast<std::int64_t>(value & 1);
    }
    std::string_view line() {
        const void* found = at == end ? nullptr : std::memchr(at, '\n', left());
        if (!found) throw Damaged{};
        const std::string_view text(at, static_cast<size_t>(static_cast<const char*>(found) - at));
        at = static_cast<const char*>(found) + 1;
        return text;
    }
    Cursor part(std::uint64_t size) {
        if (size > left()) throw Damaged{};
        const Cursor taken{at, at + size};
        at += size;
        return taken;
    }
};

class Decoder {
public:
    Decoder(std::string_view hashes, std::string_view streams, char* out, size_t size)
        : hashes_(hashes), in_{streams.data(), streams.data() + streams.size()}, begin_(out), out_(out), end_(out + size) {}

    void run() {
        if (hashes_.size() % kDigest) throw Damaged{};
        // Grown while reading, so a damaged count cannot reserve memory. A kind of object has a
        // name (one may have none) and a column a value, so each also takes some bytes here.
        bool nameless = false;
        for (std::uint64_t left = in_.number(); left; --left) {
            shapes_.emplace_back();
            Shape& shape = shapes_.back();
            std::uint64_t names = in_.number();
            if (!names && std::exchange(nameless, true)) throw Damaged{};
            for (; names; --names) shape.names.push_back(in_.line());
            shape.columns.assign(shape.names.size(), kNone);
        }
        std::vector<std::array<std::uint64_t, kStreams>> sizes;
        for (std::uint64_t left = in_.number(); left; --left) {
            const std::uint64_t head = in_.number();
            if (!(head >> 1)) throw Damaged{};
            columns_.emplace_back();
            columns_.back().count = head >> 1;
            columns_.back().same = head & 1;
            if (head & 1) columns_.back().kind = in_.byte();
            sizes.emplace_back();
            for (auto& size : sizes.back()) size = in_.number();
        }
        for (Column& column : columns_) {
            if (!column.same) column.kinds = in_.part(column.count);
        }
        for (size_t i = 0; i < columns_.size(); ++i) {
            for (size_t j = 0; j < kStreams; ++j) columns_[i].data[j] = in_.part(sizes[i][j]);
        }
        read(column(), 0);
        if (in_.left() || out_ != end_ || used_ != columns_.size() || fresh_ != hashes_.size() / kDigest) throw Damaged{};
        for (const Column& column : columns_) {
            if (column.count) throw Damaged{};
            for (const Cursor& data : column.data) {
                if (data.left()) throw Damaged{};
            }
        }
    }

private:
    struct Column {
        std::uint64_t count = 0;
        bool same = false;
        char kind = 0;
        Cursor kinds;
        std::array<Cursor, kStreams> data;
        std::int64_t back = 0, hash = 0;
        std::array<std::uint32_t, kPlaces> places;
        Column() { places.fill(kNone); }
    };
    struct Shape {
        std::vector<std::string_view> names;
        std::vector<std::uint32_t> columns;
    };

    std::uint32_t column() {
        if (used_ == columns_.size()) throw Damaged{};
        return static_cast<std::uint32_t>(used_++);
    }

    void give(const char* data, size_t size) {
        if (size > static_cast<size_t>(end_ - out_)) throw Damaged{};
        std::memcpy(out_, data, size);
        out_ += size;
    }
    void give(char c) {
        if (out_ == end_) throw Damaged{};
        *out_++ = c;
    }

    // Number of an earlier thing, counted back from the newest one.
    static size_t earlier(std::int64_t& last, std::int64_t change, size_t known) {
        const std::uint64_t back = static_cast<std::uint64_t>(last) + static_cast<std::uint64_t>(change);
        if (back == 0 || back > known) throw Damaged{};
        last = static_cast<std::int64_t>(back);
        return known - static_cast<size_t>(back);
    }

    void read(std::uint32_t place, int depth) {
        Column& from = columns_[place];  // never resized while reading
        if (!from.count || depth > kMaxDepth) throw Damaged{};
        --from.count;
        const char kind = from.same ? from.kind : from.kinds.byte();
        const char* start = out_;
        switch (kind) {
            case 'V': {
                const std::string_view text = from.data[kText].line();
                give(text.data(), text.size());
                return;
            }
            case 'N':
                if (fresh_ == hashes_.size() / kDigest) throw Damaged{};
                digest(fresh_++);
                return;
            case 'H':
                digest(earlier(from.hash, from.data[kHash].difference(), fresh_));
                return;
            case 'R': {
                const auto [at, size] = written_[earlier(from.back, from.data[kBack].difference(), written_.size())];
                give(begin_ + at, size);  // complete before this place, so never overlapping
                return;
            }
            case 'O': {
                const std::uint64_t number = from.data[kShape].number();
                if (number >= shapes_.size()) throw Damaged{};
                Shape& shape = shapes_[static_cast<size_t>(number)];
                give('{');
                for (size_t i = 0; i < shape.names.size(); ++i) {
                    if (i) give(',');
                    give(shape.names[i].data(), shape.names[i].size());
                    give(':');
                    if (shape.columns[i] == kNone) shape.columns[i] = column();
                    read(shape.columns[i], depth + 1);
                }
                give('}');
                break;
            }
            case 'A': {
                const std::uint64_t count = from.data[kCount].number();
                give('[');
                for (std::uint64_t i = 0; i < count; ++i) {
                    if (i) give(',');
                    std::uint32_t& next = from.places[static_cast<size_t>(std::min<std::uint64_t>(i, kPlaces - 1))];
                    if (next == kNone) next = column();
                    read(next, depth + 1);
                }
                give(']');
                break;
            }
            default: throw Damaged{};
        }
        const auto size = static_cast<size_t>(out_ - start);
        if (size >= kRepeat) written_.emplace_back(static_cast<size_t>(start - begin_), size);
    }

    void digest(size_t number) {
        static constexpr char kDigits[] = "0123456789abcdef";
        const char* data = hashes_.data() + number * kDigest;
        char text[2 * kDigest + 2];
        text[0] = text[2 * kDigest + 1] = '"';
        for (size_t i = 0; i < kDigest; ++i) {
            const auto value = static_cast<unsigned char>(data[i]);
            text[2 * i + 1] = kDigits[value >> 4];
            text[2 * i + 2] = kDigits[value & 15];
        }
        give(text, sizeof(text));
    }

    std::string_view hashes_;
    Cursor in_;
    char* begin_;
    char* out_;
    char* end_;
    std::vector<Shape> shapes_;
    std::vector<Column> columns_;
    size_t used_ = 0, fresh_ = 0;
    std::vector<std::pair<size_t, size_t>> written_;
};

enum class Outcome { kDone, kRefused, kMemory };

// columns_encode(text) -> (hashes, streams), or None for a text that keeps its ordinary body.
// The result was already decoded again and gave exactly the same bytes.
inline PyObject* columns_encode(PyObject*, PyObject* argument) {
    char* text;
    Py_ssize_t size;
    if (!PyBytes_CheckExact(argument)) {
        PyErr_SetString(PyExc_TypeError, "Expected bytes");
        return nullptr;
    }
    if (PyBytes_AsStringAndSize(argument, &text, &size) < 0) return nullptr;
    std::string hashes, streams;
    Outcome outcome = Outcome::kDone;
    Py_BEGIN_ALLOW_THREADS
    try {
        const auto length = static_cast<size_t>(size);
        Encoder(text, length).run(hashes, streams);
        const std::unique_ptr<char[]> again(new char[length]);
        Decoder(hashes, streams, again.get(), length).run();
        if (std::memcmp(again.get(), text, length) != 0) outcome = Outcome::kRefused;
    } catch (const Declined&) {
        outcome = Outcome::kRefused;
    } catch (const Damaged&) {
        outcome = Outcome::kRefused;
    } catch (...) {
        outcome = Outcome::kMemory;
    }
    Py_END_ALLOW_THREADS
    if (outcome == Outcome::kMemory) return PyErr_NoMemory();
    if (outcome == Outcome::kRefused) Py_RETURN_NONE;
    return Py_BuildValue("(y#y#)", hashes.data(), static_cast<Py_ssize_t>(hashes.size()),
                         streams.data(), static_cast<Py_ssize_t>(streams.size()));
}

// columns_decode(hashes, streams, size) -> the text
inline PyObject* columns_decode(PyObject*, PyObject* args) {
    PyObject *hashes, *streams;  // immutable, so they stay valid without the GIL
    Py_ssize_t size;
    if (!PyArg_ParseTuple(args, "SSn", &hashes, &streams, &size)) return nullptr;
    if (size < 0 || static_cast<size_t>(size) > kMaxText) {
        PyErr_SetString(PyExc_ValueError, "Damaged columns");
        return nullptr;
    }
    PyObject* result = PyBytes_FromStringAndSize(nullptr, size);
    if (!result) return nullptr;
    char* out = PyBytes_AS_STRING(result);
    const std::string_view first(PyBytes_AS_STRING(hashes), static_cast<size_t>(PyBytes_GET_SIZE(hashes)));
    const std::string_view second(PyBytes_AS_STRING(streams), static_cast<size_t>(PyBytes_GET_SIZE(streams)));
    Outcome outcome = Outcome::kDone;
    Py_BEGIN_ALLOW_THREADS
    try {
        Decoder(first, second, out, static_cast<size_t>(size)).run();
    } catch (const Damaged&) {
        outcome = Outcome::kRefused;
    } catch (...) {
        outcome = Outcome::kMemory;
    }
    Py_END_ALLOW_THREADS
    if (outcome == Outcome::kDone) return result;
    Py_DECREF(result);
    if (outcome == Outcome::kMemory) return PyErr_NoMemory();
    PyErr_SetString(PyExc_ValueError, "Damaged columns");
    return nullptr;
}
}  // namespace gen2_columns
