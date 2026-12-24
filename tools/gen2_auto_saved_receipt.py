"""Optional durable receipts for clean native Tour positions, not authority to write."""

import json
import os
import re
import stat
from contextlib import contextmanager
from uuid import uuid4

SCHEMA = "managed-auto-clean-receipt.v1"
IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,128}")
DIGEST = re.compile(r"[0-9a-f]{64}")
FIELDS = {"schema_version", "run_id", "branch_id", "saved_head", "saved_position", "ordinal", "seed"}
MAX_BYTES = 2048


def validate_receipt(value):
    if (type(value) is not dict or set(value) != FIELDS or value["schema_version"] != SCHEMA
            or any(type(value[key]) is not str or not IDENTIFIER.fullmatch(value[key])
                   for key in ("run_id", "branch_id", "saved_head"))
            or type(value["saved_position"]) is not str or not DIGEST.fullmatch(value["saved_position"])
            or type(value["ordinal"]) is not int or value["ordinal"] < 0
            or type(value["seed"]) is not int or not 0 <= value["seed"] <= 2**53 - 1):
        raise ValueError("Invalid clean Saved receipt")
    return value


@contextmanager
def private_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError("Use an existing private receipt directory owned by the operator")
        yield fd
    finally:
        os.close(fd)


def receipt_name(receipt):
    return "saved-" + receipt["saved_position"] + ".json"


def _unique_pairs(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate receipt field")
    return result


def _read(fd, filename):
    fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError("Use an owned, private regular receipt file")
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Receipt exceeds its format limit")
    value = validate_receipt(json.loads(data, object_pairs_hook=_unique_pairs))
    if filename != receipt_name(value):
        raise ValueError("Receipt filename does not match its Saved position")
    return value


def read_receipt(path):
    with private_directory(path.parent) as fd:
        return _read(fd, path.name)


def read_receipt_for_position(path, fingerprint):
    if type(fingerprint) is not str or not DIGEST.fullmatch(fingerprint):
        raise ValueError("Invalid live Saved position")
    with private_directory(path) as fd:
        return _read(fd, "saved-" + fingerprint + ".json")


def publish_receipt(path, position):
    """Atomically append one verified position without overwriting existing evidence."""
    clean = validate_receipt({"schema_version": SCHEMA, **{key: position[key] for key in FIELDS - {"schema_version"}}})
    filename = receipt_name(clean)
    with private_directory(path) as fd:
        temporary = ".receipt-" + uuid4().hex
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write((json.dumps(clean, sort_keys=True, separators=(",", ":")) + "\n").encode())
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temporary, filename, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
            except FileExistsError:
                if _read(fd, filename) != clean:
                    raise ValueError("Existing clean Saved receipt does not match")
        finally:
            os.unlink(temporary, dir_fd=fd)
        os.fsync(fd)
