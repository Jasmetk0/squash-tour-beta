# Reproduce an exact four-Edition FAX artifact audit

Run the offline tool from the reviewed checkout with its existing
application dependencies. Its modes select existing independent replay
functions; running the tool does not authorize or play a new command.

```bash
PYTHONPATH=src:. python tools/audit_gen2_fax_saved_pilot.py \
  --db /path/to/authorized-closed-copy.sqlite \
  --sha256 <primary-file-sha256> \
  --run <exact-run-id> --branch <exact-branch-id> \
  --revision <exact-saved-head-id> --root <exact-saved-root> \
  --mode four-w2-first-slot
```

| Mode | Exact allowed four-Edition Saved sequence |
| --- | --- |
| `four-setup` | 5–9, with the corresponding distinct four-Edition setup kind |
| `four-w1-first-slot` | 13 |
| `four-w1-completion` | 22 |
| `four-w2-publication` | 23 |
| `four-w2-first-slot` | 25 |
| `four-w2-completion` | 32 |
| `four-w3-publication` | 33 |
| `four-w3-completion` | 42 |

A mode is a selector, not evidence that an artifact or completed play
exists. The tool refuses neighbouring saves or the wrong mode before
starting its expensive replay. The existing paired modes `first-slot`,
`w1` and `w2` remain separate. `terminal-restore` still delegates to
the paired terminal-restore module when the checkout includes it and
fails explicitly when it does not.

Supply a closed authorized copy, not a live file or a directory with a
`-wal`, `-shm` or `-journal` sidecar. The tool verifies and copies the
source SHA-256, opens only a disposable copy using SQLite read-only and
query-only, checks the exact owner and actual Saved pointer, and requires
the selected full replay to return that exact head/root with no anchor.
It checks both primary file hashes again before reporting, rejects a
replaced source file, and removes its scratch copy. It does not discover
a checkpoint, reuse an audit anchor, change the input or install software.

Focused tool tests cover all mode mappings, wrong owner/root/mode on an
actual small copied SQLite store, query-only enforcement, both file hash
checks, source identity, sidecars and anchor refusal. They do not execute
the expensive four-Edition W3 sporting replay.
