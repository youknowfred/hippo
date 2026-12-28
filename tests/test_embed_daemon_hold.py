"""The embed daemon's crash loop of 2026-11-28 to 2026-12-27, and what ended it.

Two defects made it. ``--detach`` forked the daemon without an ``exec``, and macOS gives such
a process no connection to Metal's compiler, so its model failed every pass that needed a
kernel Metal had not cached. And nothing limited the restarts, so every open session started
the next daemon: 436,000 starts in a month, each loading 4 GB onto the GPU.

The storm tests run real daemon processes whose model fails the way the test says: a
``sitecustomize`` in the daemon's own path swaps the MLX embedder for it, so ``spawn``,
``--detach``, the lock and the record are the shipped ones. No MLX, except in the one test
that needs a real Metal device and skips without one.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import textwrap
import threading
import time

import numpy as np
import pytest

from memory import build_index as B
from memory import embed_daemon as D
from memory import embed_daemon_hold as hold
from memory import embed_mlx as E
from memory import recall_warm_high as H
from memory import rerank_mlx as R

from .test_embed_mlx import (  # noqa: F401  (fixtures and the warm-call helpers)
    _FakeLean, _fresh_warm_state, _heartbeat, _serve_warm, _wait_fresh, fakes, project,
)

_SPACE = "Qwen/Qwen3-Embedding-4B"
_DIM = E.HIGH_MODELS[_SPACE]["native_dim"]
_METAL = ("[metal::Device] Unable to build metal library from source\n" + "x" * 300
          + " Connection init failed at lookup with error 3 - No such process")


def _wait(pred, timeout=15.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.05)
    return False


@pytest.fixture
def sock(monkeypatch):
    """A short private data dir; every daemon started under it is killed afterwards."""
    data = tempfile.mkdtemp(prefix="hh")
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", data)
    monkeypatch.delenv(D.ENABLE_ENV, raising=False)
    monkeypatch.delenv(hold.HOLD_ENV, raising=False)
    monkeypatch.setenv(D.GRACE_ENV, "60")
    path = D.socket_path()
    assert path.startswith(data)
    D._private_dir(os.path.dirname(path))
    yield path
    info = D.ping(path)
    if info:
        try:
            os.kill(info["pid"], signal.SIGKILL)
        except OSError:
            pass
    shutil.rmtree(data, ignore_errors=True)


def _record(sock, **kw):
    rec = {"streak": 3, "until": time.time() + 120, "at": time.time(), "error": _METAL,
           "trying": 0, "worked_at": 0.0, **kw}
    with open(hold.path_for(sock), "w", encoding="utf-8") as fh:
        json.dump(rec, fh)
    return rec


def _daemon_model(monkeypatch, body: str) -> str:
    """The daemons spawned from here on run ``body`` as their MLX embedder. Returns the file
    each load adds a line to."""
    site = tempfile.mkdtemp(prefix="hs")
    loads = os.path.join(site, "loads")
    with open(os.path.join(site, "sitecustomize.py"), "w", encoding="utf-8") as fh:
        fh.write(textwrap.dedent(f"""
            import sys
            if "memory.embed_daemon" in " ".join(sys.orig_argv) and "--detach" not in sys.orig_argv:
                import os, time
                import memory.embed_mlx as E
                E.unavailable_reason = lambda model: None

                def note_load():
                    with open({loads!r}, "a") as fh:
                        fh.write(f"{{os.getpid()}} {{time.time()}}\\n")
        """) + textwrap.indent(textwrap.dedent(body), "    ") + "\n    E._MLXEmbedder = Model\n")
    monkeypatch.setattr(D, "SPAWN_ARGS", [])
    monkeypatch.setenv("PYTHONPATH", site)
    return loads


def _lines(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read().splitlines()
    except OSError:
        return []


_FAILS_EVERY_PASS = f"""
    class Model:
        load_ms = resident_bytes = None
        def __init__(self, *a):
            note_load()
        def embed(self, texts):
            raise RuntimeError({_METAL!r})
        query_embed = embed
