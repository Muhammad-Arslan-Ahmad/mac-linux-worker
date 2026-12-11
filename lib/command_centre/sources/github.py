"""Pull requests through `gh pr list`; sorted into board columns."""
import json
import time

from .. import sanitize
from . import Unavailable, block, not_configured, run_cmd, tool_path

FIELDS = "number,title,state,isDraft,headRefName,updatedAt,mergedAt,mergeable,url"


def column(state, draft, updated_epoch, now):
    if state == "MERGED":
        if updated_epoch is not None and time.strftime("%Y-%m-%d", time.localtime(updated_epoch)) == \
                time.strftime("%Y-%m-%d", time.localtime(now)):
            return "merged_today"
        return "merged"
    if state == "CLOSED":
        return "closed"
    return "draft" if draft else "ready"


def parse_prs(text, now):
    from . import parse_iso
    try:
        data = json.loads(text)
    except ValueError:
        raise Unavailable("bad json from gh")
    if not isinstance(data, list):
        raise Unavailable("unexpected gh output")
    items = []
    for p in data:
        if not isinstance(p, dict) or not isinstance(p.get("number"), int):
            continue
        state = p.get("state") if p.get("state") in ("OPEN", "MERGED", "CLOSED") else "OPEN"
        mergeable = p.get("mergeable") if p.get("mergeable") in ("MERGEABLE", "CONFLICTING") else "UNKNOWN"
        upd = p.get("updatedAt") if isinstance(p.get("updatedAt"), str) else None
        draft = bool(p.get("isDraft"))
        merged_at = p.get("mergedAt") if isinstance(p.get("mergedAt"), str) else None
        items.append({"number": p["number"], "title": sanitize.mask(p.get("title") or ""), "state": state,
                      "draft": draft, "branch": sanitize.mask(p.get("headRefName") or "", 120), "updated_at": upd,
                      "mergeable": mergeable, "column": column(state, draft, parse_iso(merged_at or upd), now),
                      "url": p.get("url") if isinstance(p.get("url"), str) and p["url"].startswith("https://") else None,
                      "review": None})
    return items


class GithubSource(object):
    def __init__(self, project):
        self.project = project

    def configured(self):
        return bool(self.project.github_repo)

    def poll(self, now=None):
        if not self.configured():
            return not_configured(building=[])
        out = run_cmd([tool_path("GH", "gh"), "pr", "list", "--repo", self.project.github_repo, "--state", "all",
                       "--limit", "30", "--json", FIELDS], timeout=15)
        return block("ok", parse_prs(out, now or time.time()), building=[])
