"""Read-only, private My Drive metadata collector for phase8_budget.plan.

Inject Drive and exact approved IDs in a trusted launcher under its project
lease. No media, names, account identities or unscoped searches. The returned
inventory contains private IDs and must never be logged or sent to GitHub.
Use only approved scopes. Do not widen consent to work around omissions.

An API listing alone cannot certify project coverage. In particular older
revisions can be omitted even after pagination. The launcher must reconcile
with its independent ledger before attesting 'versions', project boundaries,
detached trash, incomplete transfers and the other budget.SCOPES. Unknown
evidence blocks writes. See the Files, About and Revisions API reference.
https://developers.google.com/workspace/drive/api/reference/rest/v3/revisions/list
"""
from __future__ import annotations

from contextvars import ContextVar
from urllib.parse import urlencode

from tools import phase8_budget as budget
from tools.phase7_reference import _identifier
from tools.phase8_drive import _FOLDER, _json, _number

_OBSERVATION = ContextVar("phase8_inventory_observation", default=None)
_FILES = "/drive/v3/files"
_FIELDS = ("id,parents,ownedByMe,shared,trashed,driveId,mimeType,permissions(type,role),"
           "version,headRevisionId,size,quotaBytesUsed,sha256Checksum")


class Snapshot(dict):
    """Ephemeral provenance. JSON round-trips are useful only for dry runs."""

    def __init__(self, source, direct_ids, report):
        super().__init__(report)
        self._observation = _OBSERVATION.get()
        self.source = source
        self.folder = source.folder_id
        self.direct_ids = frozenset(direct_ids)

    @classmethod
    def observe(cls, source, inventory):
        """Require a new sample within this exact call under the project lock."""
        marker = object()
        token = _OBSERVATION.set(marker)
        try:
            sample = inventory()
        finally:
            _OBSERVATION.reset(token)
        if not isinstance(sample, cls) or sample._observation is not marker:
            raise PermissionError("Expected a fresh inventory")
        sample.verify(source)
        return sample

    def verify(self, source):
        if self.source is not source or self.folder != source.folder_id:
            raise PermissionError("Mismatched inventory source")


def _pages(drive, path, key, fields, **params):
    params.update(pageSize=100, fields=fields)
    seen = set()
    for _ in range(10_000):
        page = _json(drive._read(path + "?" + urlencode(params), 1024 * 1024))
        if key == "files" and page.get("incompleteSearch") is not False:
            raise ValueError("Incomplete Drive search")
        rows = page.get(key)
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError("Incomplete Drive page")
        yield from rows
        if "nextPageToken" not in page:
            return
        token = page["nextPageToken"]
        if not isinstance(token, str) or not 1 <= len(token) <= 4096 or token in seen:
            raise ValueError("Invalid Drive pagination")
        seen.add(token)
        params["pageToken"] = token
    raise ValueError("Excessive Drive pagination")


def _stat(drive, file_id):
    return _json(drive._read(_FILES + "/" + _identifier(file_id) + "?fields=" + _FIELDS))


def _private(item, file_id, parent):
    if (item.get("id") != file_id or "driveId" in item or item.get("ownedByMe") is not True
            or item.get("shared") is not False or type(item.get("trashed")) is not bool
            or item.get("permissions") != [{"type": "user", "role": "owner"}]
            or (parent is not None and item.get("parents") != [parent])):
        raise PermissionError("Unverified project item")
    _number(item.get("version"))


def _previous(drive, item, size):
    head = _identifier(item.get("headRevisionId"))
    seen = set()
    total = 0
    path = _FILES + "/" + item["id"] + "/revisions"
    for row in _pages(drive, path, "revisions", "nextPageToken,revisions(id,size)"):
        revision = _identifier(row.get("id"))
        if revision in seen:
            raise ValueError("Duplicate revision")
        seen.add(revision)
        amount = _number(row.get("size"))
        if revision != head:
            total += amount
        elif amount != size:
            raise ValueError("Revision size mismatch")
    if head not in seen:
        raise ValueError("Missing head revision")
    return total


def _document_bytes(item, documents):
    # A launcher may supply independently reconciled history, never infer it
    # from a missing field or from the current revision size alone.
    row = documents.get(item["id"])
    if (item.get("mimeType") != "application/vnd.google-apps.document" or not isinstance(row, dict)
            or set(row) != {"version", "size", "previous_bytes"}
            or _number(item["version"]) != row["version"]
            or _number(item.get("size")) != row["size"]):
        raise ValueError("Unverified native file history or shortcut")
    return budget._amount(row["size"]), budget._amount(row["previous_bytes"])


def _record(drive, item, kind, documents):
    mime = item.get("mimeType")
    if not isinstance(mime, str) or not mime:
        raise ValueError("Unknown file type")
    if mime == _FOLDER:
        # Folders have no content size. Preserve any nonzero provider charge.
        charge = _number(item.get("quotaBytesUsed"))
        if not charge:
            return None
        size = previous = 0
    else:
        if mime.startswith("application/vnd.google-apps."):
            size, previous = _document_bytes(item, documents)
        else:
            size = _number(item.get("size"))
            previous = _previous(drive, item, size)
        charge = _number(item.get("quotaBytesUsed"))
    row = dict(id=item["id"], kind="trash" if item["trashed"] else kind,
               size=size, previous_bytes=previous, charged_bytes=charge)
    if "sha256Checksum" in item:
        row["sha256"] = item["sha256Checksum"]
    return row


