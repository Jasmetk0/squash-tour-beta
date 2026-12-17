# Local progress for the experimental Managed Season runner

The default CLI still emits one final JSON report to stdout. Add
`--progress-jsonl` to receive one local stderr JSON line for each verified
clean Saved position (the initial position and confirmed Saves thereafter).
Each line contains the exact Run, Branch, Saved revision and stable position,
plus the zero-based Run week and count of signed commands in this invocation.
The stream is not a progress percentage or authority for a write. No
Preview, unsigned Draft, network token, player details or source path appears
in an event.

The existing optional private `--checkpoint-dir` writes durable clean
receipts; if chosen it succeeds before the corresponding progress event.
Receipt recovery still reopens and verifies the actual live state, not the
newest line or file. If an explicitly requested progress channel fails,
the runner stops at its last independently checked clean Saved position
and does not open a new command. Stop/deadline rules while an already
authorized Preview, Execute or Save is in progress are unchanged.

Use a private stream if its contents leave a terminal. No store upload,
network callback or hosted workflow is part of this option.

Local evidence on Linux: 2 actual Managed API/CLI tests passed (13.71 s).
The actual monitored runner produced a final stdout report and one
stderr event for each independently re-read Saved position. Every
event matched its durable private receipt. A deliberately broken local
observer stopped before the first Execute; the actual Saved position
and tour inspection were unchanged. No hosted runs.
