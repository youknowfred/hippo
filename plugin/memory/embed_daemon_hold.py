"""The shared embed daemon's restart limit: a model that cannot run is not retried forever.

A daemon whose model keeps failing leaves so that a fresh process can take over
(``embed_daemon_server._pass``). That is right once: a process can lose Metal's compiler and
its successor not. It was unlimited, and every session's server starts the successor, so from
2026-11-28 to 2026-12-27 one machine started a daemon 436,000 times, about 23 a minute, each
loading 4 GB onto the GPU to fail three passes and leave.

The limit is one small record beside the daemon's lock, ``<code>.hold``, so every session on
the machine reads the same one and it outlives them all:

  - **A start is written down before it is tried** (``Trial.begin``, under the daemon's lock)
    and settled by what happens: the first pass that works lifts it, three failures in a row
    or a crash leave it standing. A daemon the kernel killed mid-load counts like one that
    said why.
  - **The first failure costs nothing**: the next call starts a fresh process at once. From
    the second in a row the wait is 60 s, doubling to an hour (``hold_seconds``).
  - **Until the wait is over nobody starts one.** ``embed_daemon.ensure`` raises ``Held``
    instead of spawning, and a daemon that was already spawned finds the record once it has
    the lock and leaves without loading anything. Recall serves lean meanwhile.
  - **Working for an hour forgets the failures.** A model that works for a minute and fails
    again keeps its place in the doubling.

Only the process that holds the daemon's lock writes the record, so there is one writer. A
start that cannot be written down (a full disk) is not made: with no record there is no limit.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from typing import Dict, Optional

HOLD_ENV = "HIPPO_EMBED_DAEMON_HOLD_S"
DEFAULT_HOLD_S = 60.0  # the wait after the second failed start in a row
MAX_HOLD_S = 3600.0
WORKED_S = 3600.0  # a model that has worked this long starts the count over
ERROR_MAX = 2000  # Metal's own reason sits past the 200 characters the log used to keep
CRASHED = "it ended before its model had worked once, without saying why (a crash, or it was killed)"


def say(text: str) -> None:
    """One dated line in the daemon's log, which is its stderr."""
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    sys.stderr.write(f"{stamp} [hippo-embedd] pid {os.getpid()} {text}\n")
    sys.stderr.flush()


def path_for(sock: str) -> str:
    return sock[: -len(".sock")] + ".hold"


def hold_seconds(streak: int) -> float:
    """How long nobody starts a daemon after ``streak`` failed starts in a row."""
    if streak < 2:
        return 0.0
    try:
        base = float((os.environ.get(HOLD_ENV) or "").strip() or DEFAULT_HOLD_S)
    except ValueError:
        base = DEFAULT_HOLD_S
    if not base > 0:
        base = DEFAULT_HOLD_S  # there is no "off": that is the storm this file ends
    return min(MAX_HOLD_S, base * 2.0 ** min(streak - 2, 30))


def read(sock: str) -> Dict:
    """The record, its fields coerced; ``{}`` when there is none or it cannot be read."""
    try:
        with open(path_for(sock), encoding="utf-8") as fh:
            raw = json.load(fh)
        return {"streak": int(raw["streak"]), "until": float(raw["until"]), "at": float(raw["at"]),
                "error": str(raw.get("error") or ""), "trying": int(raw.get("trying") or 0),
                "worked_at": float(raw.get("worked_at") or 0.0)}
    except (OSError, ValueError, TypeError, KeyError):
        return {}


def _waiting(rec: Dict, now: float) -> bool:
    # A wait longer than the cap is a clock that was set back, not a wait anyone wrote.
    return bool(rec) and now < rec["until"] <= now + MAX_HOLD_S


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


def held(sock: str) -> Optional[Dict]:
    """The record, while nobody may start a daemon; else None. A daemon that is trying right
    now is not a reason to hold: it answers in a moment, or its record stands once it is gone."""
    rec = read(sock)
    if not _waiting(rec, time.time()) or (rec["trying"] and _pid_alive(rec["trying"])):
        return None
    return rec


