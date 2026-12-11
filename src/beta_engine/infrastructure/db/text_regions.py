"""Compare and hash regions of large ``str`` values piece by piece.

Pure helpers with exactly the results of the one-shot expressions they
replace. A Saved history text is ~100 MB. Slicing a whole region of it copies
the characters into a freshly allocated object (new pages) and then reads them
again; for the cold W16 lineage that is ~10 GB of copies per pass. Pieces of
``PIECE_CHARACTERS`` stay in the CPU cache and reuse the allocator's memory,
so the same comparison or digest costs about a third of the memory traffic.

* ``regions_equal`` equals ``text[a:a + n] == other[b:b + n]`` for in-range
  regions: two strings are equal iff every pair of aligned pieces is equal.
* ``sha256_update_text`` performs ``digest.update(text[a:b].encode("utf-8"))``:
  UTF-8 encodes every code point independently and ``str`` slices split only
  between code points, so the concatenated piece encodings are the bytes of the
  whole encoding; a text that cannot be encoded raises the same
  ``UnicodeEncodeError`` type.
"""

PIECE_CHARACTERS = 256 * 1024


def regions_equal(text, other, starts, length):
    """``text[start:start + length] == other[other_start:other_start + length]``.

    Both regions must lie inside their strings (callers check the bounds).
    """
    start, other_start = starts
    if length <= PIECE_CHARACTERS:
        return text.startswith(other[other_start:other_start + length], start)
    for offset in range(0, length, PIECE_CHARACTERS):
        size = min(PIECE_CHARACTERS, length - offset)
        if not text.startswith(other[other_start + offset:other_start + offset + size], start + offset):
            return False
    return True


def sha256_update_text(digest, text, start, end):
    """``digest.update(text[start:end].encode("utf-8"))``, piece by piece."""
    for offset in range(start, end, PIECE_CHARACTERS):
        digest.update(text[offset:min(offset + PIECE_CHARACTERS, end)].encode("utf-8"))
