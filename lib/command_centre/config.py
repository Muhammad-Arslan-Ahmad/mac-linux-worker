"""Project configuration: ~/.config/command-centre/projects/*.json, with defaults and validation."""
import glob
import json
import os
import re
import shlex

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
BIN_DIR = os.path.join(REPO_ROOT, "bin")

DEFAULT_ALERTS = {"agent_idle_minutes": 15, "mac_swap_pct": 90, "worker_battery_pct": 40, "waiting_note_minutes": 60}
PATTERN_KEYS = ("stage", "step", "result", "exit", "summary")
STRING_KEYS = ("name", "repo_path", "github_repo", "worker_job_prefix", "worktrees_glob", "needs_you_file", "waves_file")


def default_config_dir():
    return os.environ.get("COMMAND_CENTRE_CONFIG_DIR") or os.path.expanduser("~/.config/command-centre/projects")


MACHINE_NAME = re.compile(r"^[A-Za-z0-9._][A-Za-z0-9._-]*$")
WORKERS_LINE = re.compile(r"""^\s*(?:export\s+)?WORKERS=(?:"([^"]*)"|'([^']*)'|(\S*))\s*(?:#.*)?$""")


def machines_conf():
    return os.environ.get("COMMAND_CENTRE_MACHINES_CONF") or os.path.expanduser("~/.config/mac-linux-worker/machines.conf")


def load_workers(path=None):
    """Worker ssh aliases from machines.conf (`WORKERS="a b c"`, read as text, never run). Missing or empty: ["worker"]."""
    path = path or machines_conf()
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except OSError:
        return ["worker"]
    names = []
    for ln in lines:
        m = WORKERS_LINE.match(ln)
        if m:
            names = next(g for g in m.groups() if g is not None).split()
    for n in names:
        if not MACHINE_NAME.match(n):
            raise ValueError("%s: bad machine name %r (letters, digits, . _ - only, not starting with -)" % (path, n))
    return names or ["worker"]


def state_dir():
    return os.environ.get("COMMAND_CENTRE_STATE_DIR") or os.path.expanduser("~/.local/state/command-centre")


def _path(p):
    return os.path.expanduser(p)


class Project(object):
    """One loaded project. `error` is set when the file could not be used; then the project shows as unavailable."""

    def __init__(self, pid, cfg=None, error=None):
        self.id = pid
        self.error = error
        cfg = cfg or {}
        self.cfg = cfg
        self.name = cfg.get("name") or pid
        self.repo_path = cfg.get("repo_path")
        self.github_repo = cfg.get("github_repo")
        self.session_dirs = cfg.get("claude_session_dirs", [])
        self.session_allow = set(cfg.get("claude_session_allow", []))
        self.session_since_hours = cfg.get("session_since_hours", 12)
        self.job_prefix = cfg.get("worker_job_prefix")
        self.worktrees_glob = cfg.get("worktrees_glob")
        self.tickets_command = cfg.get("tickets_command")
        self.needs_you_file = cfg.get("needs_you_file")
        self.waves_file = cfg.get("waves_file")
        self.evidence_globs = cfg.get("evidence_globs", [])
        self.job_patterns = cfg.get("job_patterns", {k: [] for k in PATTERN_KEYS})
        self.alerts = cfg.get("alerts", dict(DEFAULT_ALERTS))

    def roots(self):
        """Folders a session's cwd may be in to belong to this project: repo_path and the parent of the worktrees glob."""
        out = []
        if self.repo_path:
            out.append(self.repo_path)
        if self.worktrees_glob:
            out.append(os.path.dirname(self.worktrees_glob.rstrip("/")))
        return [r for r in out if r and not any(ch in r for ch in "*?[")]


def _str_list(cfg, key, errors):
    v = cfg.get(key)
    if v is None:
        return []
    if isinstance(v, str):
        return [v]
    if isinstance(v, list) and all(isinstance(x, str) for x in v):
        return list(v)
    errors.append("%s must be a list of strings" % key)
    return []


def parse_project(pid, raw):
    """Validate one decoded JSON object. Returns a Project (with .error set when invalid)."""
    if not isinstance(raw, dict):
        return Project(pid, error="config must be a JSON object")
    errors = []
    cfg = {}
    if not isinstance(raw.get("name"), str) or not raw["name"].strip():
        errors.append("name is required")
    for k in STRING_KEYS:
        v = raw.get(k)
        if v is None:
            continue
        if not isinstance(v, str):
            errors.append("%s must be a string" % k)
        else:
            cfg[k] = _path(v) if k in ("repo_path", "worktrees_glob", "needs_you_file", "waves_file") else v
    if cfg.get("repo_path"):
        cfg["repo_path"] = os.path.realpath(cfg["repo_path"])
    cfg["claude_session_dirs"] = [_path(x) for x in _str_list(raw, "claude_session_dirs", errors)]
    cfg["claude_session_allow"] = _str_list(raw, "claude_session_allow", errors)
    globs = _str_list(raw, "evidence_globs", errors) + _str_list(raw, "evidence_glob", errors)
    cfg["evidence_globs"] = [_path(g) for g in globs]
    h = raw.get("session_since_hours", 12)
    if isinstance(h, bool) or not isinstance(h, (int, float)) or h <= 0:
        errors.append("session_since_hours must be a positive number")
        h = 12
    cfg["session_since_hours"] = h
    tc = raw.get("tickets_command")
    if tc is not None:
        try:
            if isinstance(tc, str):
                tc = shlex.split(tc)
            if not (isinstance(tc, list) and tc and all(isinstance(x, str) for x in tc)):
                raise ValueError("not a command")
            cfg["tickets_command"] = [_path(tc[0])] + tc[1:]
        except ValueError:
            errors.append("tickets_command must be a list of strings or a shell-style string")
    pats = {k: [] for k in PATTERN_KEYS}
    jp = raw.get("job_patterns", {})
    if not isinstance(jp, dict):
        errors.append("job_patterns must be an object")
        jp = {}
    for k, v in jp.items():
        if k not in PATTERN_KEYS:
            errors.append("job_patterns.%s is not a known key" % k)
            continue
        for rx in ([v] if isinstance(v, str) else v if isinstance(v, list) else [None]):
            try:
                pats[k].append(re.compile(rx))
            except (re.error, TypeError):
                errors.append("job_patterns.%s has an invalid regex" % k)
    cfg["job_patterns"] = pats
    alerts = dict(DEFAULT_ALERTS)
    al = raw.get("alerts", {})
    if not isinstance(al, dict):
        errors.append("alerts must be an object")
        al = {}
    for k, v in al.items():
        if k in DEFAULT_ALERTS and isinstance(v, (int, float)) and not isinstance(v, bool):
            alerts[k] = v
        else:
            errors.append("alerts.%s is not a known number setting" % k)
    cfg["alerts"] = alerts
    if errors:
        p = Project(pid, cfg, error="; ".join(errors))
        if isinstance(raw.get("name"), str) and raw["name"].strip():
            p.name = raw["name"]
        return p
    return Project(pid, cfg)


def load_projects(config_dir=None):
    d = _path(config_dir or default_config_dir())
    out = []
    for f in sorted(glob.glob(os.path.join(d, "*.json"))):
        pid = os.path.basename(f)[:-5]
        try:
            with open(f) as fh:
                raw = json.load(fh)
        except (OSError, ValueError) as e:
            out.append(Project(pid, error="cannot read config: %s" % str(e)[:120]))
            continue
        out.append(parse_project(pid, raw))
    return out
