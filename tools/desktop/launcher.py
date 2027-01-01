"""Portable internal preview host. Engine rules and Saved writers stay unchanged."""
from __future__ import annotations

import argparse
import asyncio
import atexit
from datetime import datetime, timezone
import zipfile
import tempfile
import stat
import sqlite3
import hashlib
import contextlib
import errno
import functools
import json
import logging
import mimetypes
import multiprocessing
import os
import re
import shutil
import signal
import socket
import sys
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


class LaunchError(RuntimeError):
    """Actionable local setup error; never reset data to recover."""


def resource_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def read_build(root: Path) -> dict:
    try:
        value = json.loads((root / "build-info.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LaunchError("Use the prepared Windows ZIP, not GitHub Code / Download ZIP.") from exc
    if (not isinstance(value, dict) or value.get("format") != "squash-desktop-preview.v1"
            or not re.fullmatch(r"[0-9a-f]{40}", str(value.get("source_commit", "")))):
        raise LaunchError("Invalid build identity. Download the complete Windows ZIP again.")
    if not (root / "config").is_dir() or not (root / "web/dist/index.html").is_file():
        raise LaunchError("Incomplete ZIP. Extract the whole folder before starting.")
    return value


def default_data_dir(build: dict, *, gen2: bool = False) -> Path:
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        base = str(Path.home() / ".local/share")
    return Path(base) / "SquashEngine" / ("PreviewGen2" if gen2 else "Preview") / build["source_commit"]


class DataLock:
    """OS-owned lock releases even after a crash; no stale PID-file takeover."""

    def __init__(self, directory: Path):
        self.directory = directory
        self.file = None

    def __enter__(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        self.file = (self.directory / ".preview.lock").open("a+b")
        try:
            if os.name == "nt":
                import msvcrt
                self.file.seek(0, 2)
                if self.file.tell() == 0:
                    self.file.write(b"0")
                    self.file.flush()
                self.file.seek(0)
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.file.close()
            self.file = None
            raise LaunchError("This data folder is already in use. Stop the other engine first.") from exc
        return self

    def __exit__(self, *args):
        if self.file:
            self.file.close()
            self.file = None


def prepare_data(root: Path, data: Path, build: dict) -> None:
    """Copy seed configuration once. Never overwrite an existing world's files."""
    marker = data / "preview-owner.json"
    if marker.exists():
        try:
            owner = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise LaunchError("Unreadable data identity. Keep this folder and restore a backup.") from exc
        if owner != {"format": build["format"], "source_commit": build["source_commit"]}:
            raise LaunchError("Data belongs to another build. Automatic migration is not supported.")
        if not (data / "config").is_dir():
            raise LaunchError("Existing data is incomplete. Restore its backup; nothing was reset.")
        return
    if any(p.name != ".preview.lock" for p in data.iterdir()):
        raise LaunchError("Unrecognized existing data. Select a new empty folder; nothing was overwritten.")
    staging = data / ("config-preparing-" + uuid.uuid4().hex)
    print("Preparing first start / Pripravuji prvni spusteni. Please wait / Prosim vyckej.", flush=True)
    try:
        shutil.copytree(root / "config", staging)
        staging.rename(data / "config")
        temporary = data / "preview-owner.preparing"
        temporary.write_text(json.dumps({
            "format": build["format"], "source_commit": build["source_commit"],
        }), encoding="utf-8")
        temporary.replace(marker)
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def compiled_files(directory: Path) -> dict[str, tuple[bytes, str]]:
    """Build the public URL map from trusted build outputs, never request paths."""
    files = {}
    for path in directory.rglob("*"):
        if path.is_symlink():
            raise LaunchError("The compiled UI must not contain symbolic links.")
        if path.is_file():
            media_type = {".js": "application/javascript", ".css": "text/css"}.get(path.suffix)
            media_type = media_type or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            files["/" + path.relative_to(directory).as_posix()] = (path.read_bytes(), media_type)
    if "/index.html" not in files:
        raise LaunchError("The compiled UI is incomplete. Extract the whole ZIP.")
    return files


class FrontendHandler(BaseHTTPRequestHandler):
    """Only an exact public asset lookup or a bounded SPA route can read a file."""

    def __init__(self, *args, files: dict[str, tuple[bytes, str]], **kwargs):
        self.files = files
        super().__init__(*args, **kwargs)

    def do_GET(self):
        self.send_asset(body=True)

    def do_HEAD(self):
        self.send_asset(body=False)

    def send_asset(self, *, body: bool):
        try:
            path = unquote(urlsplit(self.path).path, errors="strict")
        except (UnicodeError, ValueError):
            self.send_error(404)
            return
        if "\\" in path or "\x00" in path or ".." in path.split("/"):
            self.send_error(404)
            return
        # A URL never becomes a filesystem path (including UNC/device paths on
        # Windows). All public bytes were loaded from trusted files at startup.
        asset = self.files.get(path)
        if asset is None and (path == "/" or re.match(r"^/(admin|viewer|runs|world)(/|$)", path)):
            asset = self.files["/index.html"]
        if asset is None:
            self.send_error(404)
            return
        content, media_type = asset
        self.send_response(200)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        if body:
            self.wfile.write(content)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def log_message(self, format, *args):
        logging.getLogger("desktop.frontend").info(format, *args)


def stop_on_enter(stop: threading.Event) -> None:
    """Wait for ENTER on a private copy of the input, and leave an empty input to the process.

    Windows gives the standard input of this process to each helper process of the
    engine. If it is a pipe that is being read here, the helper never starts.
    """
    try:
        source = os.dup(0)
    except OSError:
        return  # started without any input
    empty = os.open(os.devnull, os.O_RDONLY)
    os.dup2(empty, 0)
    os.close(empty)

    def read():
        with open(source, "rb") as console:
            if console.readline():
                stop.set()

    threading.Thread(target=read, name="desktop-console", daemon=True).start()


class FrontendServer(ThreadingHTTPServer):
    # POSIX REUSEADDR permits restart after TIME_WAIT, not a second listener.
    # Windows REUSEADDR can steal a live port; use exclusive ownership there.
    allow_reuse_address = os.name != "nt"
    daemon_threads = True
    # One page asks for a dozen files at once, each on its own connection. Windows
    # refuses those above the queue, and the default of five loses a page now and then.
    request_queue_size = 128

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def reserve_api_socket() -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name == "nt":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 8000))
        sock.listen(128)
        return sock
    except BaseException:
        sock.close()
        raise


def wait_for_thread(thread: threading.Thread | None, label: str) -> None:
    while thread and thread.is_alive():
        thread.join(timeout=30)
        if thread.is_alive():
            print(f"Waiting for {label} shutdown. Keep this window open.", flush=True)


def serve(server, api_socket: socket.socket, failures: list) -> None:
    """Body of the API thread; a failure is reported to the launcher, never swallowed."""
    try:
        if os.name == "nt":
            # Proactor can leave a reset TCP connection attached to the
            # server. Use a selector for this loopback HTTP thread.
            with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
                runner.run(server.serve(sockets=[api_socket]))
        else:
            server.run(sockets=[api_socket])
    except (Exception, SystemExit) as exc:
        logging.getLogger("desktop.backend").exception("Backend thread failed")
        failures.append(exc)


def wait_until_started(server, thread: threading.Thread, failures: list, stop: threading.Event) -> None:
    deadline = time.monotonic() + 60
    while not server.started:
        if failures or not thread.is_alive() or stop.is_set():
            raise LaunchError("Backend startup failed. See launcher.log; data was retained.")
        if time.monotonic() >= deadline:
            raise LaunchError("Backend startup timed out. See launcher.log.")
        time.sleep(0.05)


GEN2_CAREERS = "gen2-careers"
GEN2_PROFILES = ("off", "fast", "fast-verify")  # performance_profile.PROFILES, known before the engine loads
GEN2_DEFAULT_PROFILE = "fast"  # of this application only, the engine itself starts without a profile
GEN2_PAGE = "http://127.0.0.1:8000/admin/runs/new"


def choose_gen2_profile(environ, option: str | None) -> None:
    """Only the Windows executable opts in. Leave source and engine defaults untouched."""
    if option is not None:
        environ["SQUASH_GEN2_PROFILE"] = option
    elif sys.platform == "win32" and getattr(sys, "frozen", False) and not environ.get("SQUASH_GEN2_PROFILE"):
        environ["SQUASH_GEN2_PROFILE"] = GEN2_DEFAULT_PROFILE


def host_gen2(root: Path, data: Path, stop: threading.Event, *, open_browser: bool) -> None:
    """Experimental Gen II careers. One loopback port serves the Admin and its page."""
    import uvicorn

    try:
        api_socket = reserve_api_socket()
    except OSError as exc:
        raise LaunchError("Port 8000 is in use. Stop the other application and retry.") from exc
    server = api_thread = None
    locks = contextlib.ExitStack()
    previous_cwd = Path.cwd()
    try:
        locks.enter_context(DataLock(data))
        prepare_data(root, data, read_build(root))
        logging.basicConfig(filename=data / "launcher.log", encoding="utf-8",
                            level=logging.INFO, force=True)
        os.chdir(data)
        from beta_engine.experiment_gen2 import performance_profile
        from beta_engine.experiment_gen2.internal import configure_internal_runtime

        # The runtime format is chosen before the first import of the ledger.
        try:
            configure_internal_runtime()
        except ValueError as exc:
            raise LaunchError("Wrong Gen II settings: " + str(exc)
                              + ". Correct them, or start with --profile off.") from exc
        settings = performance_profile.summary(os.environ)
        logging.getLogger("desktop.gen2").info("%s", settings)
        print(settings, flush=True)
        # Exclude paths, keys, IDs and arbitrary values from acceptance diagnostics.
        effective = {key: os.environ[key] for key, switch in performance_profile.SWITCHES.items()
                     if switch.values and os.environ.get(key) in switch.values}
        effective["G2_CPP_CANONICAL"] = os.environ.get("G2_CPP_CANONICAL")
        print("Gen II switches: " + json.dumps(effective, sort_keys=True), flush=True)
        from beta_engine.experiment_gen2.native_module import native_module, native_status

        profile = os.environ.get(performance_profile.PROFILE) or "off"
        if profile == "fast-verify" or any(os.environ.get(key) == "verify" for key in (
                "SQUASH_GEN2_CPP_CANONICAL", "SQUASH_GEN2_NATIVE_MATCH_RNG")):
            try:
                native_module()
            except ImportError as exc:
                raise LaunchError(f"Gen II verification requires the native module. {exc}") from exc
        if profile != "off":
            print("Reference mode without the profile / Referencni rezim bez profilu: "
                  "Spustit_Squash_Engine_Gen2.bat --profile off", flush=True)
        from beta_engine.api.gen2_managed_admin import create_managed_admin_app
        from beta_engine.experiment_gen2.managed_registry import ManagedRegistryError

        try:
            app = create_managed_admin_app(data / GEN2_CAREERS, port=8000, dist=root / "web/dist")
        except (ValueError, ManagedRegistryError) as exc:
            raise LaunchError("Gen II careers cannot be opened: " + str(exc)) from exc
        # Without the module everything works, only slower. The user should know why.
        print("Gen II: " + native_status(), flush=True)
        server = uvicorn.Server(uvicorn.Config(
            app, host="127.0.0.1", port=8000, loop="asyncio", http="h11",
            ws="none", log_config=None, access_log=False, proxy_headers=False,
        ))
        failures: list = []
        api_thread = threading.Thread(target=serve, args=(server, api_socket, failures), name="desktop-gen2")
        api_thread.start()
        wait_until_started(server, api_thread, failures, stop)
        print(f"Gen II PID: {os.getpid()}", flush=True)
        print("READY " + GEN2_PAGE, flush=True)
        if open_browser:
            webbrowser.open(GEN2_PAGE)
        while not stop.wait(0.2):
            if failures or not api_thread.is_alive():
                raise LaunchError("The local server stopped. See launcher.log; saved data was retained.")
    finally:
        if server:
            server.should_exit = True
        # A running command finishes before the data folder is released.
        wait_for_thread(api_thread, "engine")
        api_socket.close()
        os.chdir(previous_cwd)
        locks.close()


def host(root: Path, data: Path, stop: threading.Event, *, open_browser: bool) -> None:
    import uvicorn

    from beta_engine.main import create_app

    # Reserve BOTH endpoints before initializing a database or opening a browser.
    # Never attach to, stop, or silently choose another existing application's port.
    public_files = compiled_files(root / "web/dist")
    try:
        frontend = FrontendServer(("127.0.0.1", 5173), functools.partial(
            FrontendHandler, files=public_files))
    except OSError as exc:
        raise LaunchError("Port 5173 is in use. Stop the other application and retry.") from exc
    try:
        api_socket = reserve_api_socket()
    except OSError as exc:
        frontend.server_close()
        raise LaunchError("Port 8000 is in use. Stop the other application and retry.") from exc
    api_thread = web_thread = None
    server = None
    app = None
    locks = contextlib.ExitStack()
    previous_cwd = Path.cwd()
    try:
        locks.enter_context(DataLock(data))
        build = read_build(root)
        prepare_data(root, data, build)
        logging.basicConfig(filename=data / "launcher.log", encoding="utf-8",
                            level=logging.INFO, force=True)
        # Existing relative registries and package writes all live in the
        # isolated copy. The immutable distributed config is never the CWD.
        os.chdir(data)
        app = create_app(database_url="sqlite:///./beta_engine.db")
        server = uvicorn.Server(uvicorn.Config(
            app, host="127.0.0.1", port=8000, loop="asyncio", http="h11",
            ws="none", log_config=None, access_log=False,
        ))
        failures: list = []
        api_thread = threading.Thread(target=serve, args=(server, api_socket, failures), name="desktop-api")
        api_thread.start()
        wait_until_started(server, api_thread, failures, stop)
        web_thread = threading.Thread(target=frontend.serve_forever, name="desktop-ui")
        web_thread.start()
        print("READY http://127.0.0.1:5173", flush=True)
        if open_browser:
            webbrowser.open("http://127.0.0.1:5173")
        while not stop.wait(0.2):
            if failures or not api_thread.is_alive() or not web_thread.is_alive():
                raise LaunchError("A local server stopped. See launcher.log; saved data was retained.")
    finally:
        if server:
            server.should_exit = True
        wait_for_thread(api_thread, "engine")
        # The existing lifespan asks the dispatcher to stop but joins only for
        # five seconds. Retain ownership until an in-flight chunk has unwound;
        # do not exit a process with a still-writing daemon worker.
        worker = getattr(getattr(app, "state", None), "full_simulation_worker", None)
        if worker:
            wait_for_thread(worker.thread, "simulation worker")
        if web_thread and web_thread.is_alive():
            frontend.shutdown()
            web_thread.join(timeout=5)
        frontend.server_close()
        api_socket.close()
        os.chdir(previous_cwd)
        locks.close()



BACKUP_FORMAT = "squash-desktop-offline-backup.v1"
BACKUP_MANIFEST = "backup-manifest.json"
BACKUP_EXCLUDED = frozenset({".preview.lock", "beta_engine.db-wal",
                             "beta_engine.db-shm", "beta_engine.db-journal"})


def _safe_archive_name(name: str) -> bool:
    """Accept only literal relative paths under data/, never traversal or devices."""
    if not isinstance(name, str) or "\\" in name or "\x00" in name:
        return False
    parts = name.split("/")
    return (len(parts) >= 2 and parts[0] == "data"
            and all(part not in ("", ".", "..") and not part.endswith(":")
                    for part in parts[1:]))


def _data_files(data: Path):
    """Reject symlinks/junctions instead of silently backing up external files."""
    for path in sorted(data.rglob("*")):
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
            raise LaunchError("Backup refuses linked data files or directories.")
        if path.is_dir():
            continue
        if not path.is_file():
            raise LaunchError("Backup refuses a non-regular data file.")
        relative = path.relative_to(data).as_posix()
        if relative in BACKUP_EXCLUDED:
            continue
        name = "data/" + relative
        if not _safe_archive_name(name):
            raise LaunchError("Unsafe data name cannot be archived.")
        yield path, name


_SPACE_ERRNOS = frozenset({errno.ENOSPC, errno.EFBIG, getattr(errno, "EDQUOT", errno.ENOSPC)})
_WINDOWS_DISK_FULL = frozenset({39, 112})  # ERROR_HANDLE_DISK_FULL, ERROR_DISK_FULL


def _is_space_error(exc: BaseException) -> bool:
    if isinstance(exc, OSError):
        return exc.errno in _SPACE_ERRNOS or getattr(exc, "winerror", None) in _WINDOWS_DISK_FULL
    return getattr(exc, "sqlite_errorname", "") == "SQLITE_FULL"


def _fsync_path(path: Path) -> None:
    """Make a finished archive durable before it is published as complete."""
    with open(path, "rb+") as handle:
        os.fsync(handle.fileno())


def _fsync_folder(folder: Path) -> None:
    if os.name == "nt":
        return  # no directory handle on Windows; NTFS journals the rename
    descriptor = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _sqlite_snapshot(source: Path, destination: Path) -> None:
    """SQLite's native online-backup API includes committed WAL state."""
    if not source.is_file() or source.is_symlink():
        raise LaunchError("Saved SQLite database is missing or linked; nothing was backed up.")
    try:
        uri = source.resolve().as_uri() + "?mode=ro"
        # sqlite3.Connection.__exit__ commits/rolls back but does NOT close.
        # Windows refuses to delete the temporary DB until both handles close.
        with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=5)) as origin:
            with contextlib.closing(sqlite3.connect(destination)) as target:
                origin.backup(target, pages=256, sleep=0.05)
                result = target.execute("PRAGMA quick_check").fetchall()
                if result != [("ok",)]:
                    raise LaunchError("SQLite integrity check failed; keep original data.")
    except sqlite3.Error as exc:
        if _is_space_error(exc):
            raise LaunchError(
                "Not enough free space for the temporary database snapshot in "
                + str(destination.parent.parent) + "; original data unchanged."
            ) from exc
        raise LaunchError("Saved SQLite database cannot be safely backed up.") from exc


