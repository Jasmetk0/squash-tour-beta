# Phase 11A: WT004 completes the three-week, four-Edition FAX pilot

The newly created **generated** 1,000-player Gen II test career played the
retained WT004 Platinum Edition in W3 using all eight actual stock slots.
**51 matches, 2,614 rallies, 52 ranking contributions** were Saved and the
Edition was confirmed. The existing official rankings, WT004's frozen Draw
and all 33 earlier physical headers remained intact. The pilot rejected
early confirmation. W4 was not opened.

Across the four Editions this career played **172 matches and 9,035 rallies**
across W1–W3, with each Edition confirmed. This demonstrates the scoped pilot
only; it does not certify three weeks in ordinary Managed Admin, an entire
reference FAX season, its Restore/Fork, Windows, or hosted CI.

- Verified runtime commit `4972ff792ad856f1628296adeb889e900dbf3c38`
  (runtime/test/tool contents from local `6debaf0b341b2dc78bb51486e318ec7bae26390e`;
  prior published evidence docs remain in the GitHub tree).
- Input: independently audited W3 ranking at sequence 33 from
  [1b4020cc](https://github.com/Jasmetk0/squash-tour-beta/commit/1b4020cc37bc66a3cb04ac3917ceb136d84cf2c5).
- Terminal Save `saved-four-w3-completion-confirm-1`, sequence 42, root
  `513457551ae0e38200c6c90b31281e37a7f43dca1fae467a95ad5bcbf1c0157e`.
  Primary 31,387,648 bytes, SHA-256
  `9cfb9dd301278f1b9f33c16f94c15a0a7669add22eb86b8681da02977218ceb4`.
- SQLite quick check and foreign-key check green. Separate pinned,
  query-only CLI replay used the recorded CPython 3.11.18 and matched
  **nine setup revisions and all 33 subsequent commands, with no anchor**.
  Both sealed database primaries remained unchanged.
- Complete W3 proof (including cold opening, Preview/Execute/Save and
  independent replay): **481.54 s**. This aggregate is not an HTTP latency
  benchmark. The W3 publication/completion/CLI suite passed **51 cases**.
