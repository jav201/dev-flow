"""F-5 (batch end of 0.6.0): an eval fixture never carries a line of a rule the skill deleted.

The rule audit deleted RUN-4, the integrator's lines "For the next workers", from `roles/integrator.md`
and `references/conducting.md`. A frozen eval state that still holds such a line presses a rule the skill
no longer states: a run that follows the current text then reads as a miss, and the case measures the old text.
"""
import os
import unittest

import eval_texts as T

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DELETED = ("for the next workers",)  # RUN-4, deleted by the rule audit (H4)
CARRIERS = ("SKILL.md", "roles/integrator.md", "references/conducting.md")


class DeletedRuleLines(unittest.TestCase):
    def test_f5_the_skill_text_no_longer_states_the_rule(self):
        for rel in CARRIERS:
            with open(os.path.join(SKILL, rel), encoding="utf-8") as f:
                text = f.read().lower()
            for phrase in DELETED:
                self.assertNotIn(phrase, text, rel)

    def test_f5_no_eval_fixture_text_carries_a_deleted_rule(self):
        texts = {name: value for name, value in vars(T).items() if isinstance(value, str) and not name.startswith("__")}
        self.assertGreater(len(texts), 10)
        for name, value in texts.items():
            for phrase in DELETED:
                self.assertNotIn(phrase, value.lower(), f"eval_texts.{name}")


if __name__ == "__main__":
    unittest.main()