def _archive_one(writer, source: Path, archive_name: str) -> dict:
    before = source.stat()
    digest = hashlib.sha256()
    size = 0
    with source.open("rb") as input_file, writer.open(archive_name, "w", force_zip64=True) as output:
        while True:
            chunk = input_file.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
            output.write(chunk)
    after = source.stat()
    if size != before.st_size or (before.st_size, before.st_mtime_ns) != (
            after.st_size, after.st_mtime_ns):
        raise LaunchError("Data changed during backup. Archive discarded; retry while offline.")
    return {"path": archive_name, "size": size, "sha256": digest.hexdigest()}


def verify_offline_backup(archive: Path) -> dict:
    """Verify bytes and complete inventory without extracting or mutating anything."""
    try:
        with zipfile.ZipFile(archive, "r") as reader:
            members = reader.infolist()
            names = [member.filename for member in members]
            if len(names) != len(set(names)) or names.count(BACKUP_MANIFEST) != 1:
                raise LaunchError("Backup has missing or duplicate manifest/files.")
            if any(name != BACKUP_MANIFEST and not _safe_archive_name(name)
                   for name in names):
                raise LaunchError("Backup contains an unsafe archive path.")
            if any(member.is_dir() or (member.create_system == 3
                    and stat.S_ISLNK(member.external_attr >> 16))
                   for member in members):
                raise LaunchError("Backup contains a directory or link entry.")
            info = reader.getinfo(BACKUP_MANIFEST)
            if info.file_size > 8 * 1024 * 1024:
                raise LaunchError("Backup manifest exceeds its safe size limit.")
            manifest = json.loads(reader.read(BACKUP_MANIFEST))
            if (not isinstance(manifest, dict) or manifest.get("format") != BACKUP_FORMAT
                    or not re.fullmatch(r"[0-9a-f]{40}", str(manifest.get("source_commit", "")))
                    or not isinstance(manifest.get("files"), list)):
                raise LaunchError("Invalid backup manifest or source identity.")
            entries = manifest["files"]
            if not entries or len(entries) != len(names) - 1:
                raise LaunchError("Backup inventory does not cover every file.")
            declared = set()
            for item in entries:
                if not isinstance(item, dict) or set(item) != {"path", "size", "sha256"}:
                    raise LaunchError("Invalid file inventory entry.")
                name, size, sha = item["path"], item["size"], item["sha256"]
                if (not _safe_archive_name(name) or name in declared
                        or type(size) is not int or size < 0
                        or not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha)
                        or name not in names):
                    raise LaunchError("Backup inventory includes an invalid or missing file.")
                declared.add(name)
                digest = hashlib.sha256()
                actual_size = 0
                with reader.open(name) as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
                        actual_size += len(chunk)
                if digest.hexdigest() != sha or actual_size != size:
                    raise LaunchError("Backup file checksum differs: " + name)
            if declared != set(names) - {BACKUP_MANIFEST}:
                raise LaunchError("Backup contains unlisted files.")
            if "data/preview-owner.json" not in declared or "data/beta_engine.db" not in declared:
                raise LaunchError("Backup lacks its Saved identity or SQLite database.")
            if not any(name.startswith("data/config/") for name in declared):
                raise LaunchError("Backup lacks the Run's configuration files.")
            owner = json.loads(reader.read("data/preview-owner.json"))
            if owner != {"format": "squash-desktop-preview.v1",
                         "source_commit": manifest["source_commit"]}:
                raise LaunchError("Backup's Saved identity does not match its manifest.")
            return {"format": BACKUP_FORMAT, "source_commit": manifest["source_commit"],
                    "file_count": len(entries), "verified": True}
    except (OSError, ValueError, KeyError, zipfile.BadZipFile,
            zipfile.LargeZipFile, EOFError) as exc:
        if isinstance(exc, LaunchError):
            raise
        raise LaunchError("Backup is unreadable, incomplete or damaged.") from exc