def failing(sock: str) -> Optional[Dict]:
    """The record of a model whose last start failed, whether or not the wait is over; None
    when it has worked since, or a daemon is trying it now. What doctor reports. One death
    without a word is left out: that is what restarting the machine looks like."""
    rec = read(sock)
    if not rec or rec["worked_at"] or (rec["trying"] and _pid_alive(rec["trying"])):
        return None
    return None if rec["streak"] < 2 and rec["error"] == CRASHED else rec


def explain(rec: Dict) -> str:
    """One sentence for a person: how often, when, why, and when it is tried again."""
    n = rec["streak"]
    reason = " ".join(rec["error"].split())
    if len(reason) > 400:
        reason = f"{reason[:200]} ... {reason[-200:]}"  # Metal says what went wrong first and why last
    last = time.strftime("%Y-%m-%d %H:%M", time.localtime(rec["at"]))
    again = ("the next warm prompt tries again" if not _waiting(rec, time.time()) else
             "nothing starts it before " + time.strftime("%H:%M:%S", time.localtime(rec["until"])))
    return (f"the shared embed daemon's model failed {n} start{'' if n == 1 else 's'} in a row "
            f"(last {last}: {reason}); {again}")


class Held(RuntimeError):
    """No daemon was started: the last ones failed and the wait is not over. Not a failed
    load, so nothing remembers it as one: a served call after the wait tries again."""

    def __init__(self, rec: Dict) -> None:
        super().__init__(explain(rec))
        self.record = rec


class Trial:
    """One daemon process's start, on record. The caller holds the daemon's lock."""

    def __init__(self, sock: str) -> None:
        self.sock = sock
        self._lock = threading.Lock()
        self._prev: Dict = {}  # the record as this process found it
        self._before = 0  # failed starts in a row before this one
        self._worked_at = 0.0
        self._failed = False

    def begin(self) -> bool:
        """Write this start down as one that failed, until it is settled. False when the wait
        is not over, or the record cannot be written: the caller leaves without loading
        anything."""
        now, rec = time.time(), read(self.sock)
        if _waiting(rec, now):
            if rec["trying"]:  # we hold its lock, so that daemon is gone, whoever has its pid
                self._write(dict(rec, trying=0))
            return False
        self._prev = rec
        fresh = not rec or (rec["worked_at"] and now - rec["worked_at"] >= WORKED_S)
        self._before = 0 if fresh else rec["streak"]
        streak = self._before + 1
        return self._write({"streak": streak, "until": now + hold_seconds(streak), "at": now,
                            "error": CRASHED, "trying": os.getpid(), "worked_at": 0.0})

    def worked(self) -> None:
        """A model pass went through: nothing is held. Cheap after the first call."""
        if self._worked_at:
            return
        with self._lock:
            if self._worked_at or self._failed:
                return
            self._worked_at = time.time()
            if self._before:
                self._write({"streak": self._before, "until": 0.0, "at": self._prev["at"],
                             "error": self._prev["error"], "trying": 0, "worked_at": self._worked_at})
            else:
                self._remove()

    def failed(self, error: str) -> float:
        """The model cannot run and this daemon is leaving. The wait it leaves behind."""
        with self._lock:
            now = time.time()
            self._failed = True
            if self._worked_at and now - self._worked_at >= WORKED_S:
                self._before = 0
            streak = self._before + 1
            wait = hold_seconds(streak)
            self._write({"streak": streak, "until": now + wait, "at": now,
                         "error": error[:ERROR_MAX], "trying": 0, "worked_at": 0.0})
            return wait

    def leave(self) -> None:
        """An ordinary exit. A start whose model was never asked for anything proved nothing
        either way, so the record goes back to what it was."""
        with self._lock:
            if self._failed or self._worked_at:
                return
            if self._prev:
                self._write(self._prev)
            else:
                self._remove()

    def _write(self, rec: Dict) -> bool:
        from .atomic import write_json_atomic

        try:
            write_json_atomic(path_for(self.sock), rec)
        except OSError as exc:  # the record before it stands, and a working daemon keeps working
            say(f"could not write its restart record {path_for(self.sock)}: {exc}")
            return False
        return True

    def _remove(self) -> None:
        try:
            os.unlink(path_for(self.sock))
        except OSError:
            pass
