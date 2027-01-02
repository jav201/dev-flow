"""Controls for F27: repo-wide canon size bound (16 MiB) vs single-increment record cap (1 MiB) and fail-closed guards."""
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

TESTS = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(TESTS), "scripts")
sys.path.insert(0, TESTS)
sys.path.insert(0, SCRIPTS)
import chain_checks  # noqa: E402
import hostile  # noqa: E402
import toy  # noqa: E402
import toy_full  # noqa: E402

RECORD_CAP = 1048576
CANON_CAP = 16 * 1024 * 1024


def _write(root, rel, text):
    p = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return p


def _write_sized(path, prefix_bytes, total_size, fill=b" "):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pad = total_size - len(prefix_bytes)
    assert pad >= 0
    with open(path, "wb") as f:
        f.write(prefix_bytes)
        if pad:
            f.write(fill * (pad - 1) + b"\n")


def _run(root, script, *args):
    return subprocess.run(
        [sys.executable, "-I", "-B", os.path.join(SCRIPTS, script), *args],
        cwd=root, env=toy.isolated_env(), capture_output=True, text=True, encoding="utf-8",
    )


def _large_canon_bytes(stories=("US-1", "US-2"), reqs=toy.IDS, total_size=1_200_000):
    head = "# Gauge Kit — Canonical Requirements\n\n## User stories\n\n"
    for us in stories:
        head += f"**{us}.** As an operator, I want gauge readings checked.\n\n"
    head += "## Dial & Display\n\n| Id | Requirement | Pass threshold | Negative control |\n|---|---|---|---|\n"
    for rid in reqs:
        head += f"| {rid} | The system shall keep the reading accurate. [{stories[0]}] | >= 1 | mutant changes value |\n"
    head += "\n"
    raw = head.encode("utf-8")
    pad = total_size - len(raw)
    assert pad > 0
    line = b"Detail notes padding for a multi-batch canonical requirements document line.\n"
    repeats, rem = divmod(pad, len(line))
    return raw + (line * repeats) + (b"x" * max(0, rem - 1)) + (b"\n" if rem else b"")


class CanonSizeBoundsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp(prefix="df-f27-")
        self.addCleanup(toy.rmtree_force, tmp)
        self.root = tmp

    def test_hostile_record_fault_caps_validation_and_chunked_read(self):
        self.assertEqual(hostile.MAX_CANON_BYTES, CANON_CAP)
        for bad in (0, -1, True, False, "1024"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                hostile.record_fault(os.path.join(self.root, "any.md"), bad)

        over_1m = os.path.join(self.root, "canon_1200k.md")
        _write_sized(over_1m, b"# Canon\n", 1_200_000)
        self.assertEqual(hostile.record_fault(over_1m), f"exceeds the {RECORD_CAP}-byte size limit")
        self.assertIsNone(hostile.record_fault(over_1m, CANON_CAP))

        at_16m = os.path.join(self.root, "canon_16m.md")
        _write_sized(at_16m, b"# Canon\n", CANON_CAP)
        self.assertIsNone(hostile.record_fault(at_16m, CANON_CAP))

        over_16m = os.path.join(self.root, "canon_over_16m.md")
        _write_sized(over_16m, b"# Canon\n", CANON_CAP + 1)
        self.assertEqual(hostile.record_fault(over_16m, CANON_CAP), f"exceeds the {CANON_CAP}-byte size limit")

        # Multi-chunk st_size==0 overflow control (kills chunk-loop mutants on both POSIX and Windows)
        cap_2m = 2 * RECORD_CAP
        exact_2m = os.path.join(self.root, "pseudo_2m.md")
        over_2m = os.path.join(self.root, "pseudo_2m_plus1.md")
        _write_sized(exact_2m, b"# P\n", cap_2m)
        _write_sized(over_2m, b"# P\n", cap_2m + 1)
        fake_st = os.stat_result((stat.S_IFREG | 0o644, 0, 0, 1, 0, 0, 0, 0, 0, 0))
        with mock.patch.object(hostile.os, "stat", return_value=fake_st):
            self.assertIsNone(hostile.record_fault(exact_2m, cap_2m))
            self.assertEqual(hostile.record_fault(over_2m, cap_2m), f"exceeds the {cap_2m}-byte size limit")

        folder = os.path.join(self.root, "not_a_file")
        os.makedirs(folder)
        self.assertEqual(hostile.record_fault(folder, CANON_CAP), "is not a regular file")

    def test_trace_check_canon_16m_vs_record_1m_and_non_regular(self):
        toy_full.prepared(self.root, ("E0", "E1", "E2", "E3", "E4", "E5"))
        canon_path = os.path.join(self.root, "REQUIREMENTS.md")
        args = (
            "stage_trace.py", "--batch", ".dev-flow", "--",
            "--req", ".dev-flow/*/01-requirements.md", "--stage", "END",
            "--src", "gaugekit", "--tests", "tests",
            "--fixes", ".dev-flow/05-corrections.md", "--canon", "REQUIREMENTS.md", "--counts",
        )
        with open(canon_path, "wb") as f:
            f.write(_large_canon_bytes(total_size=1_200_000))
        res = _run(self.root, *args)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("0 gap(s)", res.stdout)

        # >16 MiB non-UTF-8 canon hits size limit before decode
        _write_sized(canon_path, b"\xff\xfe", CANON_CAP + 1, fill=b"\xff")
        res = _run(self.root, *args)
        self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
        self.assertIn(f"exceeds the {CANON_CAP}-byte size limit", res.stderr)

        # Non-regular canon (directory) fails closed
        os.makedirs(os.path.join(self.root, "canon_dir"))
        res = _run(self.root, *(args[:-2] + ("canon_dir", "--counts")))
        self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
        self.assertIn("is not a regular file", res.stderr)

        # Oversized --fixes (05-corrections.md) and --req (01-requirements.md) still fail at 1 MiB
        with open(canon_path, "wb") as f:
            f.write(_large_canon_bytes(total_size=1_200_000))
        corr = os.path.join(self.root, ".dev-flow", "05-corrections.md")
        _write_sized(corr, b"No failures.\n", RECORD_CAP + 1)
        res = _run(self.root, *args)
        self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
        self.assertIn(f"exceeds the {RECORD_CAP}-byte size limit", res.stderr)
        _write(self.root, ".dev-flow/05-corrections.md", "No failures.\n")
        _write_sized(os.path.join(self.root, ".dev-flow", "inc-1", "01-requirements.md"), toy.REQ.encode("utf-8"), RECORD_CAP + 1)
        res = _run(self.root, *args)
        self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
        self.assertIn(f"exceeds the {RECORD_CAP}-byte size limit", res.stderr)

    def test_canon_check_e1_and_end_bounds_and_broken_symlinks(self):
        _write(self.root, ".dev-flow/v2/inc-1/01-requirements.md", toy.REQ)
        canon_path = os.path.join(self.root, "REQUIREMENTS.md")
        # Known-good >1 MiB canon at E1 (disjoint) and collision detection on >1 MiB canon
        with open(canon_path, "wb") as f:
            f.write(_large_canon_bytes(reqs=("R-OTHER-001",), total_size=1_200_000))
        res = _run(self.root, "canon_check.py", "--stage", "E1", "--canon", "REQUIREMENTS.md", "--batch", ".dev-flow/v2", "--inc", "inc-1")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        with open(canon_path, "wb") as f:
            f.write(_large_canon_bytes(reqs=toy.IDS, total_size=1_200_000))
        res = _run(self.root, "canon_check.py", "--stage", "E1", "--canon", "REQUIREMENTS.md", "--batch", ".dev-flow/v2", "--inc", "inc-1")
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertIn("is already defined in REQUIREMENTS.md", res.stdout)
        res = _run(self.root, "canon_check.py", "--stage", "END", "--canon", "REQUIREMENTS.md", "--batch", ".dev-flow/v2")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        # >16 MiB non-UTF-8 canon fails E1 and END at size cap before decode
        _write_sized(canon_path, b"\xff\xfe", CANON_CAP + 1, fill=b"\xff")
        for stage_args in (
            ("--stage", "END", "--canon", "REQUIREMENTS.md", "--batch", ".dev-flow/v2"),
            ("--stage", "E1", "--canon", "REQUIREMENTS.md", "--batch", ".dev-flow/v2", "--inc", "inc-1"),
        ):
            res = _run(self.root, "canon_check.py", *stage_args)
            self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
            self.assertIn(f"exceeds the {CANON_CAP}-byte size limit", res.stdout)

        # Non-regular canon (directory) fails E1 and END
        os.makedirs(os.path.join(self.root, "canon_dir"))
        for stage_args in (
            ("--stage", "END", "--canon", "canon_dir", "--batch", ".dev-flow/v2"),
            ("--stage", "E1", "--canon", "canon_dir", "--batch", ".dev-flow/v2", "--inc", "inc-1"),
        ):
            res = _run(self.root, "canon_check.py", *stage_args)
            self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
            self.assertIn("is not a regular file", res.stdout)

        # Broken symlink canon fails E1 and END (kills canon_check.py:190 or os.path.islink mutant)
        if hasattr(os, "symlink"):
            broken = os.path.join(self.root, "broken_canon.md")
            try:
                os.symlink(os.path.join(self.root, "no_such_target.md"), broken)
            except OSError:
                broken = None
            if broken:
                try:
                    for stage_args in (
                        ("--stage", "E1", "--canon", "broken_canon.md", "--batch", ".dev-flow/v2", "--inc", "inc-1"),
                        ("--stage", "END", "--canon", "broken_canon.md", "--batch", ".dev-flow/v2"),
                    ):
                        res = _run(self.root, "canon_check.py", *stage_args)
                        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
                        self.assertIn("cannot be read", res.stdout)
                finally:
                    os.unlink(broken)

        # Oversized 01-requirements.md fails at 1 MiB in both E1 and END
        with open(canon_path, "wb") as f:
            f.write(_large_canon_bytes(reqs=toy.IDS, total_size=1_200_000))
        _write_sized(os.path.join(self.root, ".dev-flow", "v2", "inc-1", "01-requirements.md"), toy.REQ.encode("utf-8"), RECORD_CAP + 1)
        for stage_args in (
            ("--stage", "E1", "--canon", "REQUIREMENTS.md", "--batch", ".dev-flow/v2", "--inc", "inc-1"),
            ("--stage", "END", "--canon", "REQUIREMENTS.md", "--batch", ".dev-flow/v2"),
        ):
            res = _run(self.root, "canon_check.py", *stage_args)
            self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
            self.assertIn(f"exceeds the {RECORD_CAP}-byte size limit", res.stdout)

    def test_chain_checks_and_end_check_fail_closed_across_hostile_and_large_canons(self):
        toy_full.prepared(self.root, ("E0", "E1", "E2", "E3", "E4", "E5"))
        canon_path = os.path.join(self.root, "REQUIREMENTS.md")
        old_cwd = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, old_cwd)

        # >1 MiB canon missing US-2 fails; with US-1 & US-2 passes (including wired end_check.py)
        with open(canon_path, "wb") as f:
            f.write(_large_canon_bytes(stories=("US-1",), total_size=1_200_000))
        gaps = chain_checks.canon_extra_gaps(".dev-flow", ["inc-1"], "REQUIREMENTS.md")
        self.assertTrue(any("missing batch story US-2" in g for g in gaps), gaps)

        with open(canon_path, "wb") as f:
            f.write(_large_canon_bytes(stories=("US-1", "US-2"), total_size=1_200_000))
        self.assertEqual(chain_checks.canon_extra_gaps(".dev-flow", ["inc-1"], "REQUIREMENTS.md"), [])
        res = _run(self.root, "end_check.py", "--codewire", toy_full.standin(), "--canon", "REQUIREMENTS.md", "--src", "gaugekit", "--tests", "tests", ".dev-flow")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        # >16 MiB, directory, non-UTF-8 binary, broken symlink, and FIFO all fail closed
        _write_sized(canon_path, _large_canon_bytes(total_size=2048), CANON_CAP + 1)
        gaps = chain_checks.canon_extra_gaps(".dev-flow", ["inc-1"], "REQUIREMENTS.md")
        self.assertTrue(any(f"exceeds the {CANON_CAP}-byte size limit" in g for g in gaps), gaps)

        os.makedirs(os.path.join(self.root, "dir_canon"))
        gaps = chain_checks.canon_extra_gaps(".dev-flow", ["inc-1"], "dir_canon")
        self.assertTrue(any("is not a regular file" in g for g in gaps), gaps)

        bad_utf8 = os.path.join(self.root, "bad_utf8.md")
        with open(bad_utf8, "wb") as f:
            f.write(b"\xff\xfe\x00invalid")
        gaps = chain_checks.canon_extra_gaps(".dev-flow", ["inc-1"], "bad_utf8.md")
        self.assertTrue(any("is not valid UTF-8" in g for g in gaps), gaps)

        if hasattr(os, "symlink"):
            broken = os.path.join(self.root, "broken_end.md")
            try:
                os.symlink(os.path.join(self.root, "missing_end.md"), broken)
            except OSError:
                broken = None
            if broken:
                try:
                    gaps = chain_checks.canon_extra_gaps(".dev-flow", ["inc-1"], "broken_end.md")
                    self.assertTrue(any("cannot be read" in g for g in gaps), gaps)
                finally:
                    os.unlink(broken)
        if hasattr(os, "mkfifo"):
            fifo = os.path.join(self.root, "fifo_canon.md")
            os.mkfifo(fifo)
            gaps = chain_checks.canon_extra_gaps(".dev-flow", ["inc-1"], "fifo_canon.md")
            self.assertTrue(any("is not a regular file" in g for g in gaps), gaps)


if __name__ == "__main__":
    unittest.main()