def offline_backup(root: Path, data: Path, destination: Path) -> dict:
    """Create an opt-in, self-verified, immutable archive with the engine stopped.

    Never migrates or restores. The lock is held until the final ZIP verification.
    No source SQLite file is copied raw; its committed state is snapshotted.
    """
    root, data, destination = root.resolve(), data.resolve(), destination.resolve()
    build = read_build(root)
    if not data.is_dir() or not (data / "preview-owner.json").is_file():
        raise LaunchError("No existing preview data to back up; start and save first.")
    if data == root or data.is_relative_to(root):
        raise LaunchError("Preview data must be outside the installed program.")
    if destination.suffix.lower() != ".zip" or destination == data or destination.is_relative_to(data):
        raise LaunchError("Choose a ZIP destination outside the preview data folder.")
    if destination == root or destination.is_relative_to(root):
        raise LaunchError("Backup ZIP cannot be stored in the program folder.")
    if destination.exists():
        raise LaunchError("Backup destination already exists; choose a new ZIP name.")

    if (data / GEN2_CAREERS).is_dir() and not (data / "beta_engine.db").exists():
        raise LaunchError("Gen II careers have no ZIP backup yet. With the program stopped, "
                          "copy the whole folder " + str(data) + "; nothing was changed.")

    with DataLock(data):
        try:
            owner = json.loads((data / "preview-owner.json").read_text(encoding="utf-8"))
        except (ValueError, OSError) as exc:
            raise LaunchError("Saved data identity is unreadable; source was not changed.") from exc
        if owner != {"format": build["format"], "source_commit": build["source_commit"]}:
            raise LaunchError("Saved data belongs to another build; no migration performed.")
        if not (data / "config").is_dir():
            raise LaunchError("Saved configuration is missing; keep the original folder.")

        destination.parent.mkdir(parents=True, exist_ok=True)
        # Keep an unfinished backup under .part, never a visible final ZIP.
        # Windows rename refuses an existing destination; POSIX hard-link
        # publishes atomically with the same O_EXCL protection.
        temporary = destination.parent / ("." + destination.name + "." + uuid.uuid4().hex + ".part")
        try:
            with tempfile.TemporaryDirectory(prefix="squash-preview-offline-") as scratch:
                db_copy = Path(scratch) / "beta_engine.db"
                _sqlite_snapshot(data / "beta_engine.db", db_copy)
                data_files = list(_data_files(data))
                if not any(name == "data/preview-owner.json" for _, name in data_files):
                    raise LaunchError("Backup cannot identify the existing Saved data.")
                with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED,
                                     compresslevel=6, allowZip64=True) as writer:
                    entries = []
                    for path, name in data_files:
                        if name == "data/beta_engine.db":
                            path = db_copy
                        entries.append(_archive_one(writer, path, name))
                    manifest = {
                        "format": BACKUP_FORMAT, "source_commit": build["source_commit"],
                        "files": entries,
                    }
                    writer.writestr(BACKUP_MANIFEST, json.dumps(
                        manifest, sort_keys=True, separators=(",", ":")))
            result = verify_offline_backup(temporary)
            # Durable before "BACKUP COMPLETE": a power loss must never leave
            # a published but empty/truncated archive behind that message.
            _fsync_path(temporary)
            try:
                if os.name == "nt":
                    os.rename(temporary, destination)
                else:
                    os.link(temporary, destination)
            except FileExistsError as exc:
                raise LaunchError("Backup destination already exists.") from exc
            try:
                _fsync_folder(destination.parent)
            except OSError as exc:
                raise LaunchError(
                    "The backup archive was published, but its durability could not be confirmed. "
                    "Verify it at " + str(destination) + " before retrying; original data is unchanged."
                ) from exc
            return {**result, "archive": str(destination)}
        except OSError as exc:
            if _is_space_error(exc):
                raise LaunchError(
                    "Not enough free space at the backup destination; no archive was "
                    "published and the original data is unchanged."
                ) from exc
            raise
        finally:
            if temporary.exists():
                temporary.unlink()


