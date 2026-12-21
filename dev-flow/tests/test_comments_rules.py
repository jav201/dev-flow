"""Unit tests for comments_rules: extract_comments, classify_comment, and file_findings."""
import os
import sys
import unittest

SCRIPTS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "scripts"))


def _rules():
    if SCRIPTS not in sys.path:
        sys.path.insert(0, SCRIPTS)
    import comments_rules
    return comments_rules


class ExtractComments(unittest.TestCase):
    def test_strings_ignored(self):
        """R-C061-005/1: hash characters inside single-line and multiline strings yield no comments."""
        R = _rules()
        samples = (
            b's = """\n# not a comment\n"""\n',
            b"a = '# single'\nb = \"# double\"\nc = r'# raw'\nd = f'# {a}'\n",
        )
        for data in samples:
            with self.subTest(data=data[:20]):
                self.assertEqual(R.extract_comments(data), ([], ""))

    def test_bom_and_crlf(self):
        """R-C061-005/2 and R-C061-005/3: UTF-8 BOM and valid CRLF decode and extract exact positions."""
        R = _rules()
        line = "x = 1  # R-C061-001"
        comments, fault = R.extract_comments((line + "\r\n").encode("utf-8"))
        self.assertEqual((comments, fault), ([(1, line.index("#"), "# R-C061-001")], ""))

        shebang = "#!/usr/bin/env python3"
        bom_data = b"\xef\xbb\xbf" + (shebang + "\nx = 1\n").encode("utf-8")
        self.assertEqual(R.extract_comments(bom_data), ([(1, 0, shebang)], ""))
        self.assertEqual(R.classify_comment(1, 0, shebang), "allowed")

    def test_codec_cookies_not_invoked(self):
        """R-C061-005/4: PEP 263 cookies (rot_13, cp037, utf-16) are never invoked during tokenization."""
        R = _rules()
        for codec in ("rot_13", "cp037", "utf-16"):
            with self.subTest(codec=codec):
                line1 = f"# coding: {codec}"
                line2 = "x = 1  # prose"
                data = f"{line1}\n{line2}\n".encode("utf-8")
                expected = [(1, 0, line1), (2, line2.index("#"), "# prose")]
                self.assertEqual(R.extract_comments(data), (expected, ""))

    def test_hostile_bytes_and_syntax(self):
        """R-C061-004/4, /5, /6, /7: NUL, bare CR, bad UTF-8, unclosed syntax, and ERRORTOKEN fail closed."""
        R = _rules()
        cases = (
            ("nul", b"x = 1\x00\n", "contains NUL byte"),
            ("bare_cr_smuggle", b"x = 1  # R-C061-001\r# smuggled\n", "contains bare CR"),
            ("trailing_cr", b"x = 1\r", "contains bare CR"),
            ("invalid_utf8", b"x = '\xff'\n", "is not valid UTF-8"),
            ("unclosed_triple", b's = """\nunclosed\n', "cannot tokenize Python source"),
            ("errortoken", b"x = $\n", "cannot tokenize Python source"),
            ("illegal_qmark", b"x = ?\n", "cannot tokenize Python source"),
            ("illegal_backtick", b"x = `1`\n", "cannot tokenize Python source"),
            ("bad_indent", b"if True:\n    x = 1\n  y = 2\n", "cannot tokenize Python source"),
        )
        for name, data, reason in cases:
            with self.subTest(case=name):
                self.assertEqual(R.extract_comments(data), ([], reason))


