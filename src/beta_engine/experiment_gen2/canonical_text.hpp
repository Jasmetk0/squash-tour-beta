// Output buffer and shortest decimal text of the canonical encoder.
#pragma once

#include <Python.h>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <new>
#include <string>
#include <string_view>

namespace gen2_json {
// Only the few operations the encoder needs, so that every append of a short
// piece is inlined instead of a library call.
class Text {
    char* start_ = nullptr;
    char* end_ = nullptr;
    char* limit_ = nullptr;

    void grow(size_t extra) {
        const size_t used = size();
        size_t wanted = capacity() * 2;
        if (wanted < used + extra) wanted = used + extra;
        char* fresh = static_cast<char*>(std::realloc(start_, wanted));
        if (!fresh) throw std::bad_alloc{};
        start_ = fresh;
        end_ = fresh + used;
        limit_ = fresh + wanted;
    }

    // Keys, digests and numbers are short: two overlapping fixed copies.
    static void copy(char* target, const char* data, size_t count) {
        if (count > 32) std::memcpy(target, data, count);
        else if (count >= 16) overlapping<16>(target, data, count);
        else if (count >= 8) overlapping<8>(target, data, count);
        else for (size_t i = 0; i < count; ++i) target[i] = data[i];
    }

    template <size_t Width>
    static void overlapping(char* target, const char* data, size_t count) {
        char head[Width], tail[Width];
        std::memcpy(head, data, Width);
        std::memcpy(tail, data + count - Width, Width);
        std::memcpy(target, head, Width);
        std::memcpy(target + count - Width, tail, Width);
    }

public:
    Text() = default;
    Text(const Text&) = delete;
    Text& operator=(const Text&) = delete;
    ~Text() { std::free(start_); }

    size_t size() const { return static_cast<size_t>(end_ - start_); }
    size_t capacity() const { return static_cast<size_t>(limit_ - start_); }
    const char* data() const { return start_; }
    void clear() { end_ = start_; }

    void reserve(size_t wanted) {
        if (wanted > capacity()) grow(wanted - size());
    }

    void release() {
        std::free(start_);
        start_ = end_ = limit_ = nullptr;
    }

    // Room for ``extra`` bytes; write there and call ``advance``.
    char* room(size_t extra) {
        if (static_cast<size_t>(limit_ - end_) < extra) grow(extra);
        return end_;
    }
    void advance(size_t written) { end_ += written; }

    Text& append(const char* data, size_t count) {
        copy(room(count), data, count);
        end_ += count;
        return *this;
    }
    Text& operator+=(char c) {
        *room(1) = c;
        ++end_;
        return *this;
    }
    Text& operator+=(const char* text) { return append(text, std::strlen(text)); }
    Text& operator+=(const std::string& text) { return append(text.data(), text.size()); }
};

// Python's repr is the shortest decimal that reads back as the same double,
// nearest to it when several are that short. std::to_chars defines the same
// digits. Below 1e15 in magnitude (and from 1e-4) repr is positional and the
// integer part is exact, so only the ".0" of a whole number has to be added.
// Everything else keeps CPython's own formatter. Returns 0 if not handled,
// otherwise the length written to ``out``, which holds ``kPlainFloat`` bytes.
constexpr size_t kPlainFloat = 42;

inline size_t write_plain_float(char* out, double val) {
#if defined(__cpp_lib_to_chars) && __cpp_lib_to_chars >= 201611L
    const double size = std::fabs(val);
    if (size != 0.0 && !(size >= 1e-4 && size < 1e15)) return 0;
    const auto res = std::to_chars(out, out + kPlainFloat - 2, val, std::chars_format::fixed);
    if (res.ec != std::errc{}) return 0;
    size_t length = static_cast<size_t>(res.ptr - out);
    if (!std::memchr(out, '.', length)) {
        out[length++] = '.';
        out[length++] = '0';
    }
    return length;
#else
    (void)out;
    (void)val;
    return 0;
#endif
}

// A match log repeats most of its numbers. The text is a pure function of the
// 64 bits, so one entry per hash slot holds the bits themselves and their text.
// Protected by the GIL like the rest of this module; 256 KiB for the process.
struct FloatText {
    uint64_t bits;
    char text[23];
    unsigned char length;  // 0: empty
};
static_assert(sizeof(FloatText) == 32, "Unexpected padding");

inline bool append_plain_float(Text& out, double val) {
    constexpr unsigned kSlotBits = 13;
    static FloatText known[size_t{1} << kSlotBits];
    uint64_t bits;
    std::memcpy(&bits, &val, sizeof(bits));
    FloatText& entry = known[(bits * 0x9E3779B97F4A7C15ull) >> (64 - kSlotBits)];
    char* target = out.room(kPlainFloat);
    if (entry.length && entry.bits == bits) {
        std::memcpy(target, entry.text, sizeof(entry.text));
        out.advance(entry.length);
        return true;
    }
    const size_t length = write_plain_float(target, val);
    if (!length) return false;
    if (length <= sizeof(entry.text)) {
        entry.bits = bits;
        std::memcpy(entry.text, target, length);
        entry.length = static_cast<unsigned char>(length);
    }
    out.advance(length);
    return true;
}
}  // namespace gen2_json
