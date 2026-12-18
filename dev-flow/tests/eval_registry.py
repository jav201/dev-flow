"""eval_registry.py: the build registry of the eval cases, and the three functions that judge it.

BUILDERS maps each eval case folder under the skill's evals folder to the function that builds its starting state in an empty
folder. case_names lists the cases on disk, registry_gaps compares them with the registry, and build_fault builds one case and
says why it did not build, or None. The test module test_eval_registry.py drives them.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eval_canon_state  # noqa: E402
import eval_states  # noqa: E402

EVALS = os.path.join(os.path.dirname(HERE), "evals")


def _state_builder(state):
    return lambda folder: eval_states.build(state, folder)


BUILDERS = {state: _state_builder(state) for state in eval_states.STATES}
BUILDERS["fold-to-canon"] = eval_canon_state.build


def case_names(evals):
    """Sorted names of the folders directly under evals that hold a prompt.md file."""
    return sorted(n for n in os.listdir(evals) if os.path.isfile(os.path.join(evals, n, "prompt.md")))


def registry_gaps(cases, registry):
    """One message per case with no registry entry, then per registry entry with no case, each list sorted by name."""
    gaps = [f"eval case '{n}' has no entry in the build registry" for n in sorted(set(cases) - set(registry))]
    gaps += [f"build registry entry '{n}' names no eval case folder" for n in sorted(set(registry) - set(cases))]
    return gaps


def _has_commit(folder):
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE")}
    env["GIT_CEILING_DIRECTORIES"] = os.path.dirname(os.path.abspath(folder))
    done = subprocess.run(["git", "-C", folder, "rev-parse", "--verify", "-q", "HEAD"], env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    return done.returncode == 0


def build_fault(name, build, folder):
    """Build in the empty folder; the folder itself must then be a repository with a commit. None when it is."""
    head = f"eval case '{name}' did not build: "
    try:
        build(folder)
    except Exception as err:  # noqa: BLE001 - any failure of a builder is the fault to report
        return f"{head}{type(err).__name__}: {err}"
    except SystemExit as err:
        return f"{head}exit {err.code}"
    if not os.path.lexists(os.path.join(folder, ".git")):
        return head + "the folder is not a git repository"
    if not _has_commit(folder):
        return head + "the repository has no commit"
    return None
