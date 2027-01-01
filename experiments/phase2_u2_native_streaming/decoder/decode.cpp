// Private U2 laboratory. One complete UC4 zlib member per call.
// The frame reader owns the outer size, digest and stock-envelope checks.
#include <algorithm>
#include <array>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <memory>
#include <new>
#include <zlib.h>

#if defined(_WIN32)
#define U2_API extern "C" __declspec(dllexport)
#else
#define U2_API extern "C" __attribute__((visibility("default")))
#endif

namespace {
using Octet = unsigned char;
using Size = std::size_t;
constexpr Size block_limit = 4U << 20;
constexpr Size key_limit = 255;
static_assert(std::numeric_limits<uInt>::max() >= block_limit + 4128,
              "UC4 requires zlib counters wide enough for a full block");

enum Status : int {
    ok = 0, argument = 1, limit = 2, malformed = 3, zlib_failure = 4, allocation = 5
};

// Discard the old slab before growing. No pointer into caller memory is retained.
struct Scratch {
    std::unique_ptr<Octet[]> slab;
    Size capacity = 0;

    Octet* reserve(Size len) noexcept {
        if (len > capacity) {
            slab.reset();
            slab.reset(new (std::nothrow) Octet[len]);
            capacity = slab ? len : 0;
        }
        return slab.get();
    }
};

// Profile time is diagnostic only. The ordinary entry point never reads a clock.
struct Timings {
    using Clock = std::chrono::steady_clock;
    std::uint64_t* ns;
    Clock::time_point previous{};

    explicit Timings(std::uint64_t* counters) noexcept : ns(counters) {
        if (ns) previous = Clock::now();
    }

    void mark(Size phase) noexcept {
        if (!ns) return;
        const auto now = Clock::now();
        const auto elapsed =
            std::chrono::duration_cast<std::chrono::nanoseconds>(now - previous);
        ns[phase] = static_cast<std::uint64_t>(elapsed.count());
        previous = now;
    }
};

struct Slice {
    const Octet* data = nullptr;
    Size size = 0;

    bool take(Size n, Slice& result) noexcept {
        if (n > size) return false;
        result = {data, n};
        data += n;
        size -= n;
        return true;
    }

    bool record(Slice& result) noexcept {
        Slice p;
        if (!take(4, p)) return false;
        std::uint32_t n = 0;
        for (Size i = 0; i < 4; ++i) n = (n << 8) | p.data[i];
        return take(n, result);
    }

    bool next_value(Slice& value) noexcept {
        if (!size) return false;
        const auto* stop = static_cast<const Octet*>(
            std::memchr(data, 0, std::min<Size>(195, size)));
        if (!stop || stop == data) return false;
        const Size n = static_cast<Size>(stop - data);
        value = {data, n};
        data += n + 1;
        size -= n + 1;
        return true;
    }
};

struct Output {
    Octet* next;
    Size space;
    bool append(Slice bytes) noexcept {
        if (bytes.size > space) return false;
        if (bytes.size) std::memcpy(next, bytes.data, bytes.size);
        next += bytes.size;
        space -= bytes.size;
        return true;
    }
};

bool field_key(Slice key) noexcept {
    if (key.size < 4 || key.size > 66 || key.data[0] != '"' ||
        key.data[key.size - 2] != '"' || key.data[key.size - 1] != ':') return false;
    for (Size i = 1; i < key.size - 2; ++i) {
        const Octet c = key.data[i];
        if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
              (c >= '0' && c <= '9') || c == '_')) return false;
    }
    return true;
}

