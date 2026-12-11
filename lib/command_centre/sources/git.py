"""Worktrees: branch, dirty count, ahead/behind and last commit for each directory the worktrees_glob matches."""
import glob
import os
import time

from .. import sanitize
from . import Unavailable, block, not_configured, run_cmd, tool_path


def _git(path, *args):
    return run_cmd([tool_path("GIT", "git"), "-C", path] + list(args), timeout=5)


def inspect(path, now):
    branch = _git(path, "branch", "--show-current").strip() or "(detached)"
    dirty = len([ln for ln in _git(path, "status", "--porcelain").splitlines() if ln.strip()])
    ahead = behind = None
    try:
        b, a = _git(path, "rev-list", "--left-right", "--count", "@{upstream}...HEAD").split()
        behind, ahead = int(b), int(a)
    except (Unavailable, ValueError):
        pass
    age = subject = None
    try:
        ts, _, subject = _git(path, "log", "-1", "--format=%ct%x09%s").strip().partition("\t")
        age = max(0, int(now - int(ts)))
    except (Unavailable, ValueError):
        pass
    return {"name": os.path.basename(path.rstrip("/")), "branch": sanitize.mask(branch, 80), "dirty": dirty,
            "ahead": ahead, "behind": behind, "last_commit_age_s": age,
            "last_commit_subject": sanitize.mask(subject) if subject is not None else None}


class WorktreesSource(object):
    def __init__(self, project):
        self.project = project

    def configured(self):
        return bool(self.project.worktrees_glob)

    def poll(self, now=None):
        if not self.configured():
            return not_configured()
        now = now or time.time()
        items = []
        for d in sorted(glob.glob(self.project.worktrees_glob)):
            if os.path.isdir(d) and os.path.exists(os.path.join(d, ".git")):
                try:
                    items.append(inspect(d, now))
                except Unavailable:
                    continue
        return block("ok", items)
