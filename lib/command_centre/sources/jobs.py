"""Jobs on the worker: `rrun ls`, filtered by the project's prefix, with filtered, sanitized log tails."""
import os
import re
import threading
import time

from .. import config, sanitize
from . import Unavailable, block, iso, not_configured, parse_iso, run_cmd, tool_path

RECENT_S = 2 * 3600
TAIL = 300
KEEP_LINES = 200
MAX_RESOLVE_PER_POLL = 8
NAME_OK = re.compile(r"^[A-Za-z0-9._-]+$")
LS_LINE = re.compile(r"^(?:(?P<machine>[A-Za-z0-9._-]+)\s+)?(?P<name>\S+)\s+(?P<state>running|stopped|done exit=(?P<exit>\d+))(?:\s+(?P<cmd>.*))?$")
GENERIC_EXIT = re.compile(r"^# exit=(?P<code>\d+)\b")
GENERIC_PASSED = re.compile(r"(?P<passed>\d+) passed")
GENERIC_FAILED = re.compile(r"FAILED")
START_LINE = re.compile(r"^# start (\S+)")
EXIT_DATE = re.compile(r"^# exit=\d+ (\S+)")

_ls_lock = threading.Lock()
_ls_cache = {"at": 0.0, "host": None, "text": ""}


def rrun_cmd():
    return tool_path("RRUN", os.path.join(config.BIN_DIR, "rrun"))


def _env(host):
    """RHOST=host limits rrun to one worker; host None means every worker in machines.conf."""
    env = dict(os.environ)
    env.pop("RHOST", None)
    if host:
        env["RHOST"] = host
    return env


def ls_text(host, max_age=8.0):
    """`rrun ls` output, shared by all sources so the worker is asked at most once per few seconds."""
    with _ls_lock:
        if _ls_cache["host"] == host and time.time() - _ls_cache["at"] < max_age:
            return _ls_cache["text"]
        text = run_cmd([rrun_cmd(), "ls"], timeout=8, env=_env(host))
        _ls_cache.update({"at": time.time(), "host": host, "text": text})
        return text


def parse_ls(text):
    """[{name, state: running|done|stopped, exit}] from `rrun ls` output."""
    out = []
    for line in text.splitlines():
        m = LS_LINE.match(line.strip())
        if not m:
            continue
        s = m.group("state")
        out.append({"name": m.group("name"), "machine": m.group("machine"),
                    "state": "done" if s.startswith("done") else s,
                    "exit": int(m.group("exit")) if m.group("exit") is not None else None})
    return out


def analyse_log(text, patterns):
    """Read a job log. Returns facts plus `lines`: only lines that match the patterns or the generic defaults."""
    text = sanitize.strip_ansi(text)
    all_lines = text.splitlines()
    start = finish = None
    for ln in all_lines[:6]:
        m = START_LINE.match(ln)
        if m:
            start = parse_iso(m.group(1))
            break
    for ln in reversed(all_lines[-6:]):
        m = EXIT_DATE.match(ln)
        if m:
            finish = parse_iso(m.group(1))
            break
    stage = step = verdict = None
    exit_stage = None
    passed = None
    failed_checks = []
    kept = []
    for ln in all_lines[-TAIL:]:
        keep = False
        for rx in patterns["stage"]:
            m = rx.search(ln)
            if m:
                stage = (m.groupdict().get("stage") or stage)
                step = None
                keep = True
        for rx in patterns["step"]:
            m = rx.search(ln)
            if m:
                step = m.groupdict().get("step") or step
                keep = True
        for rx in patterns["result"]:
            m = rx.search(ln)
            if m:
                g = m.groupdict()
                if (g.get("result") or "").upper() == "FAILED" and g.get("check") and g["check"] not in failed_checks:
                    failed_checks.append(g["check"])
                keep = True
        for rx in patterns["exit"]:
            m = rx.search(ln)
            if m:
                exit_stage = m.groupdict().get("stage") or exit_stage
                keep = True
        for rx in patterns["summary"]:
            m = rx.search(ln)
            if m:
                verdict = m.groupdict().get("verdict") or verdict
                keep = True
        m = GENERIC_PASSED.search(ln)
        if m:
            passed = int(m.group("passed"))
            keep = True
        if GENERIC_EXIT.match(ln) or GENERIC_FAILED.search(ln):
            keep = True
        if keep:
            kept.append(sanitize.mask(ln))
    stage = sanitize.mask(stage or exit_stage, 60) or None
    step = sanitize.mask(step, 60) or None
    return {"start": start, "finish": finish, "stage": stage, "step": step, "verdict": verdict,
            "passed": passed, "failed_checks": [sanitize.mask(c, 60) for c in failed_checks], "lines": kept[-KEEP_LINES:]}