class ClassifyComment(unittest.TestCase):
    def test_req_tags_allowed(self):
        """R-C061-006/1 and R-C061-006/2: canonical R/HLR/LLR tags with optional req: prefix are allowed."""
        R = _rules()
        valid = (
            "# R-C061-001",
            "# R-C061-001, R-CORE-002, R-3",
            "# req: HLR-1.2 LLR-CORE-003",
            "# REQ: LLR-3.4.1",
            "# R-1, HLR-2.3.4",
        )
        for text in valid:
            with self.subTest(text=text):
                self.assertEqual(R.classify_comment(20, 4, text), "allowed")

    def test_req_tags_reject_prose_and_ctrl(self):
        """R-C061-006/3, /4, /5, /6: lowercase/uppercase prose, trailing/leading prose, bare req:, tabs, and ctrl/format chars fail."""
        R = _rules()
        bad = (
            "# HLR-todo-fix-this",
            "# R-foo-bar",
            "# R-DO-NOT-REMOVE-THIS-HACK-1",
            "# req: R-FIXME-LATER-2, HLR-SEE-NOTE-3",
            "# R-C061-001 increment counter",
            "# see R-C061-001",
            "# req:",
            "#\tR-C061-001",
            "# R-C061-001\u202e",
            "# R-C061-001\u200b",
            "# R-C061-001\x1b",
            "# R-C061-001\x08",
        )
        for text in bad:
            with self.subTest(text=repr(text)):
                self.assertEqual(R.classify_comment(20, 4, text), "DISALLOWED")

    def test_shebang_and_cookie(self):
        """R-C061-007/1, /2, /3: shebang and PEP 263 cookie position, path, and prose bounds."""
        R = _rules()
        allowed = (
            (1, 0, "#!/usr/bin/env python3"),
            (1, 0, "#!/usr/bin/env -S python3 -u"),
            (1, 0, "#!/bin/sh"),
            (1, 0, "# -*- coding: utf-8 -*-"),
            (2, 0, "# -*- coding: utf-8 -*-"),
            (2, 0, "# coding=utf-8"),
        )
        for line, col, text in allowed:
            with self.subTest(allowed=text, line=line):
                self.assertEqual(R.classify_comment(line, col, text), "allowed")

        refused = (
            (2, 0, "#!/usr/bin/env python3"),
            (1, 1, "#!/usr/bin/env python3"),
            (1, 0, "#! TODO refactor module"),
            (1, 0, "#! not a path"),
            (1, 0, "#!/usr/bin/env a b c d"),
            (3, 0, "# -*- coding: utf-8 -*-"),
            (1, 1, "# coding: utf-8"),
            (1, 0, "# coding: utf-8 trailing prose"),
        )
        for line, col, text in refused:
            with self.subTest(refused=text, line=line, col=col):
                self.assertEqual(R.classify_comment(line, col, text), "DISALLOWED")

    def test_spdx_copyright_license_headers(self):
        """R-C061-007/4, /5, /6, /7, /8: SPDX, year-anchored Copyright, and Licensed headers and rejections."""
        R = _rules()
        headers = (
            "# SPDX-License-Identifier: Apache-2.0",
            "# SPDX-License-Identifier: (Apache-2.0 OR MIT)",
            "# SPDX-FileCopyrightText: 2026 Example Corp.",
            "# Copyright 2026 Example Corp.",
            "# Copyright (c) 2024-2026 Example",
            "# Copyright \u00a9 2026 Example",
            "# Licensed under the Apache License 2.0",
        )
        for text in headers:
            for line in (1, 10):
                with self.subTest(header=text, line=line):
                    self.assertEqual(R.classify_comment(line, 0, text), "allowed")
            with self.subTest(header=text, line=11):
                self.assertEqual(R.classify_comment(11, 0, text), "DISALLOWED")
            with self.subTest(header=text, col=1):
                self.assertEqual(R.classify_comment(2, 1, text), "DISALLOWED")

        bad = (
            "# SPDX-License-Identifier: MIT TODO fix",
            "# Copyright notes: narrates loop",
            "# Copyright 2026 \x1b[31mred",
            "# Copyright 2026 Acme\u2028second visual line",
            "# Copyright 2026 Acme\u200bzero width",
            "# SPDX-License-Identifier: MIT\u202e",
            "# Licensed under the MIT\x07",
            "# SPDX-FileCopyrightText: " + "x" * 125,
        )
        for text in bad:
            with self.subTest(bad=repr(text)):
                self.assertEqual(R.classify_comment(2, 0, text), "DISALLOWED")

    def test_disallowed_shapes(self):
        """R-C061-008/1..6: prose, dead code, TODO, control/bidi, chained pragmas, and trailing text."""
        R = _rules()
        bad = (
            "# compute running total",
            "# return old_value + 1",
            "# TODO fix later",
            "# noqa\x1b",
            "# noqa\u202e",
            "# type: ignore\x08",
            "# noqa: E402  # type: ignore",
            "# type: ignore  # noqa: E402",
            "# R-C061-001 extra note",
            "# noqa: E402 because I want to",
        )
        for text in bad:
            with self.subTest(text=repr(text)):
                self.assertEqual(R.classify_comment(12, 4, text), "DISALLOWED")

    def test_pragma_families_and_boundaries(self):
        """R-C061-009/1..8: all seven closed tool-pragma families and boundary rejections."""
        R = _rules()
        self.assertEqual(R.PRAGMA_KINDS, ("NOQA", "TYPE_IGNORE", "PRAGMA", "FMT", "PYLINT", "PYRIGHT", "NOSEC"))
        valid = (
            ("# noqa", "NOQA"),
            ("# NOQA: E402", "NOQA"),
            ("# noqa: E402, F401", "NOQA"),
            ("# type: ignore", "TYPE_IGNORE"),
            ("# type: ignore[arg-type]", "TYPE_IGNORE"),
            ("# type: ignore[arg-type, return-value]", "TYPE_IGNORE"),
            ("# pragma: no cover", "PRAGMA"),
            ("# pragma: no branch", "PRAGMA"),
            ("# fmt: off", "FMT"),
            ("# fmt: on", "FMT"),
            ("# fmt: skip", "FMT"),
            ("# pylint: disable=too-many-locals,unused-argument", "PYLINT"),
            ("# pylint: enable=line-too-long", "PYLINT"),
            ("# pyright: ignore", "PYRIGHT"),
            ("# pyright: ignore[reportGeneralTypeIssues]", "PYRIGHT"),
            ("# nosec", "NOSEC"),
            ("# nosec B101", "NOSEC"),
            ("# nosec: B101, B603", "NOSEC"),
        )
        for text, expected in valid:
            with self.subTest(pragma=text):
                self.assertEqual(R.classify_comment(12, 20, text), expected)

        bad_boundary = (
            "# nosecurity",
            "# nosec trustme",
            "# noqaE402",
            "# noqa:FIXME",
            "# noqa:\tE402",
            "# pragma: no cover extra",
            "# fmt: off now",
            "# pylint: disable=",
            "# pyright: ignore[]",
        )
        for text in bad_boundary:
            with self.subTest(boundary=text):
                self.assertEqual(R.classify_comment(12, 20, text), "DISALLOWED")


class FileFindings(unittest.TestCase):
    def test_added_line_filtering_and_fault(self):
        """R-C061-005/5 and R-C061-004/5: file_findings filters by added lines and surfaces extract faults."""
        R = _rules()
        src = b"# old\nx = 1  # noqa: E402\ny = 2  # prose\n"
        self.assertEqual(
            R.file_findings("pkg/a.py", src, [2, 3]),
            ([("pkg/a.py", 2, "NOQA"), ("pkg/a.py", 3, "DISALLOWED")], 2, 0, ""),
        )
        self.assertEqual(R.file_findings("pkg/a.py", b"# old\nx = 1\n", []), ([], 0, 0, ""))
        self.assertEqual(
            R.file_findings("pkg/a.py", b"#!/usr/bin/env python3\nx = 1  # R-C061-001\n", None),
            ([], 2, 2, ""),
        )
        self.assertEqual(R.file_findings("pkg/a.py", b"x = 1\r# smuggled\n", None), ([], 0, 0, "contains bare CR"))


if __name__ == "__main__":
    unittest.main()
