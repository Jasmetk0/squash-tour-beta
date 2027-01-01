// Standalone sanitizer entry point. No instrumented Python or LD_PRELOAD needed.
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <zlib.h>

using U8 = unsigned char;
using Size = std::size_t;
extern "C" int u2_encode(const U8*, Size, U8*, Size, Size*, unsigned) noexcept;
extern "C" int u2_decode(const U8*, Size, U8*, Size) noexcept;
extern "C" int u2_decode_profile(const U8*, Size, U8*, Size, std::uint64_t*, Size) noexcept;
extern "C" unsigned u2_decoder_abi() noexcept;
extern "C" unsigned u2_encoder_abi() noexcept;

namespace {
constexpr Size width = 4U << 20;
constexpr U8 guard = 0x5a;
const U8* bytes(const std::string& s) {
    return reinterpret_cast<const U8*>(s.c_str());
}
void require(bool condition, int line) {
    if (!condition) {
        std::fprintf(stderr, "U2 native check failed at line %d\n", line);
        std::exit(1);
    }
}
#define CHECK(expr) require((expr), __LINE__)

void roundtrip(const std::string& raw) {
    const Size n = raw.size();
    const Size cap = n + (n >> 10) + 32;
    std::vector<U8> packed(cap + 2, guard);
    std::vector<U8> out(n + 2, guard);
    for (unsigned mode = 0; mode < 3; ++mode) {
        Size used = 0;
        CHECK(u2_encode(bytes(raw), n, packed.data() + 1, cap, &used, mode) == 0);
        CHECK(used && used <= cap && packed.front() == guard && packed.back() == guard);
        CHECK(u2_decode(packed.data() + 1, used, out.data() + 1, n) == 0);
        CHECK(out.front() == guard && out.back() == guard);
        CHECK(std::memcmp(out.data() + 1, bytes(raw), n) == 0);
        std::array<std::uint64_t, 4> timings{};
        out[1] = guard;
        CHECK(u2_decode_profile(packed.data() + 1, used, out.data() + 1, n,
                                timings.data(), timings.size()) == 0);
        CHECK(std::memcmp(out.data() + 1, bytes(raw), n) == 0);
        CHECK(u2_decode(packed.data() + 1, used - 1, out.data() + 1, n) == 3);
        CHECK(out.front() == guard && out.back() == guard);
    }
}

std::string record(const std::string& body) {
    std::string header;
    for (int shift = 24; shift >= 0; shift -= 8)
        header.push_back(static_cast<char>((body.size() >> shift) & 255U));
    return header + body;
}

void decode_payload(const std::string& payload, const std::string& raw, int code) {
    uLongf len = compressBound(static_cast<uLong>(payload.size()));
    std::vector<U8> packed(len);
    CHECK(compress2(packed.data(), &len, bytes(payload),
                    static_cast<uLong>(payload.size()), 6) == Z_OK);
    std::vector<U8> out(raw.size() + 2, guard);
    CHECK(u2_decode(packed.data(), len, out.data() + 1, raw.size()) == code);
    CHECK(out.front() == guard && out.back() == guard);
    if (!code) CHECK(std::memcmp(out.data() + 1, bytes(raw), raw.size()) == 0);
}

// Hand-build the transformed bytes, independently of the encoder.
void value_edges(Size length) {
    const std::string key = "\"field\":";
    const std::string value(length, 'v');
    std::string raw, mask, col;
    for (int i = 0; i < 32; ++i) {
        raw += key + value;
        mask.append("\xff\0", 2);
        col += value + '\0';
    }
    const std::string dictionary = std::string("\x01\x08") + key;
    const std::string prefix = dictionary + record(mask);
    const std::string payload = prefix + record(col);
    CHECK(payload.size() + 6 < raw.size());
    decode_payload(payload, raw, length > 194 ? 3 : 0);
    decode_payload(prefix + record(col + "v" + '\0'), raw, 3);
    decode_payload(prefix + record(col.substr(0, col.size() - 1)), raw, 3);
    decode_payload(payload + '\0', raw, 3);
    decode_payload(dictionary + record(mask + '\xff') + record(col), raw, 3);
    mask.back() = '\x01';
    decode_payload(dictionary + record(mask) + record(col), raw, 3);
    decode_payload(dictionary + std::string(4, '\xff'), raw, 3);
    if (length == 1) {
        for (Size i = 0; i < payload.size(); ++i)
            decode_payload(payload.substr(0, i), raw, 3);
    }
}

void bounds() {
    CHECK(u2_decoder_abi() == 0x55324401u && u2_encoder_abi() == 0x55324501u);
    std::vector<U8> dummy(width + 1);
    auto* p = dummy.data();
    U8 out = guard;
    Size used = 1;
    CHECK(u2_encode(nullptr, 0, &out, 1, &used, 0) == 1 && !used);
    CHECK(u2_encode(p, 1, nullptr, 1, &used, 0) == 1);
    CHECK(u2_encode(p, 1, &out, 1, nullptr, 0) == 1);
    CHECK(u2_encode(p, 1, &out, 1, &used, 3) == 1);
    CHECK(u2_encode(p, width + 1, &out, 1, &used, 0) == 2);
    CHECK(u2_encode(p, 1, &out, 0, &used, 0) == 6 && !used && out == guard);
    CHECK(u2_decode(nullptr, 0, &out, 1) == 1);
    CHECK(u2_decode(p, 1, nullptr, 1) == 1);
    CHECK(u2_decode(&out, 1, p, width + 1) == 2);
    CHECK(u2_decode(p, 34, &out, 1) == 2);
    CHECK(u2_decode(p, 0, &out, 1) == 3);
    std::array<std::uint64_t, 4> timings{};
    CHECK(u2_decode_profile(p, 1, &out, 1, nullptr, 4) == 1);
    CHECK(u2_decode_profile(p, 1, &out, 1, timings.data(), 3) == 1);
    CHECK(out == guard);
}
}  // namespace

int main() {
    bounds();
    roundtrip("");
    roundtrip(std::string("a\0b\xff", 4));
    for (Size length : {1U, 194U, 195U}) value_edges(length);
    std::string sample;
    for (int i = 0; i < 300; ++i) {
        sample += "{\"field_" + std::to_string(i) +
                  "\":-0.00,\"a_hash\":\"7\",\"b_hash\":\"c\",\"t\":true}\n";
    }
    sample += sample;
    roundtrip(sample);
    const std::string unit = sample;
    sample.reserve(width);
    while (sample.size() + unit.size() <= width) sample += unit;
    sample.resize(width, '.');
    roundtrip(sample);
    sample.back() = '\xff';
    roundtrip(sample);
    std::puts("U2 C++ checks passed");
}
