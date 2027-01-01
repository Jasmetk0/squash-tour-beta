// Optional U laboratory UC1 byte filter. No parsing or normalization of JSON.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#if defined(_WIN32)
#define U_PUBLIC extern "C" __declspec(dllexport)
#else
#define U_PUBLIC extern "C" __attribute__((visibility("default")))
#endif

namespace {
using View = std::string_view;
using Count = std::uint32_t;
constexpr Count limit = 4u << 20;
constexpr Count max_extra = 1 + 255 * 67 + 4 + 255 * 4;

bool alnum_ascii(char c) noexcept {
    return ('a' <= c && c <= 'z') || ('A' <= c && c <= 'Z') || ('0' <= c && c <= '9');
}

bool quoted(char c) noexcept {
    return alnum_ascii(c) || c == '.' || c == '_' || c == ':' || c == '/' || c == '-';
}

bool simple(char c) noexcept {
    return ('a' <= c && c <= 'z') || ('0' <= c && c <= '9')
        || c == '.' || c == '+' || c == '-';
}

// Same bounded leftmost non-overlapping matches as variants._FIELD.
// A failed match resumes at begin+1, including inside the rejected span.
bool match(View raw, Count begin, Count& value, Count& end) noexcept {
    Count i = begin + 1;
    while (i < raw.size() && i - begin <= 63 && (alnum_ascii(raw[i]) || raw[i] == '_')) ++i;
    if (i == begin + 1 || i + 2 >= raw.size() || raw[i] != '"' || raw[i + 1] != ':') return false;
    value = i += 2;
    if (raw[i] == '"') {
        ++i;
        while (i < raw.size() && i - value <= 192 && quoted(raw[i])) ++i;
        if (i >= raw.size() || raw[i] != '"') return false;
        ++i;
    } else {
        while (i < raw.size() && i - value < 128 && simple(raw[i])) ++i;
        if (i == value) return false;
    }
    end = i;
    return i < raw.size() && (raw[i] == ',' || raw[i] == '}' || raw[i] == ']');
}

struct Field {
    View key;
    Count first;
    Count frequency = 0;
    Count index = 255;
    Count channel = 0;
};

struct Hit {
    Field* field;
    Count begin, value, end;
};

using Table = std::map<View, Field>;

void scan(View raw, Table& table, std::vector<Hit>& hits) {
    for (Count i = 0; i < raw.size();) {
        Count value, end;
        if (raw[i] != '"' || !match(raw, i, value, end)) {
            ++i;
            continue;
        }
        const View key = raw.substr(i, value - i);
        Field& item = table.try_emplace(key, Field{key, i}).first->second;
        ++item.frequency;
        hits.push_back({&item, i, value, end});
        i = end;
    }
}

std::vector<Field*> select_fields(Table& table) {
    std::vector<Field*> keys;
    for (auto& pair : table) {
        if (pair.second.frequency > 1) keys.push_back(&pair.second);
    }
    const auto rank = [](const Field* a, const Field* b) {
        return a->frequency == b->frequency ? a->first < b->first : a->frequency > b->frequency;
    };
    if (keys.size() > 255) {
        std::partial_sort(keys.begin(), keys.begin() + 255, keys.end(), rank);
        keys.resize(255);
    }
    std::sort(keys.begin(), keys.end(), [](const Field* a, const Field* b) {
        return std::lexicographical_compare(a->key.rbegin(), a->key.rend(),
                                            b->key.rbegin(), b->key.rend());
    });
    return keys;
}

struct Writer {
    char* data;
    Count offset, capacity;
    bool append(View bytes) noexcept {
        if (bytes.size() > capacity - offset) return false;
        if (!bytes.empty()) std::memcpy(data + offset, bytes.data(), bytes.size());
        offset += static_cast<Count>(bytes.size());
        return true;
    }
    bool byte(Count value) noexcept {
        if (offset >= capacity || value > 255) return false;
        data[offset++] = static_cast<char>(value);
        return true;
    }
    bool record(View bytes) noexcept {
        const auto n = static_cast<Count>(bytes.size());
        return byte(n >> 24) && byte((n >> 16) & 255) && byte((n >> 8) & 255)
            && byte(n & 255) && append(bytes);
    }
};

bool separate(View raw, Writer& out) {
    Table table;
    std::vector<Hit> hits;
    scan(raw, table, hits);
    auto keys = select_fields(table);
    if (keys.empty()) return out.append(raw);
    if (!out.byte(static_cast<Count>(keys.size()))) return false;
    Count channels = 0, hash = 255;
    constexpr View suffix = "_hash\":";
    for (Count i = 0; i < keys.size(); ++i) {
        Field& item = *keys[i];
        item.index = i;
        const View key = item.key;
        if (!out.byte(static_cast<Count>(key.size())) || !out.append(key)) return false;
        if (key.size() >= suffix.size() && key.substr(key.size() - suffix.size()) == suffix) {
            if (hash == 255) hash = channels++;
            item.channel = hash;
        } else {
            item.channel = channels++;
        }
    }

    std::string mask;
    mask.reserve(raw.size());
    std::array<std::string, 255> streams;
    Count start = 0;
    for (const Hit& hit : hits) {
        const Field& item = *hit.field;
        if (item.index == 255) continue;
        mask.append(raw.substr(start, hit.begin - start));
        mask.push_back(static_cast<char>(255));
        mask.push_back(static_cast<char>(item.index));
        auto& stream = streams[item.channel];
        stream.append(raw.substr(hit.value, hit.end - hit.value));
        stream.push_back(0);
        start = hit.end;
    }
    mask.append(raw.substr(start));
    if (!out.record(mask)) return false;
    for (Count i = 0; i < channels; ++i) {
        if (!out.record(streams[i])) return false;
    }
    return true;
}
}  // namespace

U_PUBLIC std::uint32_t u_separate_abi() noexcept { return 0x55530002u; }

// Caller owns disjoint buffers for the duration of this call. Ignore output on -1.
U_PUBLIC int u_separate_v1(const char* data, Count len, char* output, Count capacity) noexcept {
    if (!data || !output || len > limit || capacity > len + max_extra) return -1;
    try {
        Writer writer{output, 0, capacity};
        if (!separate(View(data, len), writer)) return -1;
        return static_cast<int>(writer.offset);
    } catch (...) {
        return -1;
    }
}
