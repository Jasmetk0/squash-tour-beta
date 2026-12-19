# Security Hardening 1.0 Audit (Issue #2250)

## Baseline and Scope

- **Base branch / commit:** `buuk @ fa4cd02dc5227768f75b3d12d3501a40ded30a68`
- **Tracking issue:** `#2250` (filesystem boundaries & API error consistency)
- **GitHub CodeQL alerts status:** Private `code-scanning/alerts` returned **HTTP 403** for the automation token used during this audit. No alert IDs, alert dataflows, or dismissal claims are reported here. All findings below come strictly from direct inspection of `buuk @ fa4cd02dc5227768f75b3d12d3501a40ded30a68`.
- **Policy:** Defensive documentation only; no exploit recipes are included.

## Verified Findings Mapped to Issue #2250

### 1. Filesystem Configuration Loading Boundaries

| Location | Observation at `fa4cd02` | Action Taken |
| --- | --- | --- |
| `src/beta_engine/infrastructure/tournament_config.py` | Contained inline traversal, symlink, lexical containment, `iterdir()`, and `O_NOFOLLOW` logic; `load_season_calendar` checked `season_path.exists()` before loading, creating an existence-to-open TOCTOU gap. | Extracted reusable `open_trusted_json_config` and `load_trusted_json_object` into `src/beta_engine/infrastructure/safe_config_paths.py`, added `ELOOP` mapping and null-byte rejection, and replaced `season_path.exists()` with `FileNotFoundError` handling around the safe open path. |
| `src/beta_engine/infrastructure/entry_config.py` | `_load_json` opened `Path(path)` directly with no `.json`, traversal, symlink, or `O_NOFOLLOW` guard. | Routed `_load_json` through `load_trusted_json_object` with optional `trusted_root: Path \| None = None` (defaulting to `source.parent` to preserve existing caller compatibility). |
| `src/beta_engine/infrastructure/points_config.py` | `load_points_config` opened `Path(path)` directly with no `.json`, traversal, symlink, or `O_NOFOLLOW` guard. | Routed file loading through `load_trusted_json_object` with optional `trusted_root: Path \| None = None`. |
| `src/beta_engine/infrastructure/world_config.py` | `_load_json` opened `Path(path)` directly for countries, player identity, and manual player overrides JSON loaders. | Routed `_load_json` through `load_trusted_json_object` with optional `trusted_root: Path \| None = None` forwarded by `load_countries_config`, `load_player_identity_config`, and `load_manual_player_overrides_config`. |
| `src/beta_engine/infrastructure/package_owned_paths.py` | Audited read-only: already rejects non-portable components, Windows reserved device names, symlink/junction redirection via `lstat`, root escape via `resolve(strict=True)` + `is_relative_to`, and non-regular files. | No change needed. |
| `src/beta_engine/infrastructure/world_package_storage.py` | Audited read-only: `_read_object` checks `path.is_symlink()` and `path.parent.is_symlink()` before `path.read_text()`, without `O_NOFOLLOW` or full ancestor checks. | Recorded as a follow-up item below. |
| `src/beta_engine/infrastructure/config.py` | Audited read-only: `load_settings` checks `config_path.exists()` before `config_path.open("rb")` for TOML settings (called only with default `"config/settings.toml"` in `api/deps.py`). | Recorded as a follow-up item below. |

### 2. API Error Consistency & Information-Disclosure Boundaries

