"""Resume the exact generated Phase10G diagnostic from a WAL-consistent disposable copy."""
import argparse
import json
import resource
import sqlite3
import sys
import tempfile
import time
from contextlib import closing
from functools import partial
from pathlib import Path

from tests.api.test_gen2_native_qmain_mixed import _points
from tests.api.test_gen2_native_qmain_mixed_campaign import GROUPS, Q_WEEKS, _approve, _play
from tests.api.test_gen2_native_qmain_season_campaign import _advance_to
from tests.support.gen2_native import NativeCareer
from tests.support.gen2_native_qmain import complete_match_hashes, same_sporting_state
from tools.gen2_controlled_bench.native_scale import Measurement, elapsed_cpu, json_sha, require, stored_rows
from tools.gen2_controlled_bench.native_year import YearTour, proc_io
from tools.gen2_controlled_bench.native_worker_abba import digest_file, sampling, summarise_rss

RUN = 'run-99a5dd02fb80840d3743a320af03fea6'
BRANCH = 'branch-99a5dd02fb80840d3743a320af03fea6'

def hashes(source):
    return {p.name: digest_file(p) for p in (source, source.with_name(source.name + "-wal"))}

def identity(db, known_prefix):
    identity = db.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()
    require(identity == (RUN,), "Foreign source")
    rows = db.execute("""
        SELECT revision_id,sequence,root FROM l5_revisions WHERE branch_id=? ORDER BY sequence
    """, (BRANCH,)).fetchall()
    require(known_prefix in {r[0] for r in rows}, "Previously verified W31 lineage missing")
    heads = db.execute("SELECT * FROM l5_branches").fetchall()
    require(heads == [(BRANCH, rows[-1][0], rows[-1][2])], "Unexpected branch identity")
    require(db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,),
            "Uncertain Execute committed a Working Draft; refusing to discard or publish unknown journal")
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generated-workspace", type=Path, required=True)
    parser.add_argument("--verified-prefix-revision", required=True, help="reviewed W31 Saved ID from the retained runner progress")
    options = parser.parse_args()
    directory = options.generated_workspace
    source = directory / "synthetic.sqlite"
    require(directory.name.startswith("gen2-native-year-") and not directory.is_symlink()
            and source.is_file() and not source.is_symlink() and (directory / "source.json").is_file(),
            "Use the reviewed generated 1000-player harness directory, never a user career")
    before = hashes(source)
    dest = Path(tempfile.mkdtemp(prefix="gen2-native-year-resume-"))
    path = dest / "synthetic.sqlite"
    begun = time.monotonic()
    def progress(label, **fields):
        print(json.dumps(dict(stage=label, elapsed_s=round(time.monotonic()-begun,3), **fields)),
              file=sys.stderr, flush=True)
    progress("workspace_retained", directory=str(dest))
    with closing(sqlite3.connect(source.absolute().as_uri() + '?mode=ro', uri=True)) as src:
        lineage_before = identity(src, options.verified_prefix_revision)
        with closing(sqlite3.connect(path)) as dst:
            src.backup(dst)
            require(identity(dst, options.verified_prefix_revision) == lineage_before, "Copy differs from signed lineage")
    require(hashes(source) == before, "Original main or WAL bytes changed")
    root, saved_before = lineage_before[0][0], lineage_before[-1][0]
    progress("exact_wal_copy", source_head=saved_before, revisions=len(lineage_before),
             original_file_digests=before)
    career = NativeCareer(path, {"run_id":RUN, "branch_id":BRANCH, "revision_id":root})
    bench = Measurement(path)
    bench.env["SQUASH_GEN2_MAX_READERS"] = "1"
    owner, route = career.owner(), career.route()
    def launch(phase, port):
        traced_phase = phase.replace("resume-", "play-").replace("cold-final", "restart")
        return [sys.executable, "-m", "tools.gen2_controlled_bench.native_year_trace", "serve",
                str(path), str(port), RUN, BRANCH, traced_phase]
    def server(phase):
        return bench.server(owner, phase, launch=partial(launch, phase))
    stages, terminal = {}, None
    match_ids, fields = [], {}
    for n, through in enumerate((36,41,46,49,53),1):
        phase = f"resume-{n}"
        try:
            with server(phase) as (base,pid), sampling(pid) as samples:
                t = YearTour(bench, base+route,pid,phase=phase)
                v = t.view()
                require(v["saved"] and len(v["players"]) == 1000 and len(v["edition_evidence"]) >= 4, "Expected clean historical state")
                if terminal is None:
                    require(v["saved_head_revision_id"] == saved_before, "Wrong inherited head")
                    require(v["state"]["week"]["season_index"] == 0 and 31 <= v["state"]["week"]["week"] <= 35,
                            "Unexpected progress after lost Execute")
                    historic = tuple(eid for group in GROUPS[:-1] for eid in group)
                    for eid in historic:
                        rows = v["edition_evidence"][eid]["matches"]
                        require(len(rows) == 6 and all(r["rally_count"] for r in rows), "Incomplete original results")
                        match_ids.extend(r["match_id"] for r in rows)
                        fields[eid] = {pid for (pid,key) in _points(v) if key == eid}
                        require(len(fields[eid]) == 7, "Missing signed historical standings")
                    progress("cold_head_verified", position=v["state"]["week"], original_matches=len(match_ids))
                else:
                    require(v == {**terminal, "draft_version": 0}, "Cold segment reopening changed state")
                io_start=proc_io(pid)
                if through == 53:
                    q_week,pair = Q_WEEKS[-1],GROUPS[-1]
                    fields.update(_approve(t,q_week,pair,_advance_to(t,0,q_week-2)))
                    played=_play(t,q_week,pair,fields)
                    match_ids.extend(mid for eid in pair for mid in played[eid])
                    terminal=_advance_to(t,1,1)
                else:
                    terminal=_advance_to(t,0,through)
                io_end=proc_io(pid)
                stages[phase]=dict(io={k:io_end[k]-io_start[k] for k in io_start},
                                   **summarise_rss(samples, ()))
        except Exception as exc:
            progress("resume_failed", phase=phase, error=str(exc))
            raise
        bench.files(phase)
        progress("segment_verified", through=through, head=terminal["saved_head_revision_id"],
                 resources=stages[phase], storage=bench.storage[-1])
    require(terminal["saved_completed_seasons"] == [0] and len(match_ids)==len(set(match_ids))==36,
            "Incomplete actual season closure")
    matches=[m for e in terminal["edition_evidence"].values() for m in e["matches"]]
    require({m["match_id"] for m in matches}==set(match_ids) and len(matches)==36
            and all(m["rally_count"] for m in matches), "Missing match results")
    points=_points(terminal)
    require(set(points)=={(pid,eid) for eid,ids in fields.items() for pid in ids}, "Ranking changed")
    require(all(r["first_publication_week"]["season_index"]==r["first_publication_week"]["week"]==1
                for (_,eid),r in points.items() if eid==GROUPS[-1][1]), "Misdated terminal publication")
    final_hash=digest_file(path)
    with server("cold-final") as (base,pid):
        t=YearTour(bench,base+route,pid,phase="cold-final")
        same_sporting_state(t.view(),terminal)
        require(t.view() == {**terminal,"draft_version":0}, "Exact cold state changed")
        chain=t.http.request("saved_history", "GET", "/saved-revisions?limit=200",200)["saved_revisions"]
    require(chain[0]["revision_id"]==root and chain[-1]["revision_id"]==terminal["saved_head_revision_id"],
            "Unexpected chain endpoints")
    require([(r["revision_id"],r["sequence"],r["root"]) for r in chain[:len(lineage_before)]]==lineage_before,
            "Recovered run rewrote earlier revisions")
    require(digest_file(path)==final_hash, "Cold read changed saved file")
    progress("season_and_cold_verified", head=terminal["saved_head_revision_id"],
             played_matches=36, rallies=sum(m["rally_count"] for m in matches), revisions=len(chain),
             sqlite_sha256=final_hash)
    audit=bench.cli("anchor_free_replay", "audit", path,*owner,timeout=600)
    require(audit=={"started_at":root,"head":terminal["saved_head_revision_id"],
                    "anchor":"not-used","revisions":len(chain)-1,"steps":82}, "Audit did not cover all work")
    progress("audit_verified", **audit)
    details=bench.perform("independent_full_match_detail", lambda: complete_match_hashes(
        career,terminal["saved_head_revision_id"],match_ids,timeout=600))
    require(set(details)==set(match_ids) and digest_file(path)==final_hash and hashes(source)==before,
            "Read modified source or missing full records")
    summary=dict(population=1000,played_matches=36,rallies=sum(m["rally_count"] for m in matches),
                 ranking_rows=len(terminal["state"]["rankings"][-1]["rows"]),
                 published_contributions=len(points), original_file_digests=before,
                 audit=audit,exact_full_records_sha256=json_sha(details),final_sqlite_sha256=final_hash,
                 final_storage=stored_rows(path), measurements=bench.operations,segments=stages,
                 servers=bench.servers,storage=bench.storage,
                 resume_wall_s=round(time.monotonic()-begun,3), resume_cpu_s=round(
                     sum(elapsed_cpu(k) for k in (resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN)),3))
    print(json.dumps(summary,indent=2))
    progress("verified", head=audit["head"], exact_full_records_sha256=summary["exact_full_records_sha256"])

if __name__=="__main__":
    main()
