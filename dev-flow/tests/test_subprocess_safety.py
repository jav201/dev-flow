"""RUN-8 law guard: no script in dev-flow/scripts/ invokes shell=True, os.system, or os.popen."""
import ast
import os
import unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")


class SubprocessSafetyRUN8Test(unittest.TestCase):
    def test_no_shell_true_os_system_or_os_popen_in_scripts(self):
        offences = []
        for name in sorted(os.listdir(SCRIPTS)):
            if not name.endswith(".py"):
                continue
            path = os.path.join(SCRIPTS, name)
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=path)
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                fn = ast.unparse(node.func)
                if fn in ("os.system", "os.popen"):
                    offences.append((name, node.lineno, fn))
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        offences.append((name, node.lineno, f"{fn}(shell=True)"))
        self.assertEqual(offences, [], f"unsafe shell execution found: {offences}")


if __name__ == "__main__":
    unittest.main()