// The dictionary and all column cursors borrow the same bounded inflate slab.
bool restore(Slice input, Output out, Timings& timings) noexcept {
    Slice count;
    if (!input.take(1, count) || !*count.data) return false;
    const Size fields = *count.data;
    std::array<Slice, key_limit> keys{};
    std::array<Slice, key_limit> streams{};
    std::array<Size, key_limit> ids{};
    Size channels = 0;
    Size hash_channel = key_limit;
    constexpr char suffix[] = "_hash\":";
    constexpr Size suffix_size = sizeof(suffix) - 1;
    for (Size i = 0; i < fields; ++i) {
        Slice length;
        auto& key = keys[i];
        if (!input.take(1, length) || !input.take(*length.data, key) ||
            !field_key(key)) return false;
        for (Size j = 0; j < i; ++j) {
            if (keys[j].size == key.size &&
                std::memcmp(keys[j].data, key.data, key.size) == 0) return false;
        }
        if (key.size >= suffix_size &&
            std::memcmp(key.data + (key.size - suffix_size), suffix, suffix_size) == 0) {
            if (hash_channel == key_limit) hash_channel = channels++;
            ids[i] = hash_channel;
        } else {
            ids[i] = channels++;
        }
    }
    Slice mask;
    if (!input.record(mask)) return false;
    for (Size i = 0; i < channels; ++i) {
        if (!input.record(streams[i])) return false;
    }
    if (input.size) return false;
    timings.mark(2);

    Size start = 0;
    for (Size i = 0; i < mask.size; ++i) {
        if (mask.data[i] != 255) continue;
        if (i + 1 == mask.size || !out.append({mask.data + start, i - start}))
            return false;
        const Size index = mask.data[++i];
        Slice value;
        if (index >= fields || !streams[ids[index]].next_value(value) ||
            !out.append(keys[index]) || !out.append(value)) return false;
        start = i + 1;
    }
    if (!out.append({mask.data + start, mask.size - start}) || out.space) return false;
    for (Size i = 0; i < channels; ++i) {
        if (streams[i].size) return false;
    }
    return true;
}

Status inflate_one(const Octet* src, Size n, Octet* slab, Size expected,
                   Size& produced) noexcept {
    z_stream z{};
    const int init = inflateInit(&z);
    if (init != Z_OK) return init == Z_MEM_ERROR ? allocation : zlib_failure;
    z.next_in = const_cast<Octet*>(src);  // Legacy zlib type. Input stays immutable.
    z.avail_in = static_cast<uInt>(n);
    z.next_out = slab;
    z.avail_out = static_cast<uInt>(expected + 1);
    const int rc = inflate(&z, Z_FINISH);
    const bool exhausted = z.avail_in == 0;
    produced = expected + 1 - z.avail_out;
    if (inflateEnd(&z) != Z_OK) return zlib_failure;
    if (rc == Z_MEM_ERROR) return allocation;
    if (rc == Z_STREAM_ERROR || rc == Z_VERSION_ERROR) return zlib_failure;
    if (rc != Z_STREAM_END || !exhausted || produced > expected) return malformed;
    return ok;
}

int decode_member(const Octet* src, Size n, Octet* dst, Size expected,
                  std::uint64_t* counters) noexcept {
    if (!src || (!dst && expected)) return argument;
    if (expected > block_limit || n > expected + (expected >> 10) + 32) return limit;
    if (n == 0) return malformed;

    Timings timings(counters);
    thread_local Scratch scratch;
    Octet* slab = scratch.reserve(expected + 1);
    if (!slab) return allocation;
    timings.mark(0);
    Size produced = 0;
    const Status code = inflate_one(src, n, slab, expected, produced);
    if (code != ok) return code;
    timings.mark(1);
    if (produced == expected) {
        if (expected) std::memcpy(dst, slab, expected);
    } else if (!restore({slab, produced}, {dst, expected}, timings)) {
        return malformed;
    }
    timings.mark(3);
    return ok;
}
}  // namespace

U2_API unsigned u2_decoder_abi() noexcept { return 0x55324401u; }
U2_API const char* u2_zlib_runtime() noexcept { return zlibVersion(); }
U2_API const char* u2_zlib_build() noexcept { return ZLIB_VERSION; }

// Caller guarantees actual readable and writable lengths, with disjoint buffers.
// Discard all output on any nonzero return.
U2_API int u2_decode(const Octet* src, Size n, Octet* dst, Size expected) noexcept {
    return decode_member(src, n, dst, expected, nullptr);
}

// Four uint64 nanosecond deltas. Only meaningful on success.
U2_API int u2_decode_profile(const Octet* src, Size n, Octet* dst, Size expected,
                             std::uint64_t* counters, Size count) noexcept {
    if (!counters || count != 4) return argument;
    std::fill_n(counters, 4, std::uint64_t{0});
    return decode_member(src, n, dst, expected, counters);
}
