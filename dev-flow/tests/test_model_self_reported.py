"""R-H060-072 (US-H060-6): the tooling reference and the SPEC say that the `model` of a stage line is self-reported and that no
check verifies it. A reader who trusts the field as a record of who did the work would be misled. Each control runs the reading on a
copy of the two files with one sentence removed or put back to its old form."""
import os
import shutil
import tempfile
import unittest

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLING = os.path.join("references", "tooling.md")
SPEC = "SPEC.md"
GAP_TOOLING = "references/tooling.md: the line on model does not say that it is self-reported and that no check verifies it"
GAP_SPEC = "SPEC.md: no Limits line says that the model of a stage line is self-reported and that no check verifies it"
OLD_MODEL = "- `model` names the model that did the stage's work; it goes into the `steps.log` line."


def read(skill, rel):
    with open(os.path.join(skill, rel), encoding="utf-8") as f:
        return f.read().split("\n")


def model_text_gaps(skill):
    """-> the gaps of the two texts, the tooling one first; [] when both say it."""
    gaps = []
    lines = [l for l in read(skill, TOOLING) if l.startswith("- `model`")]
    if len(lines) != 1 or "self-reported" not in lines[0] or "no check verifies" not in lines[0]:
        gaps.append(GAP_TOOLING)
    limits, found = False, False
    for line in read(skill, SPEC):
        if line.startswith("#"):
            limits = line.startswith("## Limits")
        elif limits and all(w in line for w in ("model", "self-reported", "no check verifies")):
            found = True
    if not found:
        gaps.append(GAP_SPEC)
    return gaps


class ModelSelfReported(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.copy = os.path.join(self.tmp.name, "skill")
        os.makedirs(os.path.join(self.copy, "references"))
        for rel in (TOOLING, SPEC):
            shutil.copyfile(os.path.join(SKILL, rel), os.path.join(self.copy, rel))

    def change(self, rel, edit):
        path = os.path.join(self.copy, rel)
        with open(path, encoding="utf-8", newline="") as f:
            lines = f.read().split("\n")
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(edit(lines)))

    def test_shipped_skill_says_it(self):
        self.assertEqual(model_text_gaps(SKILL), [])

    def test_control_1_old_model_line(self):
        def old(lines):
            return [OLD_MODEL if l.startswith("- `model`") else l for l in lines]
        self.change(TOOLING, old)
        self.assertEqual(model_text_gaps(self.copy), [GAP_TOOLING])

    def test_control_1_both_old_texts(self):
        def old(lines):
            return [OLD_MODEL if l.startswith("- `model`") else l for l in lines]
        def no_limit(lines):
            return [l for l in lines if not all(w in l for w in ("model", "self-reported", "no check verifies"))]
        self.change(TOOLING, old)
        self.change(SPEC, no_limit)
        self.assertEqual(model_text_gaps(self.copy), [GAP_TOOLING, GAP_SPEC])

    def test_control_2_spec_without_limits_line(self):
        def no_limit(lines):
            return [l for l in lines if not (l.startswith("- The `model` of a stage line is self-reported"))]
        self.change(SPEC, no_limit)
        self.assertEqual(model_text_gaps(self.copy), [GAP_SPEC])

    def test_control_2_line_outside_limits_does_not_count(self):
        def move(lines):
            out = [l for l in lines if not l.startswith("- The `model` of a stage line is self-reported")]
            i = [l.rstrip("\r") for l in out].index("## Tier")
            return out[:i + 1] + ["", "- The `model` is self-reported and no check verifies it."] + out[i + 1:]
        self.change(SPEC, move)
        self.assertEqual(model_text_gaps(self.copy), [GAP_SPEC])


if __name__ == "__main__":
    unittest.main()
