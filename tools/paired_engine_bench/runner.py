"""Export pinned versions, build one world and run the legs strictly in sequence."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import time

from . import host, report, workload as plan

MANIFEST = "paired_engine_bench.manifest.v1"
WORKER = Path(__file__).with_name("worker.py")
LOCKS = {"win32": "windows-preview-win-amd64.lock.txt", "linux": "fast-ci-linux.lock.txt"}
# Fixed for every process. Match workers stay off so CPU time has one owner.
BASE_ENV = {"PYTHONHASHSEED": "0", "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
            "BETA_ENGINE_NEW_RUN_SAVED_STORAGE": "saved_v2", "BETA_ENGINE_MATCH_WORKERS": "0"}
ARM = re.compile(r"(?P<label>[A-Z])=(?P<generation>gen1|gen2)(?P<http>\+http)?@(?P<commit>[0-9A-Za-z_./-]+)")
SETTING = re.compile(r"(?P<label>[A-Z]):(?P<name>SQUASH_GEN2_[A-Z0-9_]+|BETA_ENGINE_[A-Z0-9_]+)=(?P<value>[\w.-]*)")


class SuiteError(RuntimeError):
    pass


def git(*args, binary=False):
    done = subprocess.run(["git", "-C", str(host.ROOT), "-c", "core.autocrlf=false", *args],
                          capture_output=True, check=False)
    if done.returncode:
        raise SuiteError(f"git {args[0]} failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout if binary else done.stdout.decode().strip()


def parse_arms(specs, settings, order):
    arms = []
    for spec in specs:
        match = ARM.fullmatch(spec)
        if not match:
            raise SuiteError(f"Bad version {spec!r}; expected LABEL=gen1|gen2[+http]@COMMIT")
        arms.append({"label": match["label"], "generation": match["generation"],
                     "transport": "http" if match["http"] else "direct", "commit": match["commit"], "env": {}})
    by_label = {arm["label"]: arm for arm in arms}
    if len(by_label) != len(arms) or len(arms) < 2:
        raise SuiteError("Give at least two versions with different labels")
    for text in settings:
        match = SETTING.fullmatch(text)
        if not match or match["label"] not in by_label:
            raise SuiteError(f"Bad setting {text!r}; expected LABEL:SQUASH_GEN2_NAME=value")
        by_label[match["label"]]["env"][match["name"]] = match["value"]
    if set(order) != set(by_label):
        raise SuiteError("The order must use every version and no other")
    return arms


def tree_files(tree: Path):
    """Everything the engine can read as source or configuration, without bytecode."""
    for folder in ("src", "config"):
        for parent, folders, names in os.walk(tree / folder):
            folders[:] = sorted(f for f in folders if f != "__pycache__")
            yield from (Path(parent, name) for name in sorted(names))


def tree_digest(tree: Path) -> str:
    total = hashlib.sha256()
    for path in tree_files(tree):
        total.update(path.relative_to(tree).as_posix().encode() + b"\0")
        total.update(hashlib.sha256(path.read_bytes()).digest())
    return total.hexdigest()


def tree_signature(tree: Path) -> str:
    """Names, sizes and modification times: a fast sign that nothing was written."""
    total = hashlib.sha256()
    for path in tree_files(tree):
        facts = path.stat()
        total.update(f"{path.relative_to(tree).as_posix()}\0{facts.st_size}\0{facts.st_mtime_ns}\n".encode())
    return total.hexdigest()


def pinned_tree(commit: str, trees: Path) -> tuple[Path, str]:
    """The exported version and its content digest, which is read once per export."""
    tree = export_tree(commit, trees)
    record = trees / f"{commit[:12]}.digest.json"
    known = json.loads(record.read_text()) if record.exists() else {}
    signature = tree_signature(tree)
    if known.get("signature") != signature:
        known = {"signature": signature, "sha256": tree_digest(tree)}
        record.write_text(json.dumps(known))
    return tree, known["sha256"]


def export_tree(commit: str, trees: Path) -> Path:
    """An independent copy of one commit. No checkout or branch is touched."""
    target = trees / commit[:12]
    if not target.exists():
        parts = [p for p in ("src", "config", "tests", "pyproject.toml", ".github/requirements")
                 if git("ls-tree", commit, "--", p)]
        partial = target.with_suffix(".partial")
        shutil.rmtree(partial, ignore_errors=True)
        with tarfile.open(fileobj=io.BytesIO(git("archive", commit, "--", *parts, binary=True))) as archive:
            archive.extractall(partial, filter="data")
        # Every process writes no bytecode, so compile once for all legs.
        subprocess.run([sys.executable, "-m", "compileall", "-q", str(partial / "src")], check=False,
                       stdout=subprocess.DEVNULL)
        partial.replace(target)
    return target


def lock_differences(tree: Path) -> list[str]:
    lock = tree / ".github" / "requirements" / LOCKS.get(sys.platform, "")
    if not lock.is_file():
        return ["no dependency lock for this platform"]
    wanted = dict(re.findall(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?==([^\s;\\]+)", lock.read_text(encoding="utf-8"), re.M))
    found = host.installed_packages()
    return sorted(f"{name} {version} (installed: {found.get(name.lower().replace('_', '-'), 'missing')})"
                  for name, version in wanted.items() if found.get(name.lower().replace("_", "-")) != version)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def remove_database(path: Path):
    for suffix in ("", "-wal", "-shm"):
        path.with_name(path.name + suffix).unlink(missing_ok=True)


def reusable(done, identity) -> bool:
    """A leg whose verification was interrupted proves nothing, so it is measured again."""
    leg = done["leg"]
    return done["identity"] == identity and leg["status"] == "complete" and leg["verify"]["done"]


class Suite:
    def __init__(self, args):
        self.args = args
        self.work, self.out = args.work.resolve(), args.out.resolve()
        self.load = plan.Workload(args.players, args.born, args.until_week)
        self.arms = parse_arms(args.version, args.setting, args.order)
        self.stop_file = self.work / "STOP"

    def say(self, text):
        print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)

    def process(self, name, stage, *, tree, database, env=None, limit=None, **options):
        """Run one worker stage. The parent only waits, so it adds no load."""
        out, log = self.work / "rows" / f"{name}.jsonl", self.work / "logs" / f"{name}.log"
        for path in (out, log):
            path.parent.mkdir(exist_ok=True)
            path.unlink(missing_ok=True)
        command = [sys.executable, str(WORKER), stage, "--tree", str(tree), "--database", str(database), "--out", str(out)]
        for key, value in options.items():
            if value is True:
                command.append("--" + key.replace("_", "-"))
            elif value not in (None, False):
                command += ["--" + key.replace("_", "-"), str(value)]
        isolated = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32"
                    else {"start_new_session": True})
        with log.open("w", encoding="utf-8") as stream:
            running = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT, cwd=self.work,
                                       env=host.clean_environment(BASE_ENV | (env or {})), **isolated)
            status = self.wait(running, limit)
        if status == "exited" and running.returncode:
            status = "failed"
        return status, report.read_rows(out), log

    def wait(self, running, limit):
        started = time.monotonic()
        while True:
            try:
                running.wait(timeout=1)
                return "exited"
            except subprocess.TimeoutExpired:
                if limit is not None and time.monotonic() - started >= limit:
                    running.kill()
                    running.wait()
                    return "timeout"
            except KeyboardInterrupt:
                self.say("Stopping at the next Saved boundary")
                self.stop_file.touch()

    def required(self, name, stage, **options):
        status, rows, log = self.process(name, stage, **options)
        if status != "exited":
            tail = "\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-12:])
            raise SuiteError(f"{name} {status}:\n{tail}")
        return {r["kind"]: r for r in rows}

    def prepare(self):
        for folder in ("trees", "world", "legs"):
            (self.work / folder).mkdir(parents=True, exist_ok=True)
        self.stop_file.unlink(missing_ok=True)
        self.out.mkdir(parents=True, exist_ok=True)
        warnings = []
        world_commit = git("rev-parse", self.args.world_from + "^{commit}")
        for arm in self.arms:
            arm["commit"] = git("rev-parse", arm["commit"] + "^{commit}")
            arm["commit_date"] = git("show", "-s", "--format=%cI", arm["commit"])
        self.say("Exporting pinned versions")
        commits = list(dict.fromkeys([world_commit, *(a["commit"] for a in self.arms)]))
        # Preparation only: thousands of small files per version, nothing is timed yet.
        with ThreadPoolExecutor(max_workers=4) as pool:
            pinned = dict(zip(commits, pool.map(lambda c: pinned_tree(c, self.work / "trees"), commits)))
        self.trees = {c: tree for c, (tree, _) in pinned.items()}
        self.digests = {c: digest for c, (_, digest) in pinned.items()}
        self.signatures = {c: tree_signature(tree) for c, tree in self.trees.items()}
        for commit in commits:
            different = lock_differences(self.trees[commit])
            if different:
                warnings.append(f"dependencies differ from the lock of {commit[:12]}: {', '.join(different[:5])}")
        for arm in self.arms:
            arm["tree_sha256"] = self.digests[arm["commit"]]
        world = self.build_world(world_commit)
        self.migrations = {}
        for arm in self.arms:
            if arm["generation"] == "gen2":
                arm["migration"] = self.migrate(arm)
        self.manifest = {
            "schema": MANIFEST, "order": self.args.order, "arms": self.arms, "workload": self.load.identity(),
            "world": {k: world[k] for k in ("commit", "sha256", "setup_s", "total_s", "db_bytes", "sporting", "head")},
            "environment": BASE_ENV, "host": host.describe(self.work), "packages": host.installed_packages(),
            "stable_host_fields": list(host.STABLE_FIELDS), "warnings": warnings,
            "harness": {"commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain", "--", "tools/paired_engine_bench"))},
            "limits": {"soft_seconds": self.args.soft_seconds, "hard_seconds": self.args.hard_seconds,
                       "memory_reserve_mib": self.args.memory_reserve_mib}}

    def build_world(self, commit):
        key = plan.digest([MANIFEST, commit, self.load.players, self.load.born, plan.schedule_digest()])[:16]
        self.world = self.work / "world" / f"{key}.sqlite"
        self.world_json = self.world.with_suffix(".json")
        if self.world_json.exists():
            world = json.loads(self.world_json.read_text(encoding="utf-8"))
            if sha256(self.world) != world["sha256"]:
                raise SuiteError("The cached world changed after it was built")
            self.say("Reusing the cached common world")
            return world
        self.say(f"Building the common world with {commit[:12]}")
        remove_database(self.world)
        harness = self.work / "world" / "pinned_harness.py"
        harness.write_bytes(git("show", f"{plan.HARNESS_SHA}:{plan.HARNESS_PATH}", binary=True))
        rows = self.required("world-" + key, "world", tree=self.trees[commit], database=self.world,
                             harness=harness, players=self.load.players, born=self.load.born)
        world = {**rows["world"], "commit": commit, "sha256": sha256(self.world)}
        self.world_json.write_text(json.dumps(world, indent=1), encoding="utf-8")
        return world

    def migrate(self, arm):
        target = self.world.with_name(f"{self.world.stem}-{arm['commit'][:12]}.gen2.sqlite")
        proof = target.with_suffix(".json")
        self.migrations[arm["label"]] = target
        if proof.exists() and target.exists() and json.loads(proof.read_text())["sha256"] == sha256(target):
            return json.loads(proof.read_text())
        self.say(f"Migrating the world to Gen II with {arm['commit'][:12]}")
        remove_database(target)
        rows = self.required(f"migrate-{arm['label']}", "migrate", tree=self.trees[arm["commit"]],
                             database=target, source=self.world)
        evidence = {k: rows["migrated"][k] for k in ("wall_s", "db_bytes", "peak_rss_mib")} | {"sha256": sha256(target)}
        proof.write_text(json.dumps(evidence), encoding="utf-8")
        return evidence

    def leg(self, index, arm):
        name = f"leg-{index:02d}-{arm['label']}"
        saved = self.work / "legs" / f"{name}.json"
        identity = plan.digest([arm, self.manifest["workload"], self.manifest["world"]["sha256"], self.manifest["limits"]])
        if self.args.resume and saved.exists():
            done = json.loads(saved.read_text(encoding="utf-8"))
            if reusable(done, identity):
                self.say(f"{name}: reusing the finished leg")
                self.manifest["warnings"].append(f"{name} was measured before this suite was resumed")
                return done["leg"]
        database = self.work / "legs" / f"{name}.sqlite"
        remove_database(database)
        shutil.copyfile(self.migrations.get(arm["label"], self.world), database)
        tree = self.trees[arm["commit"]]
        facts = host.describe(self.work)
        before = host.probe(self.work)
        busy, wall = host.busy_cpu_s(), time.monotonic()
        status, rows, log = self.process(
            name, "play", tree=tree, database=database, env=arm["env"], limit=self.args.hard_seconds,
            generation=arm["generation"], transport=arm["transport"], world=self.world_json,
            until_week=self.load.until_week, stop_file=self.stop_file,
            soft_seconds=self.args.soft_seconds, memory_reserve_mib=self.args.memory_reserve_mib)
        busy, wall = (host.busy_cpu_s() or 0) - (busy or 0), time.monotonic() - wall
        own = next((r["process_cpu_s"] for r in rows if r["kind"] == "closed"), None)
        other = max(0.0, (busy - own) / wall) if busy and own is not None else None
        after = host.probe(self.work)
        checks, end = [], next((r for r in rows if r["kind"] == "end"), None)
        if status == "exited" and end:
            expected = self.work / "legs" / f"{name}.expected.json"
            expected.write_text(json.dumps(end), encoding="utf-8")
            first = self.args.order.index(arm["label"]) == index - 1
            history = self.args.history == "all" or self.args.history == "first" and first
            _, checks, check_log = self.process(name + "-verify", "verify", tree=tree, database=database, env=arm["env"],
                                                generation=arm["generation"], expected=expected, history=history)
            if not any(r["kind"] == "done" for r in checks):
                self.say(f"{name}: verification failed, see {check_log}")
        leg = report.build_leg(rows, label=arm["label"], index=index, exit_status=status, verify_rows=checks,
                               probes={"before": before, "after": after}, host=facts, other_cores=other)
        saved.write_text(json.dumps({"identity": identity, "leg": leg}), encoding="utf-8")
        if not self.args.keep_databases:
            remove_database(database)
        seconds = sum(r["wall_s"] for r in leg["ops"])
        self.say(f"{name}: {leg['status']}, {len(leg['weeks'])} weeks, {seconds:.1f} s in operations"
                 + (f", see {log}" if leg["status"] == "failed" else ""))
        return leg

    def run(self):
        self.prepare()
        by_label, legs = {a["label"]: a for a in self.arms}, []
        for index, label in enumerate(self.args.order, start=1):
            if self.stop_file.exists():
                break
            legs.append(self.leg(index, by_label[label]))
        changed = [c[:12] for c, tree in self.trees.items() if tree_signature(tree) != self.signatures[c]]
        if changed:
            self.manifest["warnings"].append(f"an engine changed its own source copy: {', '.join(changed)}")
        result = report.rounded(report.assess(self.manifest, legs))
        (self.out / f"{self.args.name}.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n",
                                                         encoding="utf-8", newline="\n")
        (self.out / f"{self.args.name}.md").write_text(report.markdown(result), encoding="utf-8", newline="\n")
        self.say(f"{result['verdict']}: {self.out / self.args.name}.md")
        return 0 if result["verdict"] != "not_comparable" else 1


def parser():
    p = argparse.ArgumentParser(prog="python -m tools.paired_engine_bench", description=__doc__)
    p.add_argument("--version", action="append", required=True, metavar="LABEL=gen1|gen2[+http]@COMMIT",
                   help="one engine version; repeat for each. The first is the comparison base")
    p.add_argument("--setting", action="append", default=[], metavar="LABEL:NAME=VALUE",
                   help="an engine environment setting for one version")
    p.add_argument("--order", default="ABBA", help="sequence of legs (default: ABBA)")
    p.add_argument("--players", type=int, default=32)
    p.add_argument("--born", type=int, default=16, help="signed 15-year-olds of the season (giant harness: 80)")
    p.add_argument("--until-week", type=int, default=5, help="last played and transitioned week, 3..51")
    p.add_argument("--world-from", default=plan.HISTORICAL_ENGINE_SHA, metavar="COMMIT",
                   help="Gen I version that builds the common world")
    p.add_argument("--work", type=Path, required=True, help="folder for exports, worlds and leg databases")
    p.add_argument("--out", type=Path, required=True, help="folder for the JSON and Markdown report")
    p.add_argument("--name", default="paired")
    p.add_argument("--soft-seconds", type=float, default=3600, help="stop a leg at the next Save after this time")
    p.add_argument("--hard-seconds", type=float, default=5400, help="kill a leg after this time")
    p.add_argument("--memory-reserve-mib", type=float, default=768, help="stop at a Save when the host has less free RAM")
    p.add_argument("--history", choices=("first", "all", "none"), default="first",
                   help="which legs of each version get the full history check")
    p.add_argument("--resume", action="store_true", help="reuse complete, verified legs of the same suite in --work")
    p.add_argument("--keep-databases", action="store_true")
    return p


def main(argv=None):
    try:
        return Suite(parser().parse_args(argv)).run()
    except (SuiteError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
