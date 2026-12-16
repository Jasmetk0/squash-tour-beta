# Scoped typed native-fork browser candidate

This is an explicitly selected local internal browser surface, not the normal
product Admin/Viewer, not the earlier Gen II active-window browser, and not a
default engine change. It operates on one dedicated disposable native-fork
database with externally reviewed migration and current HEAD/root/tail pins.

Build the trusted existing client in the checkout:

```sh
npm --prefix web ci
VITE_API_BASE_URL='' npm --prefix web run build
```

Use the reviewed pins required by the existing `serve-native-fork` CLI and
add `--web`. Supply the existing random hexadecimal
`SQUASH_NATIVE_FORK_ADMIN_CAPABILITY` through the local process environment
(do not put it into arguments, a URL, source, screenshots or logs). For example:

```sh
python -m beta_engine.experiment_gen2.internal serve-native-fork DB \
  --run RUN --branch BRANCH --saved-head MIGRATION_HEAD \
  --source-content-hash SOURCE_HASH --root MIGRATION_ROOT \
  --current-saved-head SAVED_HEAD --current-saved-root SAVED_ROOT \
  --expected-tail DRAFT_TAIL --port 8765 --web
```

Open the printed fixed loopback URL and type the capability into the password
field. It is held in memory only, cleared on disconnect and page navigation.
The empty shell and trusted static assets are the only unauthenticated
GET/HEAD exceptions; everything under the API still needs the capability,
and mutations require the exact reviewed snapshot. Host, Origin and fetch-site
restrictions remain. The shell has no stock Run directory and cannot select a
different branch. This is local operator access, not an external-release
authentication mechanism.

The new protected browser-inspection response binds the exact pinned native
snapshot to the actual verified stock-shaped inspection in a single chain
projection. The UI does not claim active-window verification or bypass complete
replay. Existing Preview, Execute and Save endpoints remain authoritative;
client checks the native receipts against a subsequent independent inspection.
Explicit confirmations, the supplied audit reason and seed, Saved-only career
read and explicit reload after uncertainty are retained. The UI deliberately
does not offer Restore, group withdrawal, branch selection, Viewer switching,
package operations or other product screens. The existing API supports more
than this initial screen. Do not retry an uncertain write automatically.

After a Save, the next cold launch still needs the newly reviewed *external*
current HEAD/root/tail. No launcher infers these from a mutable database.

## Acceptance

- `tests/api/test_gen2_native_fork_web_boundary.py`: focused HTTP/static
  capability boundary, with startup/physical projection stubbed; not a
  sporting integration test.
- `web/src/pages/gen2/nativeForkApi.test.ts`: mocked client wire validation.
- `npm --prefix web run build`: actual TypeScript/Vite compile.
- Dedicated real Chrome gate (trusted build and existing Chrome pipe driver):
  explicitly set `SQUASH_NATIVE_FORK_BROWSER_TEST=1` and run
  `tests/api/test_gen2_native_fork_admin.py::test_native_fork_admin_browser_play_save_and_reopen`.
  It creates a disposable generated eight-player source/stock oracle and
  independent native database; actual browser Preview→Execute→Save and Saved
  career read, cold restart, independent stock DTO and exact replay, immutable
  inputs. The opt-in must be set in this dedicated gate; ordinary Fast CI
  does not stand in for it. No FAX data or external release.

This candidate needs its own build, focused boundary and real browser
acceptance, exact-head CI and independent review before integration.