"""
_LOAD_RAISES = f"""
    class Model:
        def __init__(self, *a):
            note_load()
            raise RuntimeError({_METAL!r})
"""
_DIES_LOADING = """
    class Model:
        def __init__(self, *a):
            note_load()
            os.kill(os.getpid(), 9)
"""


# --------------------------------------------------------------------------- #
# The cause: a daemon is a new program, not a fork
# --------------------------------------------------------------------------- #
def test_detach_launches_a_new_program_and_never_forks_this_one(sock, monkeypatch):
    started: list = []
    monkeypatch.setattr(os, "fork", lambda: pytest.fail("a forked daemon cannot reach Metal's compiler"))
    monkeypatch.setattr(D.subprocess, "Popen", lambda cmd, **kw: started.append((cmd, kw)))
    assert D.main(["--socket", sock, "--fake", "--detach"]) == 0
    (cmd, kw), = started
    assert cmd == [sys.executable, "-m", "memory.embed_daemon", "--socket", sock, "--fake"]
    assert kw["start_new_session"] is True  # it outlives the session that started it
    assert not os.path.exists(sock[:-5] + ".lock")  # the launcher itself is no daemon


_JIT = """
    import random
    import numpy as np
    import mlx.core as mx

    class Model:
        load_ms = resident_bytes = None
        def __init__(self, *a):
            note_load()
        def embed(self, texts):
            n = random.randrange(1, 2**30)  # a kernel no cache has seen
            k = mx.fast.metal_kernel(name=f"hippo_probe_{n}", input_names=["a"], output_names=["o"],
                                     source=f"uint i = thread_position_in_grid.x; o[i] = a[i] + {n}.0f;")
            out = k(inputs=[mx.zeros((4,))], grid=(4, 1, 1), threadgroup=(4, 1, 1),
                    output_shapes=[(4,)], output_dtypes=[mx.float32])[0]
            mx.eval(out)
            return iter([np.array(out) for _ in texts])
        query_embed = embed
"""


def test_a_spawned_daemon_can_compile_a_metal_kernel(sock, monkeypatch):
    """The reproduction: a tiny kernel, no model weights. Needs a Metal device, so it skips on
    CI's Linux and inside a sandbox."""
    here = "import mlx.core as mx\nimport os, time\ndef note_load(): pass\n" + textwrap.dedent(_JIT)
    plain = subprocess.run([sys.executable, "-c", here + "\nlist(Model().embed(['a']))"], capture_output=True)
    if plain.returncode:
        pytest.skip("no MLX with a Metal device in this process")
    _daemon_model(monkeypatch, _JIT)
    vec, = D.DaemonEmbedder(_SPACE, _DIM).query_embed(["zebra"])
    assert vec.shape == (4,)


# --------------------------------------------------------------------------- #
# The storm: many sessions, one model that cannot run
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("model", [_FAILS_EVERY_PASS, _LOAD_RAISES, _DIES_LOADING],
                         ids=["fails-every-pass", "load-raises", "dies-loading"])
