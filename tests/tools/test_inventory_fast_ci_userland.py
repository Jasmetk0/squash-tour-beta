import os

import pytest

from tools.inventory_fast_ci_userland import elf_sha256, executable_mappings


def test_inventory_uses_file_backed_executable_segments_only():
    rows = [
        "0100-0200 r-xp 0000 08:02 23 /os/libtool with spaces.so",
        "0200-0300 r-xp 0000 08:02 23 /os/libtool with spaces.so",
        "0300-0400 r--p 0000 08:03 25 /other/data",
        "0400-0500 r-xp 0000 00:00 0 [vdso]",
    ]
    assert [(str(path), identity) for path, identity in executable_mappings(rows).items()] == [
        ("/os/libtool with spaces.so", (8, 2, 23))
    ]


@pytest.mark.parametrize("line", [
    "0100-0200 r-xp 0000 08:02 23 /os/lib.so (deleted)",
    "0100-0200 r-xp 0000 08:02 23",
    "0100-0200 r-xp 0000 08:02 23 not-an-absolute-path",
])
def test_inventory_refuses_unstable_mappings(line):
    with pytest.raises(ValueError, match="stable pathname"):
        executable_mappings([line])


def test_inventory_refuses_mapping_identity_conflict():
    with pytest.raises(ValueError, match="identity changed"):
        executable_mappings([
            "0100-0200 r-xp 0000 08:02 23 /os/lib.so",
            "0200-0300 r-xp 0000 08:02 24 /os/lib.so",
        ])


def test_inventory_rejects_replaced_mapped_inode(tmp_path):
    module = tmp_path / "module.so"
    module.write_bytes(b"\x7fELFfake-elf")
    attributes = module.stat()
    identity = os.major(attributes.st_dev), os.minor(attributes.st_dev), attributes.st_ino
    digest = elf_sha256(module, identity)
    assert len(digest) == 64
    replacement = tmp_path / "replacement"
    replacement.write_bytes(b"\x7fELFfake-elf")
    replacement.replace(module)
    with pytest.raises(ValueError, match="identity changed"):
        elf_sha256(module, identity)