| Location | Observation at `fa4cd02` | Action Taken |
| --- | --- | --- |
| `src/beta_engine/api/safe_errors.py` | No shared helper existed for constant HTTP 500 responses with server-side traceback logging or defensive sanitization of conflict error strings. | Added `ErrorDetail`, `safe_internal_http_error`, and `sanitize_public_error_message` (strips Unix/Windows paths and traceback frames while preserving clean domain messages). |
| `src/beta_engine/api/routers/admin_calendar_tour.py` (and `gen2_admin.py`) | `conflict(exc)` returned raw `str(exc)` in HTTP 409 detail (shared with `gen2_admin.py`); `native_transition_readiness` duplicated inline HTTP 500 logging/response code. | Updated `conflict(exc)` to pass through `sanitize_public_error_message` (preserving existing conflict messages byte-for-byte when path-free) and delegated the HTTP 500 response to `safe_internal_http_error`. |
| `src/beta_engine/api/routers/admin_authoritative_simulation.py` | `_internal_simulation_failure` duplicated inline HTTP 500 logging/response code; `inspect_full_simulation_terminal_summary` returned raw `str(exc)` in HTTP 409 detail. | Delegated `_internal_simulation_failure` to `safe_internal_http_error` and sanitized the `full_simulation_summary_conflict` message via `sanitize_public_error_message`. |
| `src/beta_engine/api/storage_fault_handlers.py` | Audited read-only: already returns structured storage fault details and plain `"Internal Server Error"` for unhandled non-storage exceptions without leaking paths or tracebacks. | No change needed. |
| `src/beta_engine/api/routers/admin_seasons.py` | Audited read-only: `except OSError:` handlers already fail closed with constant public messages (no OS error text or paths leaked), though they do not currently emit server-side exception logs. | Recorded as a follow-up item below. |

## Changes Applied

- **Added:** `src/beta_engine/infrastructure/safe_config_paths.py`
- **Added:** `src/beta_engine/api/safe_errors.py`
- **Updated:** `src/beta_engine/infrastructure/tournament_config.py`
- **Updated:** `src/beta_engine/infrastructure/entry_config.py`
- **Updated:** `src/beta_engine/infrastructure/points_config.py`
- **Updated:** `src/beta_engine/infrastructure/world_config.py`
- **Updated:** `src/beta_engine/api/routers/admin_calendar_tour.py`
- **Updated:** `src/beta_engine/api/routers/admin_authoritative_simulation.py`
- **Added:** `tests/infrastructure/test_security_hardening_boundaries.py`
- **Added:** `docs/SECURITY_HARDENING_1_0_AUDIT.md`

## Tests Added

- `tests/infrastructure/test_security_hardening_boundaries.py` (`@pytest.mark.pr_critical`, no SQLAlchemy required):
  - Safe JSON loader validation: valid object, non-object root rejection, symlink file, symlink parent, symlink trusted root, `..` traversal, null byte, outside-root path, non-JSON suffix, directory target, missing file, and `ELOOP` mapping.
  - Hardened loaders (`entry_config`, `points_config`, `world_config`, `tournament_config`): valid loads, symlink rejection, outside-root rejection, and traversal rejection.
  - `load_season_calendar`: strict integer selector rejection (`str`, `bool`, out-of-range, `float`) and TOCTOU-free absent-season fallback.
  - `safe_errors`: constant HTTP 500 response hides internals while logging tracebacks; `sanitize_public_error_message` redacts Unix/Windows paths and tracebacks while preserving clean domain strings (including season labels like `2000/01`).

## Remaining Items Pending Private CodeQL Review

- Review the actual private GitHub `code-scanning/alerts` list once accessible to the repository owner (Radim) and map each real alert ID to either verified mitigation or scoped remediation.
- Evaluate switching `world_package_storage.py::_read_object` and `world_config.py::_write_json` / CSV helpers to descriptor-based `O_NOFOLLOW` / symlink-checked I/O where appropriate.
- Evaluate replacing `config_path.exists()` in `infrastructure/config.py::load_settings` with `FileNotFoundError` handling around a safe TOML opener.
- Consider adding server-side exception logging (without changing public payloads) to `admin_seasons.py` `except OSError:` handlers and auditing remaining `detail=str(exc)` 4xx responses in `viewer_*`, `admin_matches.py`, `admin_draws.py`, `admin_ranking_candidates.py`, `admin_tournament_*`, `history.py`, and `runs.py` once API contract expectations are confirmed.
