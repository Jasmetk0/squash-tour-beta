// U2 disposable offline laboratory. One borrowed block -> one zlib member.
// See encoder/README.md for the C boundary, ownership and representation rules.
#include <algorithm>
#include <array>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <functional>
#include <map>
#include <new>
#include <string_view>
#include <vector>

#include <zlib.h>

#if defined(_WIN32)
#define U2_EXPORT extern "C" __declspec(dllexport)
#else
#define U2_EXPORT extern "C" __attribute__((visibility("default")))
#endif

namespace {
using Byte = unsigned char;
using View = std::string_view;
using Size = std::size_t;
using Metric = std::uint64_t;
constexpr Size block_limit = 4u << 20;
constexpr Size absent = 255;
enum Status : int { ok, bad_argument, too_large, malformed, zlib_error, allocation, no_space };

struct Timer {
    using Clock = std::chrono::steady_clock;
    Metric* counters;
    Clock::time_point last;

    explicit Timer(Metric* p) : counters(p) {
        if (p) last = Clock::now();
    }

    void mark(Size slot) {
        if (!counters) return;
        const auto now = Clock::now();
        const auto elapsed = std::chrono::duration_cast<std::chrono::nanoseconds>(now - last);
        counters[slot] += static_cast<Metric>(elapsed.count());
        last = now;
    }
};

bool lower_or_digit(char c) noexcept {
    return ('a' <= c && c <= 'z') || ('0' <= c && c <= '9');
}

bool identifier(char c) noexcept {
    return lower_or_digit(c) || ('A' <= c && c <= 'Z') || c == '_';
}

bool quoted(char c) noexcept {
    return identifier(c) || c == '.' || c == ':' || c == '/' || c == '-';
}

bool simple(char c) noexcept {
    return lower_or_digit(c) || c == '.' || c == '+' || c == '-';
}

// Same lexical matches as U variants._FIELD. In particular, do not advance
// beyond a failed opening quote. It could enclose another valid field.
template <class Sink>
bool visit(View raw, Sink&& sink) {
    for (Size pos = 0; pos < raw.size();) {
        const Size begin = raw.find('"', pos);
        if (begin == View::npos) break;
        pos = begin + 1;
        Size i = pos;
        while (i < raw.size() && i - pos < 63 && identifier(raw[i])) ++i;
        if (i == pos || i + 2 >= raw.size() || raw[i] != '"' || raw[i + 1] != ':') continue;
        i += 2;
        const Size value = i;
        if (raw[i] == '"') {
            ++i;
            while (i < raw.size() && i - value <= 192 && quoted(raw[i])) ++i;
            if (i == raw.size() || raw[i] != '"') continue;
            ++i;
        } else {
            while (i < raw.size() && i - value < 128 && simple(raw[i])) ++i;
            if (i == value) continue;
        }
        if (i == raw.size() || (raw[i] != ',' && raw[i] != '}' && raw[i] != ']')) continue;
        if (!sink(begin, raw.substr(begin, value - begin), raw.substr(value, i - value)))
            return false;
        pos = i;
    }
    return true;
}

struct Field {
    View key;
    Size first;
    Size count = 0;
    Size stream_bytes = 0;
    Size index = absent;
    Size channel = absent;

    // One two-byte mask reference and one extra NUL replace every key.
    Size saved() const noexcept { return count * (key.size() - 3); }
};

// The hot cache changes lookup cost only. Even a colliding workload has
// logarithmic fallback and exact byte comparisons. All keys borrow the input.
struct Dictionary {
    std::map<View, Field> fields;
    std::array<Field*, 1024> hot{};

    Field& find(View key, Size begin) {
        auto& slot = hot[std::hash<View>{}(key) % hot.size()];
        if (!slot || slot->key != key)
            slot = &fields.try_emplace(key, Field{key, begin}).first->second;
        return *slot;
    }

    Size scan(View raw) {
        Size total = 0;
        visit(raw, [&](Size start, View key, View value) {
            Field& field = find(key, start);
            ++field.count;
            field.stream_bytes += value.size() + 1;
            ++total;
            return true;
        });
        return total;
    }
};

struct Selection {
    std::array<Field*, absent> keys{};
    Size count = 0;

