"""Paired, sequential benchmarks of two or more pinned Squash Engine versions.

One Saved world, one command stream and one client protocol run through the
production Calendar Tour handlers of every version, in separate processes on
one machine. A speedup is reported only when all sporting evidence agrees.

Nothing here changes an engine: versions are exported from Git commits into a
work folder and only read. See ``docs/PAIRED_ENGINE_BENCHMARK.md``.
"""
