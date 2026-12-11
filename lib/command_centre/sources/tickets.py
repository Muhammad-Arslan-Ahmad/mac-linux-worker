"""Tickets: `ticket-state list --json`, plus acceptance-criteria counts for active tickets from `show`."""
import json
import os
import re

from .. import sanitize
from . import Unavailable, block, not_configured, run_cmd

CHECKBOX = re.compile(r"^\s*- \[(x|X| )\]")
HEADING = re.compile(r"^(#+)\s*(.*)$")
MAX_TICKETS = 60


def count_ac(text):
    """(done, total) of checkboxes under an Acceptance heading if there is one, else of all checkboxes."""
    lines = text.splitlines()
    section, level = None, None
    for i, ln in enumerate(lines):
        m = HEADING.match(ln)
        if m and "acceptance" in m.group(2).lower():
            level = len(m.group(1))
            section = []
            for nxt in lines[i + 1:]:
                h = HEADING.match(nxt)
                if h and len(h.group(1)) <= level:
                    break
                section.append(nxt)
            break
    pool = section if section is not None else lines
    boxes = [CHECKBOX.match(ln) for ln in pool]
    boxes = [b.group(1) for b in boxes if b]
    if not boxes:
        return None, None
    return len([b for b in boxes if b in ("x", "X")]), len(boxes)


def _s(v, n=200):
    return sanitize.mask(v, n) if isinstance(v, str) else None


class TicketsSource(object):
    def __init__(self, project):
        self.project = project

    def configured(self):
        return bool(self.project.tickets_command)

    def poll(self, now=None):
        if not self.configured():
            return not_configured()
        cmd = self.project.tickets_command
        cwd = self.project.repo_path if self.project.repo_path and os.path.isdir(self.project.repo_path) else None
        out = run_cmd(cmd, timeout=10, cwd=cwd)
        try:
            data = json.loads(out)
        except ValueError:
            raise Unavailable("bad json from tickets command")
        if isinstance(data, dict):
            data = data.get("tickets", [])
        if not isinstance(data, list):
            raise Unavailable("unexpected tickets output")
        items = []
        for t in data[:MAX_TICKETS]:
            if not isinstance(t, dict) or not isinstance(t.get("id"), str):
                continue
            done = total = None
            if t.get("status") == "active" and re.match(r"^[A-Za-z0-9._-]+$", t["id"]):
                try:
                    done, total = count_ac(run_cmd([cmd[0], "show", t["id"]], timeout=8, cwd=cwd))
                except Unavailable:
                    pass
            items.append({"id": _s(t["id"], 60), "title": _s(t.get("title")), "status": _s(t.get("status"), 40),
                          "phase": _s(t.get("phase"), 40), "verify_result": _s(t.get("verify_result"), 40),
                          "next_action": _s(t.get("next_action")), "ac_done": done, "ac_total": total})
        return block("ok", items)
