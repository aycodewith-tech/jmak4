"""
j4/store.py — shared storage helpers for the JMAK4 feature modules
==================================================================

Every JMAK4 feature module keeps its state in the same data folder the rest of
the app uses (``~/.jmak4`` — ``JMAK4_HOME`` overrides it).  This module is the
one place that knows how to read/write that folder safely:

  * atomic JSON writes (temp file + os.replace) so a crash can never leave a
    half-written settings file behind,
  * append-only JSONL logs (workflow history, replay, audit),
  * a tiny per-file lock so two background threads cannot interleave writes.

Nothing in here changes existing app behaviour: it only writes files whose
names start with ``j4_``.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import uuid

_LOCK = threading.RLock()


# ---------------------------------------------------------------------------
# paths
# ---------------------------------------------------------------------------
def home() -> str:
    """The JMAK4 data folder (same resolution order as journal.py / tools.py)."""
    return (os.environ.get("JMAK4_HOME") or os.environ.get("JMAK_HOME")
            or os.path.expanduser("~/.jmak4"))


def path(name: str) -> str:
    d = home()
    if d and not os.path.isdir(d):
        try:
            os.makedirs(d, exist_ok=True)
        except Exception:
            pass
    return os.path.join(d, name)


def exists(name: str) -> bool:
    try:
        return os.path.exists(path(name))
    except Exception:
        return False


# ---------------------------------------------------------------------------
# JSON
# ---------------------------------------------------------------------------
ENC_MAGIC = "J4ENC1"


def read_json(name: str, default=None):
    """Read a JSON store.  Any problem at all -> ``default`` (never raises).

    A store encrypted by j4/security.py starts with ``J4ENC1``; it is decrypted
    transparently here so every reader keeps working unchanged.
    """
    try:
        with open(path(name), "rb") as fh:
            blob = fh.read()
        if blob[:len(ENC_MAGIC)] == ENC_MAGIC.encode():
            from . import security
            blob = security.decrypt_bytes(blob[len(ENC_MAGIC):])
        data = json.loads(blob.decode("utf-8"))
        return data if data is not None else default
    except Exception:
        return default


def write_json(name: str, data) -> bool:
    """Atomic write.  Returns True when the file really landed on disk."""
    with _LOCK:
        try:
            dest = path(name)
            d = os.path.dirname(dest) or "."
            os.makedirs(d, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".j4_", dir=d)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    json.dump(data, fh, indent=2, default=str)
                os.replace(tmp, dest)
            finally:
                try:
                    if os.path.exists(tmp):
                        os.remove(tmp)
                except Exception:
                    pass
            return True
        except Exception:
            return False


# ---------------------------------------------------------------------------
# JSONL
# ---------------------------------------------------------------------------
def append_jsonl(name: str, entry: dict, cap: int = 4000) -> bool:
    """Append one line.  Keeps the file under ``cap`` lines (oldest dropped)."""
    with _LOCK:
        try:
            dest = path(name)
            line = json.dumps(entry, default=str)
            try:
                with open(dest, "a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
            except Exception:
                return False
            if cap:
                try:
                    with open(dest, "r", encoding="utf-8") as fh:
                        lines = fh.readlines()
                    if len(lines) > cap:
                        with open(dest, "w", encoding="utf-8") as fh:
                            fh.writelines(lines[-cap:])
                except Exception:
                    pass
            return True
        except Exception:
            return False


def read_jsonl(name: str, limit: int = 200, newest_first: bool = True) -> list:
    out = []
    try:
        with open(path(name), "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    e = json.loads(line)
                except Exception:
                    continue
                if isinstance(e, dict):
                    out.append(e)
    except Exception:
        return []
    out = out[-max(1, int(limit)):]
    return out[::-1] if newest_first else out


def clear_jsonl(name: str) -> int:
    n = len(read_jsonl(name, 100000))
    try:
        with open(path(name), "w", encoding="utf-8") as fh:
            fh.write("")
    except Exception:
        return 0
    return n


# ---------------------------------------------------------------------------
# misc
# ---------------------------------------------------------------------------
def new_id(prefix: str = "") -> str:
    return (prefix + "_" if prefix else "") + uuid.uuid4().hex[:12]


def now() -> float:
    return time.time()


def stamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def to_journal(event: str, **fields):
    """Write to the app journal (best effort — never raises)."""
    try:
        import journal
        return journal.journal(event, **fields)
    except Exception:
        return None

# ---------------------------------------------------------------------------
# one-time migration from the pre-rebrand data folder
# ---------------------------------------------------------------------------
# JMAK4 reads ~/.jmak4.  A user upgrading from JMAK has all their settings, API
# keys, learnings, schedules and profiles in ~/.jmak — switching folders without
# this would silently lose them.  So the first time JMAK4 starts, the useful
# (non-trading) stores are COPIED across.  The old folder is never modified or
# deleted, and the migration runs only once.
LEGACY_CARRIES = (
    # plain stores
    "settings.json", "sessions.json", "history.json", "learnings.json",
    "mcp_servers.json", "schedules.json", "voice.json", "plugins.json",
    "profiles.json", "journal.jsonl",
)
LEGACY_DIRS = ("plugins", "attachments", "profiles", "backups", "shortcuts", "mcp")
# deliberately NOT copied: the trading stores JMAK4 removed
LEGACY_SKIPS = ("desk.json", "strategies.json", "signals.jsonl", "mt5.json",
                "tradersbot.json", "tradersbot_signals.json",
                "tradersbot_drawings.json", "bot_scanners", "scanwork",
                "aytrades_scanner.json")
MIGRATION_MARKER = "_migrated_from_jmak.json"


def legacy_home() -> str:
    """: the pre-rebrand folder (``~/.jmak``), unless JMAK4_HOME was set explicitly."""
    if os.environ.get("JMAK4_HOME"):
        return ""            # an explicit home means "this is a test sandbox"
    return os.path.expanduser("~/.jmak")


def migrate_legacy_home(verbose: bool = True) -> dict:
    """Copy the pre-rebrand stores into ~/.jmak4 once.  Never deletes anything."""
    import shutil
    try:
        src, dst = legacy_home(), home()
        if not src or not os.path.isdir(src):
            return {"ok": False, "reason": "no legacy folder"}
        if os.path.abspath(src) == os.path.abspath(dst):
            return {"ok": False, "reason": "same folder"}
        if os.path.exists(os.path.join(dst, MIGRATION_MARKER)):
            return {"ok": False, "reason": "already migrated"}
        if os.path.exists(os.path.join(dst, "settings.json")):
            return {"ok": False, "reason": "destination already in use"}
        os.makedirs(dst, exist_ok=True)
        copied, skipped, failed = [], [], []
        for name in LEGACY_CARRIES:
            if name in LEGACY_SKIPS:
                continue
            sp = os.path.join(src, name)
            if not os.path.isfile(sp):
                continue
            try:
                shutil.copy2(sp, os.path.join(dst, name))
                copied.append(name)
            except Exception as e:
                failed.append(f"{name}: {e}")
        for d in LEGACY_DIRS:
            sp = os.path.join(src, d)
            if not os.path.isdir(sp):
                continue
            try:
                shutil.copytree(sp, os.path.join(dst, d), dirs_exist_ok=True)
                copied.append(d + "/")
            except Exception as e:
                failed.append(f"{d}/: {e}")
        for name in LEGACY_SKIPS:
            if os.path.exists(os.path.join(src, name)):
                skipped.append(name)
        report = {"ok": True, "from": src, "to": dst, "copied": copied,
                  "skipped_trading": skipped, "failed": failed,
                  "at": time.strftime("%Y-%m-%d %H:%M:%S")}
        write_json(MIGRATION_MARKER, report)
        if verbose and copied:
            print(f"[JMAK4] migrated your data from {src} to {dst}: "
                  f"{len(copied)} item(s) copied"
                  + (f", {len(skipped)} trading file(s) left behind" if skipped else ""),
                  flush=True)
        return report
    except Exception as e:
        return {"ok": False, "reason": f"{type(e).__name__}: {e}"}
