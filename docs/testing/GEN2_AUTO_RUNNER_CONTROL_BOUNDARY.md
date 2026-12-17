# Native Managed operational stop boundary

Exact isolated source: `4e23bc6f290384e3d3a9d62256381ef64ec99e7f`, tree `94879ff8798a8cb40a4fd7982bee03035e62638a`.
The base is the accepted combined product plus measured handoff docs.
No signed command, simulation, Save or recovery protocol changed.

The local bounded control marker now rejects files longer than 16 bytes.
Reading only 16 and stripping whitespace accepted some prefixes as the
complete file. In particular a whitespace-only prefix followed by an
operator stop marker silently let the old runner continue. On the fixed
runner, a malformed marker produces `control_file_invalid`. The control
is still checked both before and after Preview; it never interrupts an
already-started Execute/Save pair. A marker absent entirely remains supported.
Extreme ISO timestamps that cannot be represented in UTC are rejected in
argparse, not leaked as an uncaught conversion error.

Local Linux, locked Python environment, synthetic career only:

- Old code: five focused failures, including a real HTTP Preview that
  accepted the malformed marker and continued to the target instead of
  stopping, despite this being a clean explicit stop-control boundary.
- Fixed exact code: **14 passed in 42.53 s** (marker/deadline checks,
  real HTTP Preview and untouched Saved head, signal stop plus legitimate
  exact cold resume, lost Save acknowledgement, genuine underfilled field).
- Ruff and `git diff --check` pass. No hosted Actions.
