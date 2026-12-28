"""HOT-6's tear scenarios for the crash-fault lane (``tests/test_crash_faults.py``).

Kept beside the lane rather than in it, which sits at its module-size cap. The lane passes in
its own tear machinery (``arm``/``snap``/``assert_unchanged``) and lists what ``scenarios``
returns in ``_SCENARIOS``; ``CRASH_CONTRACT`` there declares the same four sites.
"""

from __future__ import annotations

import os


def scenarios(arm, snap, assert_unchanged):
    """``[((module, function), class, scenario)]`` for the warm-recall write sites."""

    def heartbeat_intact(tmp_path, monkeypatch):
        """A torn heartbeat write is SILENT: the served call still answers, and no partial
        heartbeat lands (the command hook reads a missing one as "spawn")."""
        from memory import recall_warm

        project = str(tmp_path / "proj")
        os.makedirs(os.path.join(project, ".claude", "memory"))
        monkeypatch.setenv("CLAUDE_PROJECT_DIR", project)
        monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(tmp_path / "data"))
        monkeypatch.setattr(recall_warm, "CLAIM_WAIT_S", 0.05)
        recall_warm._SESSIONS.clear()
        arm(monkeypatch, "recall_warm", "_publish")
        try:
            assert recall_warm.serve({"session_id": "s1", "prompt_id": "p1", "prompt": "hi"}) == "{}"
        finally:
            recall_warm._SESSIONS.clear()
        d = os.path.join(str(tmp_path / "data"), "warm")
        assert not [f for f in os.listdir(d) if f.endswith(".server.json")], "absent, never partial"

    def restart_record_detected(tmp_path, monkeypatch, capsys):
        """A torn restart record refuses the start (no record, no limit), says so in the
        daemon's log, and leaves the record before it byte-identical."""
        from memory import embed_daemon_hold as hold

        sock = str(tmp_path / "d.sock")
        with open(hold.path_for(sock), "w", encoding="utf-8") as fh:
            fh.write('{"streak": 3, "until": 1.0, "at": 1.0, "error": "x", "trying": 0, "worked_at": 0}')
        before = snap(hold.path_for(sock))
        arm(monkeypatch, "embed_daemon_hold", "_write")
        assert hold.Trial(sock).begin() is False
        assert_unchanged(before)
        assert "could not write its restart record" in capsys.readouterr().err

    def setup_detected(func):
        def scenario(tmp_path, monkeypatch, capsys):
            """A torn settings write (or the backup before it) exits 1, says nothing was
            changed, and leaves the user's settings byte-identical."""
            from memory import setup_cli

            path = str(tmp_path / "settings.json")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write('{\n  "theme": "dark"\n}\n')
            monkeypatch.setenv("HIPPO_CLAUDE_SETTINGS", path)
            before = snap(path)
            arm(monkeypatch, "setup_cli", func)
            assert setup_cli.main(["--warm", "--yes"]) == 1
            assert_unchanged(before)
            assert "Nothing was changed" in capsys.readouterr().err

        return scenario

    return [
        (("recall_warm", "_publish"), "intact", heartbeat_intact),
        (("embed_daemon_hold", "_write"), "detected", restart_record_detected),
        (("setup_cli", "_apply"), "detected", setup_detected("_apply")),
        (("setup_cli", "_backup"), "detected", setup_detected("_backup")),
    ]
