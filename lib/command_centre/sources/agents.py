"""Agents: Claude Code session transcripts, read incrementally. Only counters and a safe "now doing" are kept.

Never stored: message text, tool_result text (only a yes/no "running in the background"), file contents, prompts.
"""
import glob
import json
import os
import time

from .. import sanitize
from . import block, iso, not_configured, parse_iso, unavailable

import re
from collections import OrderedDict

MAX_MSGS = 2000
MAX_TOOL_IDS = 500
BG_TOOLS = {"Bash", "Agent", "Task"}
ALWAYS_BG = {"Monitor", "ScheduleWakeup"}
BG_TEXT = re.compile(r"(?i)((running|launched|started|continues? running|moved|sent) (in|to) (the )?background|async agent launched|"
                     r"running in background)")
KILL_TEXT = re.compile(r"(?i)claude code was shutting down")
FAMILIES = ("opus", "sonnet", "haiku")


def model_family(model):
    m = (model or "").lower()
    for f in FAMILIES:
        if f in m:
            return f
    return "other"


def cost_of(i, cw, cr, o):
    return i * 1.0 + cw * 1.25 + cr * 0.1 + o * 5.0


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else 0


def _result_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b.get("text", "") for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


class FileState(object):
    """Counters for one transcript file, advanced from a stored byte offset."""

    def __init__(self, path, roots, repo_path):
        self.path = path
        self.roots = roots
        self.repo_path = repo_path
        self.offset = 0
        self.member_cwd = False
        self.first_ts = None
        self.last_ts = None
        self.model = None
        self.msgs = OrderedDict()  # message id -> (input, cache_write, cache_read, output, day, family)
        self.evicted = [0, 0, 0, 0]  # token counts of messages dropped from `msgs`
        self.tool_names = OrderedDict()  # tool_use id -> tool name (bounded)
        self.pending_bg = False
        self.now_doing = None
        self.stopped_ts = None  # time of a trailing "killed while Claude Code was shutting down" result

    def update(self):
        try:
            size = os.path.getsize(self.path)
        except OSError:
            return
        if size < self.offset:
            self.__init__(self.path, self.roots, self.repo_path)
        if size == self.offset:
            return
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            for raw in f:
                if not raw.endswith(b"\n"):
                    break
                self.offset += len(raw)
                try:
                    obj = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(obj, dict):
                    self._line(obj)

    def _line(self, obj):
        ts = parse_iso(obj.get("timestamp"))
        if ts is not None:
            if self.first_ts is None:
                self.first_ts = ts
            if self.last_ts is None or ts > self.last_ts:
                self.last_ts = ts
        cwd = obj.get("cwd")
        if not self.member_cwd and isinstance(cwd, str):
            self.member_cwd = any(sanitize.inside(cwd, r) for r in self.roots)
        msg = obj.get("message")
        if not isinstance(msg, dict):
            return
        typ = obj.get("type")
        content = msg.get("content")
        if typ in ("assistant", "user"):
            self.stopped_ts = None
        if typ == "assistant":
            self._assistant(obj, msg, content, ts)
        elif typ == "user":
            self._user(content, ts)

    def _assistant(self, obj, msg, content, ts):
        model = msg.get("model")
        if isinstance(model, str) and model and not model.startswith("<"):
            self.model = model
        usage = msg.get("usage")
        mid = msg.get("id") or obj.get("uuid")
        if isinstance(usage, dict) and isinstance(mid, str):
            day = time.strftime("%Y-%m-%d", time.localtime(ts)) if ts else ""
            self.msgs.pop(mid, None)
            self.msgs[mid] = (_int(usage.get("input_tokens")), _int(usage.get("cache_creation_input_tokens")),
                              _int(usage.get("cache_read_input_tokens")), _int(usage.get("output_tokens")),
                              day, model_family(model if isinstance(model, str) else self.model))
            while len(self.msgs) > MAX_MSGS:
                _, old = self.msgs.popitem(last=False)
                for i in range(4):
                    self.evicted[i] += old[i]
        if isinstance(content, list):
            uses = [b for b in content if isinstance(b, dict) and b.get("type") == "tool_use"]
            for u in uses:
                if isinstance(u.get("id"), str) and isinstance(u.get("name"), str):
                    self.tool_names[u["id"]] = u["name"]
            while len(self.tool_names) > MAX_TOOL_IDS:
                self.tool_names.popitem(last=False)
            if uses:
                last = uses[-1]
                name = last.get("name")
                inp = last.get("input") if isinstance(last.get("input"), dict) else {}
                self.now_doing = sanitize.now_doing(name, inp, self.repo_path)
                self.pending_bg = bool(name in ALWAYS_BG or (name in BG_TOOLS and inp.get("run_in_background") is True))

    def _user(self, content, ts=None):
        if isinstance(content, str):
            self.pending_bg = False
            return
        if not isinstance(content, list):
            return
        has_result = False
        for b in content:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "tool_result":
                has_result = True
                if ts is not None and KILL_TEXT.search(_result_text(b.get("content"))):
                    self.stopped_ts = ts
                if self.tool_names.get(b.get("tool_use_id")) in BG_TOOLS and BG_TEXT.search(_result_text(b.get("content"))):
                    self.pending_bg = True
            elif b.get("type") == "text" and not has_result:
                self.pending_bg = False

    def tokens(self):
        t = list(self.evicted)
        for v in self.msgs.values():
            for i in range(4):
                t[i] += v[i]
        return {"input": t[0], "cache_write": t[1], "cache_read": t[2], "output": t[3]}