def default_backup_path(build: dict) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = Path.home() / "Documents" / "SquashEngineBackups"
    return folder / ("SquashEngine-" + build["source_commit"][:12] +
                     "-" + stamp + "-" + uuid.uuid4().hex[:8] + ".zip")


def main(argv=None) -> int:
    # Windows console supports Unicode; redirected logs otherwise use the local
    # ANSI code page and can crash on a Czech username before startup.
    for stream in (sys.stdout, sys.stderr):
        if stream and not stream.isatty():
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description="Squash Engine internal Windows preview")
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser automatically")
    parser.add_argument("--gen2", action="store_true",
                        help="Open the experimental Gen II careers; they keep a separate data folder")
    parser.add_argument("--profile", choices=GEN2_PROFILES,
                        help="Performance profile of the Gen II careers, instead of SQUASH_GEN2_PROFILE; "
                             f"the Windows package defaults to {GEN2_DEFAULT_PROFILE}, off is the reference mode")
    parser.add_argument("--data-dir", type=Path, help="Advanced: empty or same-build test data folder")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--backup", action="store_true", help="Create a safe offline ZIP backup")
    parser.add_argument("--backup-output", type=Path, help="Exact new ZIP path for --backup")
    parser.add_argument("--verify-backup", type=Path, help="Verify a backup without extracting it")
    args = parser.parse_args(argv)
    try:
        if args.profile and not args.gen2:
            raise LaunchError("--profile requires --gen2.")
        root = resource_root()
        build = read_build(root)
        if args.version:
            print(json.dumps(build, sort_keys=True))
            return 0
        if args.verify_backup:
            if args.backup or args.backup_output:
                raise LaunchError("Choose backup or verification, not both.")
            verified = verify_offline_backup(args.verify_backup)
            print("BACKUP VERIFIED / ZALOHA OVERENA: " + json.dumps(verified, sort_keys=True))
            return 0
        if args.backup_output and not args.backup:
            raise LaunchError("--backup-output requires --backup.")
        data = (args.data_dir or default_data_dir(build, gen2=args.gen2)).resolve()
        if data == root or data.is_relative_to(root):
            raise LaunchError("Data must be outside the downloaded program folder.")
        if args.backup:
            result = offline_backup(root, data, args.backup_output or default_backup_path(build))
            print("BACKUP COMPLETE / ZALOHA HOTOVA: " + json.dumps(result, sort_keys=True), flush=True)
            print("Do not email or upload this archive: it contains your private Run data.", flush=True)
            return 0
        print("Squash Engine - INTERNAL TEST BUILD / INTERNI TESTOVACI VERZE", flush=True)
        print("Source: " + build["source_commit"], flush=True)
        print("Data: " + str(data), flush=True)
        print("Save in Admin, then press ENTER here to stop. / Uloz v Adminu, pak zde stiskni ENTER.", flush=True)
        stop = threading.Event()
        stop_on_enter(stop)
        # Ctrl+C also requests a graceful lifespan shutdown; no updater or tray.
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: stop.set())
        if args.gen2:
            choose_gen2_profile(os.environ, args.profile)
        (host_gen2 if args.gen2 else host)(root, data, stop, open_browser=not args.no_browser)
        print("STOPPED / UKONCENO. Saved data retained.", flush=True)
        return 0
    except (LaunchError, OSError) as exc:
        print("ERROR / CHYBA: " + str(exc), file=sys.stderr, flush=True)
        return 1


def leave_at_once(codes: list[int]) -> None:
    """End the process as soon as everything is closed.

    Python would first free a whole career from memory, object by object. After
    a season that takes longer on Windows than the rest of the shutdown, while
    the window looks stuck. The system takes the memory back at once.
    """
    if not codes:
        return  # main() did not finish, so nothing is known to be closed
    for child in multiprocessing.active_children():
        if child.daemon:
            child.terminate()
        child.join()
    logging.shutdown()
    for stream in (sys.stdout, sys.stderr):
        if stream is not None:
            stream.flush()
    os._exit(codes[-1])


def run() -> None:
    multiprocessing.freeze_support()
    codes: list[int] = []
    # The first handler runs last: after Python has waited for all ordinary
    # threads and after the engine has ended its helper processes.
    atexit.register(leave_at_once, codes)
    codes.append(main())
    sys.exit(codes[-1])


if __name__ == "__main__":
    run()
