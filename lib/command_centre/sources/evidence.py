"""Evidence folders for the review panel: newest first, with picture counts, VS Code links and PR matching."""
import glob
import os
import re
import time
from urllib.parse import quote

from .. import sanitize
from . import block, not_configured

MAX_FOLDERS = 12
WALK_CAP = 2000
PICS = (".png", ".jpg", ".jpeg", ".webp")
PR_IN_NAME = re.compile(r"(?i)(?<![a-z])pr[-_]?(\d+)")


def count_pictures(folder):
    n = seen = 0
    for _, _, files in os.walk(folder):
        for f in files:
            seen += 1
            if seen > WALK_CAP:
                return n
            if f.lower().endswith(PICS):
                n += 1
    return n


def pr_number(name):
    m = PR_IN_NAME.search(name)
    return int(m.group(1)) if m else None


def _tokens(s):
    return [t for t in re.split(r"[-_]+", s) if t]


def _tokens_in(needle, hay):
    n = len(needle)
    return n > 0 and any(hay[i:i + n] == needle for i in range(len(hay) - n + 1))


def match_prs(reviews, prs):
    """Fill each review's `pr` (by branch name when the folder name has no pr<N>) and each PR's `review` (newest folder)."""
    by_num = {p["number"]: p for p in prs}
    for r in reviews:
        if r.get("pr") is None:
            name = r["name"].lower()
            for p in sorted(prs, key=lambda x: x["state"] != "OPEN"):
                seg = (p.get("branch") or "").split("/")[-1].lower()
                if len(seg) >= 4 and seg not in ("main", "production", "master") and _tokens_in(_tokens(seg), _tokens(name)):
                    r["pr"] = p["number"]
                    break
        pr = by_num.get(r.get("pr"))
        if pr is not None and pr.get("review") is None:
            pr["review"] = {"name": r["name"], "link": r["link"]}


class EvidenceSource(object):
    def __init__(self, project):
        self.project = project

    def configured(self):
        return bool(self.project.evidence_globs)

    def poll(self, now=None):
        if not self.configured():
            return not_configured()
        now = now or time.time()
        found = {}
        for g in self.project.evidence_globs:
            for d in glob.glob(g):
                if os.path.isdir(d):
                    try:
                        found[os.path.abspath(d)] = os.path.getmtime(d)
                    except OSError:
                        pass
        items = []
        for path, m in sorted(found.items(), key=lambda kv: -kv[1])[:MAX_FOLDERS]:
            name = os.path.basename(path)
            try:
                subs = sorted(x for x in os.listdir(path) if os.path.isdir(os.path.join(path, x)))
            except OSError:
                subs = []
            items.append({"name": sanitize.mask(name, 120), "age_s": max(0, int(now - m)),
                          "pictures": count_pictures(path), "subfolders": [sanitize.mask(s, 60) for s in subs],
                          "link": "vscode://file" + quote(path), "pr": pr_number(name)})
        return block("ok", items)