def _meta(path):
    mp = path[:-len(".jsonl")] + ".meta.json"
    try:
        st = os.stat(mp)
        with open(mp) as f:
            d = json.load(f)
        return (d if isinstance(d, dict) else {}), st.st_mtime
    except (OSError, ValueError):
        return {}, None


def agent_state(fs, meta, meta_mtime, now, idle_minutes, file_mtime):
    last = fs.last_ts if fs.last_ts is not None else file_mtime
    if meta.get("finished") is True and meta_mtime is not None and last <= meta_mtime + 5:
        return "finished"
    if fs.stopped_ts is not None:
        return "stopped"
    if fs.pending_bg:
        return "waiting"
    if now - last > idle_minutes * 60:
        return "idle"
    return "running"


class AgentsSource(object):
    def __init__(self, project):
        self.project = project
        self.files = {}

    def configured(self):
        return bool(self.project.session_dirs)

    def _fs(self, path):
        fs = self.files.get(path)
        if fs is None:
            fs = self.files[path] = FileState(path, self.project.roots(), self.project.repo_path)
        fs.update()
        return fs

    @staticmethod
    def _resumed(dirs):
        """A resumed lead session gets a new id, a new transcript and byte-identical copies of the old subagent files.
        Rule: each subagent file name is owned by the session whose lead transcript was modified last, and a session
        is superseded (hidden) when a newer session in the same folder shares at least one subagent file name."""
        sess = {}
        for d in dirs:
            for f in glob.glob(os.path.join(d, "*", "subagents", "agent-*.jsonl")):
                sid = os.path.basename(os.path.dirname(os.path.dirname(f)))
                try:
                    top_m = os.path.getmtime(os.path.join(d, sid + ".jsonl"))
                except OSError:
                    top_m = 0
                sess.setdefault((d, sid), (top_m, set()))[1].add(os.path.basename(f))
        owner = {}
        for key in sorted(sess, key=lambda k: (sess[k][0], k)):
            for name in sess[key][1]:
                owner[name] = key
        superseded = set(k for k in sess if any(o[0] == k[0] and sess[o][0] > sess[k][0] and sess[o][1] & sess[k][1]
                                                for o in sess))
        return owner, superseded

    def poll(self, now=None):
        p = self.project
        if not self.configured():
            return not_configured(model_share_today={}, top_cost=[])
        now = now or time.time()
        cutoff = now - p.session_since_hours * 3600
        dirs = [d for d in p.session_dirs if os.path.isdir(d)]
        if not dirs:
            return unavailable(model_share_today={f: 0.0 for f in FAMILIES + ("other",)}, top_cost=[])
        items, seen = [], set()
        owner, superseded = self._resumed(dirs)
        today = time.strftime("%Y-%m-%d", time.localtime(now))
        share = {f: 0.0 for f in FAMILIES + ("other",)}
        for d in dirs:
            sids = set(os.path.basename(f)[:-6] for f in glob.glob(os.path.join(d, "*.jsonl")))
            sids |= set(os.path.basename(os.path.dirname(os.path.dirname(f)))
                        for f in glob.glob(os.path.join(d, "*", "subagents", "agent-*.jsonl")))
            for sid in sorted(sids):
                top = os.path.join(d, sid + ".jsonl")
                subs = []
                for sp in glob.glob(os.path.join(d, sid, "subagents", "agent-*.jsonl")):
                    if owner.get(os.path.basename(sp)) != (d, sid):
                        continue
                    try:
                        if os.path.getmtime(sp) >= cutoff:
                            subs.append(sp)
                    except OSError:
                        pass
                top_m = None
                if os.path.exists(top):
                    try:
                        top_m = os.path.getmtime(top)
                    except OSError:
                        top_m = None
                lead_recent = top_m is not None and top_m >= cutoff
                if not lead_recent and not subs:
                    continue
                allowed = sid in p.session_allow
                lead_fs = None
                if top_m is not None:
                    lead_fs = self._fs(top)
                if not (allowed or (lead_fs is not None and lead_fs.member_cwd)):
                    continue
                if lead_recent and (d, sid) not in superseded:
                    items.append(self._item("lead", sid, lead_fs, {}, None, top_m, now, sid))
                for sp in sorted(subs):
                    sfs = self._fs(sp)
                    meta, mm = _meta(sp)
                    items.append(self._item("subagent", os.path.basename(sp)[:-6], sfs, meta, mm,
                                            os.path.getmtime(sp), now, sid))
                for fs in ([lead_fs] if lead_fs else []) + [self.files[s] for s in subs if s in self.files]:
                    seen.add(fs.path)
                    for v in fs.msgs.values():
                        if v[4] == today:
                            share[v[5]] += cost_of(*v[:4])
        for path in list(self.files):
            try:
                gone = os.path.getmtime(path) < cutoff - 3600
            except OSError:
                gone = True
            if gone:
                del self.files[path]
        total = sum(share.values())
        shares = {k: round(v / total, 3) if total else 0.0 for k, v in share.items()}
        order = {"running": 0, "waiting": 1, "idle": 2, "stopped": 3, "finished": 4}
        items.sort(key=lambda i: (order[i["state"]], -(i["_last"] or 0)))
        top = sorted(items, key=lambda i: -i["relative_cost"])[:3]
        return block("ok", items, model_share_today=shares,
                     top_cost=[{"id": i["id"], "description": i["description"], "relative_cost": i["relative_cost"]}
                               for i in top if i["relative_cost"] > 0])

    def _item(self, kind, ident, fs, meta, meta_mtime, file_mtime, now, session):
        idle_m = self.project.alerts["agent_idle_minutes"]
        state = agent_state(fs, meta, meta_mtime, now, idle_m, file_mtime)
        tok = fs.tokens()
        rel = round(cost_of(tok["input"], tok["cache_write"], tok["cache_read"], tok["output"]), 1)
        last = fs.last_ts if fs.last_ts is not None else file_mtime
        first = fs.first_ts if fs.first_ts is not None else last
        end = last if state == "finished" else now
        model = meta.get("model") if isinstance(meta.get("model"), str) else fs.model
        desc = meta.get("description") if isinstance(meta.get("description"), str) else None
        atype = meta.get("agentType") if isinstance(meta.get("agentType"), str) else None
        return {
            "id": "lead:" + ident if kind == "lead" else ident,
            "kind": kind, "session": session,
            "description": sanitize.mask(desc, 80) if desc else ("Lead session" if kind == "lead" else "Subagent"),
            "agent_type": sanitize.mask(atype, 40) if atype else None,
            "model": sanitize.mask(model, 60) if model else None,
            "model_family": model_family(fs.model or model),
            "state": state,
            "started_at": iso(first), "last_activity_at": iso(last),
            "finished_at": iso(last) if state == "finished" else None,
            "stopped_at": iso(fs.stopped_ts) if state == "stopped" else None,
            "runtime_s": max(0, int(end - first)),
            "now_doing": None if state == "finished" else fs.now_doing,
            "tokens": tok, "relative_cost": rel,
            "_last": last,
        }
