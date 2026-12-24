"""Independent copies of plain JSON review payloads.

``copy.deepcopy`` keeps an identity memo entry for every nested container of a
Preview (about 70,000 per ordinary FAX transition). A review payload is a tree
of exact ``dict``/``list``/scalar JSON values, so its containers can be rebuilt
directly. Any other value, including a subclass, still uses ``deepcopy``.
"""

from copy import deepcopy

_SCALARS = frozenset({str, int, float, bool, type(None)})


def private_json_copy(value):
    """An equal value sharing no mutable container with ``value``."""
    kind = type(value)
    if kind is dict:
        return {
            key: item if type(item) in _SCALARS else private_json_copy(item)
            for key, item in value.items()
        }
    if kind is list:
        return [item if type(item) in _SCALARS else private_json_copy(item) for item in value]
    return value if kind in _SCALARS else deepcopy(value)
