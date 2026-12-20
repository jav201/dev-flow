"""record_tree.py: judges a stage record in the commit that last changed it (the batch end, END-6). Not a command: end_check imports it.

  fault_at(skill, stage, unit, values) -> "" or ONE reason; it never raises.

Run from the repository root. `values` = {"batch", "inc", "src", "tests"}: plain relative paths, spelled as at every stage.
The record is <batch>/stages/<record name>. The record must be settled: a file of HEAD and equal to it (`unsettled`). Its commit is `git log -1 --format=%H -- <record>`: none is `is in no commit`, a git error is
`the commit of the record cannot be read`. The commit's `batch`, `src` and `tests` (the ones it holds) are extracted with `git archive`
into a temporary folder, one per distinct commit per run, and stage_record.stage_fault judges the record against the files there
(the folder's name is cut from the reason):
a record made before a later edit of its inputs, in a later commit, still passes; one committed together with an edit it did not see fails.
close() removes the folders; call it when the run ends.
"""
import io
import os
import shutil
import subprocess
import tarfile
import tempfile

import stage_record
import stage_spec

_TREES = {}


def _git(*args):
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def _rel(batch, stage, unit):
    return stage_record.record_path(f"{batch}/stages", stage, unit).as_posix()


def in_head(batch, stage, unit):
    """True when the record of <stage> and <unit> is a file of the HEAD commit."""
    return _holds("HEAD", _rel(batch, stage, unit))


def in_work(batch, stage, unit):
    """True when the record of <stage> and <unit> is a file of the work folder."""
    return os.path.isfile(_rel(batch, stage, unit))


def unsettled(rel):
    """-> "" when <rel> is a file of HEAD and equal to it, else ONE reason (a record is settled or it is a gap)."""
    if not _holds("HEAD", rel):
        return "is in no commit: commit the stage's record with its work"
    try:
        code = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], capture_output=True).returncode
    except OSError:
        return "the commit of the record cannot be read"
    if code == 0:
        return ""
    return "differs from its commit: commit the stage's record with its work" if code == 1 else "the commit of the record cannot be read"


def _holds(commit, path):
    try:
        subprocess.run(["git", "cat-file", "-e", f"{commit}:{path}"], capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return False
    return True


def _extract(commit, paths):
    """-> the folder that holds `paths` as they are in <commit> (made once per commit and tuple of paths)."""
    key = (commit, tuple(paths))
    if key not in _TREES:
        tmp = tempfile.mkdtemp(prefix="record-tree-")
        try:
            keep = [p for p in paths if _holds(commit, p)]
            data = _git("archive", "--format=tar", commit, "--", *keep)
            with tarfile.open(fileobj=io.BytesIO(data)) as tar:
                tar.extractall(tmp, filter="data")
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        _TREES[key] = tmp
    return _TREES[key]


def close():
    for tmp in _TREES.values():
        shutil.rmtree(tmp, ignore_errors=True)
    _TREES.clear()


def commit_of(rel):
    """-> (commit, reason): the last commit that changed <rel>."""
    try:
        sha = _git("log", "--no-show-signature", "-1", "--format=%H", "--", rel).decode().strip()
    except (OSError, subprocess.CalledProcessError, UnicodeDecodeError):
        return "", "the commit of the record cannot be read"
    return (sha, "") if sha else ("", "is in no commit: commit the stage's record with its work")


def input_paths(skill, stage, values):
    """-> the batch, source and tests folders and each input template of <stage> filled with values, no path twice; a fault in reading or filling adds no path."""
    paths = [values["batch"], values["src"], values["tests"]]
    try:
        with open(os.path.join(skill, "checks.json"), "rb") as f:
            templates = stage_spec.parse_checks(f.read())["stages"][stage]["inputs"]
        paths += [stage_spec.fill(t, values) for t in templates]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return list(dict.fromkeys(paths))


def fault_at(skill, stage, unit, values):
    rel = _rel(values["batch"], stage, unit)
    commit, why = commit_of(rel)
    why = why or unsettled(rel)
    if why:
        return why
    try:
        tree = _extract(commit, input_paths(skill, stage, values))
    except Exception:
        return f"the commit {commit[:8]} cannot be extracted"
    fault = stage_record.stage_fault(skill, stage, unit, os.path.join(tree, values["batch"], "stages"), values, tree)
    return fault.replace(tree + os.sep, "")
