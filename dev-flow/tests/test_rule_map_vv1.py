"""VV-1 law guard: every Rule Map row in SPEC.md references real checks/scripts, and unchecked rows are exactly the approved C-53 human rules."""
import json
import os
import re
import unittest

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPROVED_UNCHECKED = {"E0-1", "E1-4", "E3-3", "E3-4", "E4-3", "END-5", "RUN-1", "RUN-2"}
SCRIPT_RE = re.compile(r"scripts/[A-Za-z0-9_]+\.py")
TEST_RE = re.compile(r"tests/[A-Za-z0-9_]+\.py")


def _rule_map_rows():
    with open(os.path.join(SKILL, "SPEC.md"), encoding="utf-8") as f:
        lines = f.read().splitlines()
    in_map, rows = False, []
    for line in lines:
        if line.strip() == "## Rule map":
            in_map = True
            continue
        if in_map and line.startswith("## "):
            break
        if in_map and line.startswith("| ") and not line.startswith("| id ") and not line.startswith("|---"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 6:
                rows.append({"id": cells[0], "rule": cells[1], "form": cells[2], "check": cells[3], "case": cells[4], "plan": cells[5]})
    return rows


class RuleMapVV1Test(unittest.TestCase):
    def test_rule_map_scripts_and_unchecked_set_are_closed(self):
        with open(os.path.join(SKILL, "checks.json"), encoding="utf-8") as f:
            cfg = json.load(f)
        check_ids = {c["id"] for s in cfg["stages"].values() for c in s["checks"]}
        rows = _rule_map_rows()
        self.assertGreaterEqual(len(rows), 67)
        unchecked = set()
        for row in rows:
            chk = row["check"]
            if chk.lower().startswith("unchecked"):
                unchecked.add(row["id"])
                self.assertIn("C-53", chk, f"unchecked row {row['id']} must carry C-53 rationale")
                continue
            scripts = SCRIPT_RE.findall(chk)
            tests = TEST_RE.findall(chk)
            referenced_ids = [cid for cid in check_ids if cid in chk]
            self.assertTrue(scripts or tests or referenced_ids, f"checked row {row['id']} names no script, test, or check id")
            for rel in scripts + tests:
                self.assertTrue(os.path.isfile(os.path.join(SKILL, rel)), f"row {row['id']} references missing file {rel}")
        self.assertEqual(unchecked, APPROVED_UNCHECKED)


if __name__ == "__main__":
    unittest.main()
