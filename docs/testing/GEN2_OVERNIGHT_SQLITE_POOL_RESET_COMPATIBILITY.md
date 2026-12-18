# SQLAlchemy 2 pool reset and Saved snapshot invalidation

The shared Saved v2 listener now receives the explicit third PoolResetState
argument. It uses precisely the existing snapshot-invalidation function;
check-in, rollback, close, detach and other hooks do not change. There
is no new caching or storage policy. SQLAlchemy 2 was already required.

Exact local source 09134c6c7754b65e7a51c4512bce2c6099774462 (tree
f27a296f72777a106fa156036e3516489d842498) passed 52 focused direct
store/pool cases in 5.83 s. The new check opened a real SQLAlchemy QueuePool
SQLite connection, observed both reset and check-in invalidate the old
snapshot, and reused the same connection without the cached value.
Actual competing-writer HTTP Restore passed in 97.58 s, with no warning
summary, versus 196 SQLAlchemy deprecation warnings on the previous
accepted product test. The 90.88 and 97.58 s executions are correctness
checks, not a throughput benchmark or speedup. Independent maintenance
branch only; no change to the overnight product or owner branches.