    static bool better(const Field* a, const Field* b) noexcept {
        if (a->count != b->count) return a->count > b->count;
        return a->first < b->first;
    }

    explicit Selection(Dictionary& table) {
        auto first = keys.begin();
        for (auto& entry : table.fields) {
            Field* field = &entry.second;
            if (field->count < 2) continue;
            if (count == keys.size()) {
                if (!better(field, keys.front())) continue;
                std::pop_heap(first, keys.end(), better);
                --count;
            }
            keys[count++] = field;
            std::push_heap(first, first + count, better);
        }
        std::sort(first, first + count, [](const Field* a, const Field* b) {
            return std::lexicographical_compare(a->key.rbegin(), a->key.rend(),
                                                b->key.rbegin(), b->key.rend());
        });
    }

    bool prune() noexcept {
        Size kept = 0;
        for (Size i = 0; i < count; ++i) {
            Field* field = keys[i];
            field->index = absent;
            if (field->saved() > field->key.size() + 5) keys[kept++] = field;
        }
        const bool changed = kept != count;
        count = kept;
        return changed;
    }
};

struct Slice {
    Byte* next = nullptr;
    Size remaining = 0;

    bool byte(Size x) noexcept {
        if (!remaining || x > 255) return false;
        *next++ = static_cast<Byte>(x);
        --remaining;
        return true;
    }

    bool append(View bytes) noexcept {
        if (bytes.size() > remaining) return false;
        if (!bytes.empty()) std::memcpy(next, bytes.data(), bytes.size());
        next += bytes.size();
        remaining -= bytes.size();
        return true;
    }

    bool reserve(Slice& destination, Size n) noexcept {
        if (!byte(n >> 24) || !byte((n >> 16) & 255) ||
            !byte((n >> 8) & 255) || !byte(n & 255) || n > remaining) return false;
        destination = {next, n};
        next += n;
        remaining -= n;
        return true;
    }
};

// One exact allocation shared by dictionary, mask and all streams. No hit
// list and no concatenation. An empty result means keep this block literal.
Status separate(View raw, Dictionary& table, const Selection& selected,
                std::vector<Byte>& payload) {
    payload.clear();
    if (!selected.count) return ok;
    constexpr View suffix = "_hash\":";
    Size hash = absent, channels = 0;
    std::array<Size, absent> lengths{};
    Size mask_size = raw.size();
    Size total = raw.size() + 1 + 4;  // dictionary count + mask length
    for (Size i = 0; i < selected.count; ++i) {
        Field& f = *selected.keys[i];
        f.index = i;
        const Size length = f.key.size();
        if (length >= suffix.size() && f.key.substr(length - suffix.size()) == suffix) {
            if (hash == absent) hash = channels++;
            f.channel = hash;
        } else {
            f.channel = channels++;
        }
        lengths[f.channel] += f.stream_bytes;
        // Each match excludes its trailing delimiter. All matches are disjoint.
        const Size removed = f.saved() + f.stream_bytes;
        if (removed > mask_size) return malformed;
        mask_size -= removed;
        total = total - f.saved() + 1 + length;
    }
    total += 4 * channels;
    if (total >= raw.size()) return ok;
    payload.resize(total);
    Slice header{payload.data(), total};
    if (!header.byte(selected.count)) return malformed;
    for (Size i = 0; i < selected.count; ++i) {
        const View key = selected.keys[i]->key;
        if (!header.byte(key.size()) || !header.append(key)) return malformed;
    }
    Slice mask;
    if (!header.reserve(mask, mask_size)) return malformed;
    std::array<Slice, absent> streams{};
    for (Size i = 0; i < channels; ++i)
        if (!header.reserve(streams[i], lengths[i])) return malformed;
    if (header.remaining) return malformed;

    Size start = 0;
    const bool success = visit(raw, [&](Size begin, View key, View value) {
        const Field& f = table.find(key, begin);
        if (f.index == absent) return true;
        if (!mask.append(raw.substr(start, begin - start)) || !mask.byte(255) ||
            !mask.byte(f.index)) return false;
        Slice& stream = streams[f.channel];
        start = begin + key.size() + value.size();
        return stream.append(value) && stream.byte(0);
    });
    if (!success || !mask.append(raw.substr(start)) || mask.remaining) return malformed;
    for (Size i = 0; i < channels; ++i)
        if (streams[i].remaining) return malformed;
    return ok;
}

// The first successful attempt writes directly into the caller's buffer.
// Later candidates may displace it only by being strictly smaller.
struct Contest {
    Byte* dst;
    Size capacity;
    Timer& timer;
    Size best = 0;
    std::vector<Byte> trial;