def summarize(info, state, code, runtime_s):
    """(result, summary) in plain words."""
    if state == "running":
        parts = ["%s check" % sanitize.mask(info["stage"], 60) if info["stage"] else "Running"]
        if info["step"]:
            parts.append("step %s" % sanitize.mask(info["step"], 60))
        if runtime_s is not None:
            parts.append("%d min" % (runtime_s // 60))
        return "running", " · ".join(parts)
    if state == "stopped":
        return "stopped", "Stopped before it finished"
    verdict = (info["verdict"] or "").upper()
    if code == 0 and verdict not in ("INCOMPLETE",):
        return "passed", "PASSED" + (" · %d passed" % info["passed"] if info["passed"] is not None else "")
    if code == 0:
        return "unknown", "INCOMPLETE (see log)"
    what = ", ".join(sanitize.mask(c, 40) for c in info["failed_checks"][:3]) or "exit %s" % code
    return "failed", "FAILED: %s (see log)" % what


class JobsSource(object):
    def __init__(self, project, host):
        self.project = project
        self.host = host
        self.cache = {}  # name -> resolved item for finished jobs (they do not change)

    def configured(self):
        return bool(self.project.job_prefix)

    def _resolve(self, j, now):
        on = ["--on", j["machine"]] if j.get("machine") else []
        text = run_cmd([rrun_cmd(), "log"] + on + [j["name"]], timeout=10, env=_env(self.host))
        info = analyse_log(text, self.project.job_patterns)
        start, finish = info["start"], info["finish"]
        if j["state"] == "running":
            runtime = int(now - start) if start else None
        else:
            runtime = int(finish - start) if start and finish else None
        result, summary = summarize(info, j["state"], j["exit"], runtime)
        return {"name": j["name"], "machine": j.get("machine"), "state": j["state"], "exit": j["exit"], "result": result, "summary": summary,
                "stage": sanitize.mask(info["stage"], 60) or None, "step": sanitize.mask(info["step"], 60) or None,
                "started_at": iso(start), "runtime_s": runtime, "_lines": info["lines"],
                "_start": start, "_finish": finish}

    def poll(self, now=None):
        now = now or time.time()
        if not self.configured():
            return not_configured()
        listed = [j for j in parse_ls(ls_text(self.host)) if j["name"].startswith(self.project.job_prefix)
                  and NAME_OK.match(j["name"])]
        names = {j["name"] for j in listed}
        for n in list(self.cache):
            if n not in names:
                del self.cache[n]
        items, budget = [], MAX_RESOLVE_PER_POLL
        for j in listed:
            c = self.cache.get(j["name"])
            if j["state"] == "running" or c is None or c["state"] != j["state"] or c["exit"] != j["exit"]:
                if j["state"] != "running" and budget <= 0:
                    continue
                if j["state"] != "running":
                    budget -= 1
                try:
                    c = self._resolve(j, now)
                except Unavailable:
                    if c is None:
                        continue
                if j["state"] != "running":
                    self.cache[j["name"]] = c
            if j["state"] == "running":
                items.append(c)
                continue
            ended = c.get("_finish") or c.get("_start")
            if ended is not None and now - ended <= RECENT_S:
                items.append(c)
        items.sort(key=lambda i: (i["state"] != "running", -(i.get("_start") or 0)))
        return block("ok", items)
