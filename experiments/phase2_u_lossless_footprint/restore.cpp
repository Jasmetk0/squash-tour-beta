// U laboratory only. Inputs are immutable Python-owned buffers for one call.
// Python checks dictionary spelling and uniqueness and supplies the channel map.
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>

#if defined(_WIN32)
#define U_PUBLIC extern "C" __declspec(dllexport)
#else
#define U_PUBLIC extern "C" __attribute__((visibility("default")))
#endif

namespace {
using Byte = std::uint8_t;
using Count = std::uint32_t;
constexpr Count block_limit = 1u << 20;
constexpr Count max_keys = 255;

struct Span {
    const Byte* data = nullptr;
    Count left = 0;

    bool take(Count n, Span& result) noexcept {
        if (n > left) return false;
        result = {data, n};
        data += n;
        left -= n;
        return true;
    }

    bool small_record(Span& result) noexcept {
        Span length;
        return take(1, length) && *length.data != 0 && take(*length.data, result);
    }

    bool record(Span& result) noexcept {
        Span length;
        if (!take(4, length)) return false;
        Count n = 0;
        for (Count i = 0; i != 4; ++i) n = (n << 8) | length.data[i];
        return take(n, result);
    }
};

struct Writer {
    Byte* next;
    Count left;

    bool append(const Byte* src, Count n) noexcept {
        if (n > left) return false;
        if (n) std::memcpy(next, src, n);
        next += n;
        left -= n;
        return true;
    }
};

bool value(Span& stream, Writer& out) noexcept {
    if (stream.left == 0) return false;
    const auto* zero = static_cast<const Byte*>(
        std::memchr(stream.data, 0, std::min<Count>(195, stream.left)));
    if (!zero || zero == stream.data) return false;
    const Count n = static_cast<Count>(zero - stream.data);
    if (!out.append(stream.data, n)) return false;
    stream.data += n + 1;
    stream.left -= n + 1;
    return true;
}
}  // namespace

U_PUBLIC std::uint32_t u_restore_abi() noexcept { return 0x55520001u; }

// Caller guarantees actual buffer capacities and disjoint output.
// On any failure ignore all output. No exceptions or allocation across the ABI.
U_PUBLIC int u_restore_v1(const Byte* data, Count len, const Byte* ids, Count id_count,
                          Byte* out, Count size) noexcept {
    if (!data || !out || !len || len >= size || size > block_limit) return 0;
    const Count count = *data;
    if (!count || (id_count && (!ids || id_count != count))) return 0;

    Span input{data + 1, len - 1};
    std::array<Span, max_keys> keys{};
    std::array<Span, max_keys> streams{};
    Count channels = 0;
    for (Count i = 0; i < count; ++i) {
        if (!input.small_record(keys[i])) return 0;
        if (id_count) {
            if (ids[i] > channels) return 0;
            if (ids[i] == channels) ++channels;
        }
    }

    Span mask = input;
    if (id_count) {
        if (!input.record(mask)) return 0;
        for (Count i = 0; i < channels; ++i) {
            if (!input.record(streams[i])) return 0;
        }
        if (input.left) return 0;
    }

    Writer writer{out, size};
    Count first = 0;
    for (Count pos = 0; pos < mask.left; ++pos) {
        if (mask.data[pos] != 255) continue;
        if (pos + 1 == mask.left || !writer.append(mask.data + first, pos - first)) return 0;
        const Count index = mask.data[++pos];
        if (index >= count || !writer.append(keys[index].data, keys[index].left)) return 0;
        if (id_count && !value(streams[ids[index]], writer)) return 0;
        first = pos + 1;
    }
    if (!writer.append(mask.data + first, mask.left - first) || writer.left) return 0;
    for (Count i = 0; i < channels; ++i) {
        if (streams[i].left) return 0;
    }
    return 1;
}
