// Text of the models that one encoding has already written, by their address.
//
// Neighbouring events of a match lead to the same model objects: a gameplan that
// did not change, the stamina after one step and before the next. While one
// encoding runs without calling Python, nothing can change or release them, so
// the second text of the same object under the same class plan is a copy of the
// first. Any call into Python forgets everything that is known.
#pragma once

#include <cstddef>
#include <cstdint>
#include <vector>

namespace gen2_json {
class EncodedObjects {
public:
    struct Entry {
        const void* object = nullptr;
        const void* plan = nullptr;
        size_t at = 0, size = 0;
        std::uint64_t round = 0;  // an entry of any other round is empty

        bool is(const void* other, const void* other_plan) const {
            return object == other && plan == other_plan;
        }
    };

    // The text known for this object, or null.
    const Entry* known(const void* object, const void* plan) const {
        if (!used_) return nullptr;
        const Entry& entry = entries_[place(entries_, object, plan)];
        return entry.round == round_ ? &entry : nullptr;
    }

    void remember(const void* object, const void* plan, size_t at, size_t size) {
        if (used_ * 2 >= entries_.size()) grow();
        Entry& entry = entries_[place(entries_, object, plan)];
        if (entry.round != round_) ++used_;
        entry = {object, plan, at, size, round_};
    }

    // Changes with every call of ``forget``: a text begun before it is not complete evidence.
    // No round comes twice, also not after the table was released.
    std::uint64_t round() const { return round_; }

    void forget() {
        used_ = 0;
        ++round_;
        if (entries_.size() > kRetained) std::vector<Entry>().swap(entries_);
    }

private:
    static constexpr size_t kFirst = size_t{1} << 8, kRetained = size_t{1} << 13;

    size_t place(const std::vector<Entry>& entries, const void* object, const void* plan) const {
        const size_t mask = entries.size() - 1;
        const std::uint64_t hash = (reinterpret_cast<std::uintptr_t>(object) >> 4) * 0x9e3779b97f4a7c15ULL;
        size_t at = static_cast<size_t>(hash >> 20) & mask;
        while (entries[at].round == round_ && !entries[at].is(object, plan))
            at = (at + 1) & mask;
        return at;
    }

    void grow() {
        std::vector<Entry> larger(entries_.empty() ? kFirst : entries_.size() * 2);
        for (const Entry& entry : entries_) {
            if (entry.round == round_) larger[place(larger, entry.object, entry.plan)] = entry;
        }
        entries_.swap(larger);
    }

    std::vector<Entry> entries_;
    size_t used_ = 0;
    std::uint64_t round_ = 1;
};
}  // namespace gen2_json