    Status offer(const Byte* src, Size n, unsigned choice) {
        if (best) trial.resize(best);
        Byte* target = best ? trial.data() : dst;
        uLongf compressed = static_cast<uLongf>(best ? best : capacity);
        const int rc = compress2(target, &compressed, src, static_cast<uLong>(n), 6);
        if (timer.counters) ++timer.counters[6];
        if (rc == Z_MEM_ERROR) return allocation;
        if (rc != Z_OK && rc != Z_BUF_ERROR) return zlib_error;
        // A trial larger than the current best may legitimately run out of
        // space. The caller also gets a chance to fit a smaller representation.
        if (rc == Z_OK && (!best || compressed < best)) {
            if (best) std::memcpy(dst, target, static_cast<Size>(compressed));
            best = static_cast<Size>(compressed);
            if (timer.counters) timer.counters[7] = choice;
        }
        timer.mark(3);
        return ok;
    }
};

Status choose(View raw, unsigned strategy, Contest& contest) {
    const auto* literal = reinterpret_cast<const Byte*>(raw.data());
    Dictionary table;
    Timer& timer = contest.timer;
    const bool skip = std::memchr(raw.data(), 0xff, raw.size()) != nullptr;
    const Size fields = skip ? 0 : table.scan(raw);
    if (timer.counters) {
        timer.counters[4] = fields;
        timer.counters[5] = table.fields.size();
    }
    timer.mark(0);
    Selection selected(table);
    timer.mark(1);
    if (!selected.count) return contest.offer(literal, raw.size(), 0);

    if (strategy != 0) {
        const Status status = contest.offer(literal, raw.size(), 0);
        if (status != ok) return status;
    }
    std::vector<Byte> payload;
    const unsigned attempts = strategy == 2 ? 2 : 1;
    for (unsigned choice = 1; choice <= attempts; ++choice) {
        if (choice == 2) {
            const bool changed = selected.prune();
            timer.mark(1);
            if (!changed || !selected.count) break;
        }
        Status status = separate(raw, table, selected, payload);
        if (status != ok) return status;
        timer.mark(2);
        if (payload.empty()) {
            if (!strategy) return contest.offer(literal, raw.size(), 0);
            continue;
        }
        status = contest.offer(payload.data(), payload.size(), choice);
        if (status != ok) return status;
    }
    return ok;
}

int encode(const Byte* src, Size n, Byte* dst, Size cap, Size* used,
           unsigned strategy, Metric* metrics) noexcept {
    if (used) *used = 0;
    if (!src || !dst || !used || strategy > 2) return bad_argument;
    if (n > block_limit) return too_large;
    if (!cap) return no_space;
    try {
        Timer timer(metrics);
        Contest contest{dst, std::min(cap, n + n / 1024 + 32), timer, 0, {}};
        const Status rc = choose(View(reinterpret_cast<const char*>(src), n), strategy, contest);
        if (rc != ok) return rc;
        if (!contest.best) return no_space;
        *used = contest.best;
        return ok;
    } catch (const std::bad_alloc&) {
        return allocation;
    } catch (...) {
        return malformed;
    }
}
}  // namespace

U2_EXPORT std::uint32_t u2_encoder_abi() noexcept { return 0x55324501u; }

U2_EXPORT int u2_encode(const unsigned char* src, std::size_t n,
                        unsigned char* dst, std::size_t cap, std::size_t* used,
                        unsigned strategy) noexcept {
    return encode(src, n, dst, cap, used, strategy, nullptr);
}

U2_EXPORT int u2_encode_profile(const unsigned char* src, std::size_t n,
                                unsigned char* dst, std::size_t cap, std::size_t* used,
                                unsigned strategy, std::uint64_t* counters,
                                std::size_t count) noexcept {
    if (used) *used = 0;
    if (!counters || count != 8) return bad_argument;
    std::fill_n(counters, 8, 0);
    return encode(src, n, dst, cap, used, strategy, counters);
}