def test_many_sessions_do_not_restart_a_model_that_cannot_run(sock, monkeypatch, model):
    """Ten sessions build and ask at once for six seconds, each with a client of its own. Two
    starts are allowed (the first failure is retried at once), then nobody starts another."""
    loads = _daemon_model(monkeypatch, model)
    stop = time.monotonic() + 6.0
    outcomes: list = []

    def session():
        emb = object.__new__(D.DaemonEmbedder)
        emb.model_id, emb.dim, emb.space, emb.path, emb.alive = _SPACE, _DIM, _SPACE, sock, False
        while time.monotonic() < stop:
            try:
                if not emb.alive:
                    emb.revive()
                outcomes.append(list(emb.embed(["a memory"])))
            except Exception as exc:
                outcomes.append(exc)
            time.sleep(0.05)

    threads = [threading.Thread(target=session) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    pids = {line.split()[0] for line in _lines(loads)}
    assert 1 <= len(pids) <= 2, f"{len(pids)} daemons loaded the model"
    assert all(isinstance(o, Exception) for o in outcomes)
    rec = hold.held(sock)
    assert rec is not None and rec["streak"] == 2 and 45 < rec["until"] - time.time() <= 60
    assert ("No such process" in rec["error"]) == (model is not _DIES_LOADING)  # all of it, or a crash
    t0 = time.monotonic()
    with pytest.raises(hold.Held, match="failed 2 starts in a row"):
        D.ensure(sock)
    assert time.monotonic() - t0 < 1.0  # said at once: nothing is spawned and nothing waited for


def test_the_next_start_after_the_wait_is_one_and_its_failure_doubles_it(sock, monkeypatch):
    loads = _daemon_model(monkeypatch, _FAILS_EVERY_PASS)
    _record(sock, streak=2, until=time.time() - 1)  # the 60 s are over
    emb = D.DaemonEmbedder(_SPACE, _DIM)
    for _ in range(D._BROKEN_AFTER):
        with pytest.raises(B.DenseUnavailable):
            list(emb.query_embed(["zebra"]))
    assert _wait(lambda: D.ping(sock, timeout=0.3) is None)
    rec = hold.held(sock)
    assert rec["streak"] == 3 and 110 < rec["until"] - time.time() <= 120 and len(_lines(loads)) == 1


def test_a_daemon_spawned_before_the_failure_was_known_loads_nothing(sock, monkeypatch):
    """Ten sessions can spawn in the same instant; the rest wait for the first one's lock."""
    loads = _daemon_model(monkeypatch, _FAILS_EVERY_PASS)
    _record(sock)
    D.spawn(sock)  # past ensure's check, as a rival already on its way is
    time.sleep(1.5)
    assert D.ping(sock) is None and _lines(loads) == [] and hold.read(sock)["streak"] == 3


def test_a_model_that_works_leaves_no_record(sock, monkeypatch):
    monkeypatch.setattr(D, "SPAWN_ARGS", ["--fake"])
    emb = D.DaemonEmbedder(_SPACE, _DIM)
    assert hold.read(sock)["trying"] == emb.daemon_pid and hold.held(sock) is None  # on trial, not held
    list(emb.query_embed(["zebra"]))
    assert not os.path.exists(hold.path_for(sock))


# --------------------------------------------------------------------------- #
# The record's own rules
# --------------------------------------------------------------------------- #
def test_the_wait_doubles_from_a_minute_to_an_hour(monkeypatch):
    monkeypatch.delenv(hold.HOLD_ENV, raising=False)
    assert [hold.hold_seconds(n) for n in range(10)] == [0, 0, 60, 120, 240, 480, 960, 1920, 3600, 3600]
    assert hold.hold_seconds(10_000) == 3600
    for junk in ("0", "-5", "off", "nan"):  # there is no switch that brings the storm back
        monkeypatch.setenv(hold.HOLD_ENV, junk)
        assert hold.hold_seconds(2) == 60


def test_an_hour_of_work_forgets_the_failures_and_a_minute_does_not(sock, monkeypatch):
    now = [time.time()]
    monkeypatch.setattr(hold.time, "time", lambda: now[0])
    _record(sock, streak=4, until=now[0] - 1)
    trial = hold.Trial(sock)
    assert trial.begin() and hold.read(sock)["streak"] == 5
    trial.worked()
    assert hold.held(sock) is None and hold.failing(sock) is None and hold.read(sock)["streak"] == 4
    now[0] += 60
    assert trial.failed("again") == hold.hold_seconds(5) and hold.held(sock)["streak"] == 5
    now[0] += 3601
    trial = hold.Trial(sock)
    assert trial.begin()
    trial.worked()
    now[0] += 3600
    assert trial.failed("after an hour's work") == 0 and hold.read(sock)["streak"] == 1


def test_a_start_nobody_asked_anything_of_settles_nothing(sock):
    trial = hold.Trial(sock)
    assert trial.begin() and hold.read(sock)["trying"] == os.getpid()
    trial.leave()
    assert hold.read(sock) == {}
    before = _record(sock, until=time.time() - 1)
    trial = hold.Trial(sock)
    assert trial.begin()
    trial.leave()
    assert hold.read(sock) == before


def test_a_crashed_daemons_pid_in_use_by_another_program_does_not_lift_the_wait(sock):
    _record(sock, trying=os.getpid())  # alive, and not a daemon
    assert hold.held(sock) is None  # a session cannot tell, so it may spawn
    assert hold.Trial(sock).begin() is False  # the spawned daemon holds the lock, so it can
    assert hold.held(sock)["trying"] == 0  # and says so for every session


@pytest.mark.parametrize("text", ["", "{", "[]", '{"streak": 9}', '{"streak": "x", "until": 1, "at": 1}'])
def test_a_record_that_cannot_be_read_holds_nothing(sock, text):
    with open(hold.path_for(sock), "w", encoding="utf-8") as fh:
        fh.write(text)
    assert hold.held(sock) is None and hold.failing(sock) is None and hold.Trial(sock).begin() is True


def test_a_clock_set_back_does_not_hold_the_model_for_years(sock):
    _record(sock, until=time.time() + 10 * hold.MAX_HOLD_S)
    assert hold.held(sock) is None


# --------------------------------------------------------------------------- #
# The sessions meanwhile: lean, quiet, and back when the wait is over
# --------------------------------------------------------------------------- #
@pytest.fixture
def warm(sock, project, monkeypatch):  # noqa: F811
    """A session on high whose shared daemon is being held back. ``project`` moves the data
    dir, so the socket is resolved again."""
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", os.path.dirname(os.path.dirname(sock)))
    monkeypatch.setenv("HIPPO_RETRIEVAL_PROFILE", "high")
    monkeypatch.setattr(D, "SPAWN_ARGS", ["--fake"])
    monkeypatch.setattr(E, "unavailable_reason", lambda model: None)
    for allow in (True, False):
        B._MODEL_CACHE[(B.DEFAULT_MODEL, allow)] = _FakeLean()
    E._LOADED.clear()
    H._reset_for_tests()
    B.build_index(project["md"], project["idx"])
    yield project
    H._reset_for_tests()
    E._LOADED.clear()


def test_a_session_opened_during_the_wait_is_lean_and_high_comes_back_after_it(sock, warm, monkeypatch):
    spawned: list = []
    real = D.spawn
    monkeypatch.setattr(D, "spawn", lambda path: spawned.append(path) or real(path))
    _record(sock)
    assert "zebra_deploy_runbook" in _serve_warm("s1", "p1")
    assert _wait(lambda: H.status().get("status") == "held")
    assert "failed 3 starts in a row" in H.status()["reason"]
    assert "zebra_deploy_runbook" in _serve_warm("s2", "p2")
    assert _heartbeat("s2")["high"]["engaged"] is False and spawned == []
    _record(sock, until=time.time() - 1)  # the wait is over, and whatever was wrong is not
    assert "zebra_deploy_runbook" in _serve_warm("s3", "p3")  # not remembered as a failed load
    assert _wait(lambda: H.status().get("status") == "ready") and len(spawned) == 1
    _wait_fresh(warm)
    assert "zebra_deploy_runbook" in _serve_warm("s4", "p4")
    assert _heartbeat("s4")["high"]["engaged"] is True


def test_an_idle_session_neither_spawns_nor_rewrites_its_twin_during_the_wait(sock, warm, monkeypatch):
    """What kept the loop going overnight: the thread's own 30 s tick, in sessions nobody was
    using, found the twin behind, met a dead daemon and brought it back."""
    emb = D.DaemonEmbedder(_SPACE, _DIM)
    E._LOADED[_SPACE] = emb
    os.kill(emb.daemon_pid, signal.SIGKILL)
    assert _wait(lambda: D.ping(sock, timeout=0.3) is None)
    _record(sock)
    assert emb.alive  # this session has not noticed
    monkeypatch.setattr(D, "spawn", lambda path: pytest.fail("an idle session started a daemon"))
    monkeypatch.setattr(B, "build_index", lambda *a, **kw: pytest.fail("a build with no model to ask"))
    assert H.refresh_tier(warm["md"], warm["idx"], _SPACE) is False and emb.alive is False


def test_a_reranker_refused_during_the_wait_is_not_remembered_as_failed(sock, monkeypatch):
    monkeypatch.setattr(R, "unavailable_reason", lambda model: None)
    monkeypatch.setattr(D, "SPAWN_ARGS", ["--fake"])
    R._reset_for_tests()
    try:
        _record(sock)
        with pytest.raises(R.RerankUnavailable, match="failed 3 starts in a row"):
            R.reranker(R.WARM_MODEL)
        assert R.status(R.WARM_MODEL) == {}
        os.unlink(hold.path_for(sock))
        assert R.reranker(R.WARM_MODEL).alive
    finally:
        R._reset_for_tests()


def test_a_build_whose_model_fails_keeps_the_rows_the_twin_already_holds(fakes, project, monkeypatch):  # noqa: F811
    """One changed memory and a dead model used to write the twin back empty: five projects'
    twins, 5,838 rows, were found that way on 2026-12-27."""
    with E.using_space(_SPACE):
        before = B.build_index(project["md"], project["high"], allow_download=True)
        assert before["dense_ready"] and before["model"] == _SPACE
        with open(os.path.join(project["md"], "llama_new.md"), "w", encoding="utf-8") as fh:
            fh.write("---\nname: llama_new\ndescription: a new llama fact\n---\nllama llama\n")

        def boom(self, texts):
            raise RuntimeError(_METAL)

        monkeypatch.setattr(type(E._LOADED[_SPACE]), "embed", boom)
        after = B.build_index(project["md"], project["high"], allow_download=True)
    held = [e["name"] for e in after["entries"] if e["row"] is not None]
    assert after["dense_ready"] is False and after["model"] == _SPACE  # not served, and resumable
    assert sorted(held) == sorted(e["name"] for e in before["entries"])
    assert np.load(os.path.join(project["high"], after["dense_file"])).any()


# --------------------------------------------------------------------------- #
# What a person can see: the log and doctor
# --------------------------------------------------------------------------- #
def test_the_log_is_dated_bounded_and_keeps_the_whole_error(sock, monkeypatch):
    log = D.log_path_for(sock)
    with open(log, "w", encoding="utf-8") as fh:
        fh.write("old line\n" * (D._LOG_MAX_BYTES // 9 + 1))
    _daemon_model(monkeypatch, _FAILS_EVERY_PASS)
    emb = D.DaemonEmbedder(_SPACE, _DIM)
    for _ in range(D._BROKEN_AFTER):
        with pytest.raises(B.DenseUnavailable):
            list(emb.query_embed(["zebra"]))
    assert _wait(lambda: any("exiting" in line for line in _lines(log)))
    text = "\n".join(_lines(log))
    assert os.path.getsize(log) < 10_000 and os.path.getsize(log + ".1") > D._LOG_MAX_BYTES
    assert len(re.findall(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d{4} \[hippo-embedd\] pid \d+ ", text, re.M)) == 3
    assert "Connection init failed at lookup with error 3 - No such process" in text


def test_doctor_says_the_daemon_is_held_back_why_and_until_when(sock, monkeypatch):
    monkeypatch.setattr(E, "unavailable_reason", lambda model: None)
    rec = _record(sock)
    meaning, note = H.doctor_meaning("dense lean-model", "high")
    assert "embed daemon not running" in meaning and "starts it" not in meaning
    assert "serving lean" in note and "failed 3 starts in a row" in note and "No such process" in note
    assert time.strftime("%H:%M:%S", time.localtime(rec["until"])) in note and D.log_path_for(sock) in note
    _record(sock, until=time.time() - 1)
    assert "the next warm prompt tries again" in H.doctor_meaning("x", "high")[1]
    _record(sock, streak=1, error=hold.CRASHED, until=time.time() - 1)  # a restart of the Mac
    assert "in a row" not in H.doctor_meaning("x", "high")[1]