def _mapping(mapping):
    if not isinstance(mapping, dict):
        raise ValueError("Expected project ID to category mapping")
    for item, kind in mapping.items():
        if (_identifier(item) == "root" or not isinstance(kind, str)
                or kind not in budget.KINDS):
            raise ValueError("Invalid project scope")
    return mapping


def _scan(drive, roots, detached, kinds, documents):
    pending = [(_stat(drive, key), key, None, kind) for key, kind in {**roots, **detached}.items()]
    seen = set()
    files = []
    direct = set()
    while pending:
        item, key, parent, inherited = pending.pop()
        if key == "root" or key in seen:
            raise ValueError("Unscoped search, overlapping roots or cycle")
        seen.add(key)
        _private(item, key, parent)
        if (parent == drive.folder_id and not item["trashed"]
                and item.get("mimeType") == "application/octet-stream"):
            direct.add(key)
        kind = kinds.get(key, inherited)
        folder = item.get("mimeType") == _FOLDER
        if key in roots and (not folder or item["trashed"]):
            raise ValueError("Expected an active project root")
        if folder:
            fields = f"nextPageToken,incompleteSearch,files({_FIELDS})"
            for child in _pages(drive, _FILES, "files", fields, q=f"'{key}' in parents",
                                spaces="drive", corpora="user"):
                pending.append((child, _identifier(child.get("id")), key, kind))
        row = _record(drive, item, kind, documents)
        if _stat(drive, key) != item:
            raise ValueError("Project changed during inventory")
        if row is not None:
            files.append(row)
    if drive.folder_id not in seen or kinds.keys() - seen or documents.keys() - seen:
        raise ValueError("Missing destination or known project item")
    return files, direct


def _space(drive):
    quota = _json(drive._read("/drive/v3/about?fields=storageQuota(limit,usage)")).get("storageQuota")
    if not isinstance(quota, dict):
        raise ValueError("Unknown account space")
    usage = _number(quota.get("usage"))
    return usage, max(0, _number(quota.get("limit")) - usage)


def collect(drive, roots, *, coverage, reserved_bytes, staging_bytes, kinds=None, detached=None,
            documents=None):
    """Return a private inventory. Pass the result through budget.plan before use.

    roots maps disjoint project folder IDs to default accounting categories.
    kinds overrides a file or subtree by stable ID. detached declares other
    approved project items, including trash no longer below an active root.
    Explicit attestations only. No permissions are obtained or modified.
    """
    roots = _mapping(roots)
    detached = _mapping({} if detached is None else detached)
    kinds = _mapping({} if kinds is None else kinds)
    if not roots or roots.keys() & detached.keys() or not isinstance(coverage, dict):
        raise ValueError("Invalid project inventory scope")
    drive.check_folder()
    if getattr(drive, "_root", None) is not None and drive._root not in roots:
        raise ValueError("Inventory excludes the trusted project root")
    files, direct = _scan(drive, roots, detached, kinds, {} if documents is None else documents)
    drive.check_folder()
    _, free = _space(drive)
    inventory = dict(files=files, coverage=coverage.copy(), account_free_bytes=free,
                     reserved_bytes=reserved_bytes, staging_bytes=staging_bytes)
    budget.plan(inventory, {}, logical_bytes=0, local_bytes=0)  # validate private records
    return Snapshot(drive, direct, inventory)


def plan_ceiling(drive, candidates, *, coverage, reserved_bytes, staging_bytes,
                 logical_bytes, local_bytes, owner_extra_bytes):
    """Private, conservative alternative when exact enumeration is unavailable.

    Charge the entire account across all services, even unrelated items.
    owner_extra_bytes must separately bound ALL project bytes not covered by
    provider usage, including uncharged or omitted versions and other accounts.
    Pass None if unknown. The same coverage attestations are mandatory for the
    combined bound. No reuse credits. Never label this as measured consumption.
    """
    drive.check_folder()
    usage, free = _space(drive)
    # Use the normal validation, peak and account checks without fabricating files.
    inventory = dict(files=[], coverage=coverage, account_free_bytes=free,
                     reserved_bytes=reserved_bytes, staging_bytes=staging_bytes)
    check = budget.plan(inventory, candidates, logical_bytes=logical_bytes, local_bytes=local_bytes)
    result = dict(mode="upper_bound", allowed=False, physical_bytes=None,
                  delta_bytes=check["delta_bytes"], peak_ceiling_bytes=None,
                  missing=check["missing"], reason="inventory_incomplete")
    if owner_extra_bytes is None:
        result["missing"].append("outside_provider_usage")
    if result["missing"]:
        return result
    ceiling = usage + budget._amount(owner_extra_bytes) + check["peak_bytes"]
    reason = budget._gate(ceiling, check["peak_bytes"], free)
    result.update(peak_ceiling_bytes=ceiling, reason=reason, allowed=reason == "within_budget")
    return result
