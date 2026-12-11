"""The one privacy filter. Everything that leaves the server as text passes through here."""
import os
import re
import shlex

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[@-Z\\-_]")
TOKEN_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9_\-]{6,}"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{10,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{10,}"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{8,}"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{12,}"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]*"),
    re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=\-]{8,}"),
]
LONG_TOKEN = re.compile(r"(?<![\w/.\-])[A-Za-z0-9_\-+/=]{32,}(?![\w/.\-])")
KEY_VALUE = re.compile(r"(?<![\w.-])([A-Za-z_][A-Za-z0-9_.-]*)=(\"[^\"]*\"|'[^']*'|\S+)")
SECRET_KEY = re.compile(r"(?i)(token|secret|key|pass|pwd|auth|cred|cookie|session)")
ABS_PATH = re.compile(r"(?<![\w.:~/-])/[^\s'\"`)\]/]+(?:/[^\s'\"`)\]/]+)+/?")
MAX_LINE = 240


def strip_ansi(text):
    return ANSI.sub("", text)


def _kv(m):
    key, val = m.group(1), m.group(2)
    if not SECRET_KEY.search(key) and re.fullmatch(r"\d{1,6}", val):
        return m.group(0)
    return "%s=***" % key


def _abs(m):
    return ".../" + os.path.basename(m.group(0).rstrip("/"))


def mask(text, limit=MAX_LINE):
    """Mask token-like strings, KEY=value pairs and absolute paths; strip ANSI codes and control characters."""
    if text is None:
        return ""
    text = strip_ansi(str(text))
    text = "".join(c for c in text if c == "\t" or c >= " " and c != "\x7f")
    for rx in TOKEN_PATTERNS:
        text = rx.sub(lambda m: "***", text)
    text = KEY_VALUE.sub(_kv, text)
    text = ABS_PATH.sub(_abs, text)
    text = LONG_TOKEN.sub(lambda m: "***" if re.search(r"\d", m.group(0)) and re.search(r"[A-Za-z]", m.group(0)) else m.group(0), text)
    text = text.rstrip()
    return text[:limit]


def _norm_roots(root):
    if not root:
        return []
    r = os.path.normpath(root)
    out = [r]
    try:
        rr = os.path.realpath(root)
        if rr != r:
            out.append(rr)
    except OSError:
        pass
    return out


def inside(path, root):
    """True when `path` is `root` or below it (compared as written and after resolving links)."""
    if not path or not root or not os.path.isabs(path):
        return False
    cands = [os.path.normpath(path)]
    try:
        rp = os.path.realpath(path)
        if rp not in cands:
            cands.append(rp)
    except OSError:
        pass
    for r in _norm_roots(root):
        for c in cands:
            if c == r or c.startswith(r.rstrip(os.sep) + os.sep):
                return True
    return False


def rel_or_base(path, repo_path):
    """Path relative to repo_path when inside it, else the file name only."""
    if not isinstance(path, str) or not path:
        return ""
    if os.path.isabs(path):
        if repo_path and inside(path, repo_path):
            for r in _norm_roots(repo_path):
                np = os.path.normpath(path)
                if np == r or np.startswith(r.rstrip(os.sep) + os.sep):
                    return os.path.relpath(np, r)
            return os.path.relpath(os.path.realpath(path), os.path.realpath(repo_path))
        return os.path.basename(path.rstrip("/"))
    np = os.path.normpath(path)
    if np.startswith(".."):
        return os.path.basename(np)
    return np


SKIP_WORDS = {"env", "sudo", "command", "nohup", "time", "exec", "builtin", "nice", "caffeinate", "timeout", "xargs"}
VALUE_OPTS = {
    "env": {"-u", "-C", "-S", "--unset", "--chdir", "--split-string"},
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-D", "-R", "-T", "--user", "--group", "--host", "--prompt", "--close-from",
             "--chdir", "--chroot", "--role", "--type", "--command-timeout"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"},
    "nice": {"-n", "--adjustment"},
    "xargs": {"-I", "-n", "-P", "-L", "-s", "-d", "-E", "-a", "--max-args", "--max-procs", "--max-lines", "--delimiter"},
    "caffeinate": {"-t", "-w"},
    "time": {"-f", "-o", "--format", "--output"},
}
LEADERS = {"cd", "export", "set", "source", ".", "unset", "alias", "umask", "pushd", "popd", "true", "false", ":"}
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
SEPARATORS = {"&&", "||", ";", "|", "&", "\n", "(", ")", "|&", ";;"}


def _skip_wrapper(seg, i):
    """Index of the first word after the wrapper at seg[i] and its options (and option values, and timeout's DURATION)."""
    wrapper = seg[i]
    vals = VALUE_OPTS.get(wrapper, ())
    i += 1
    while i < len(seg):
        t = seg[i]
        if t == "--":
            i += 1
            break
        if ASSIGN.match(t):
            i += 1
        elif t.startswith("-") and len(t) > 1:
            i += 2 if t in vals else 1
        else:
            break
    if wrapper == "timeout" and i < len(seg):
        i += 1
    return i


def program_name(command):
    """First real program of a shell command: no arguments, no VAR=value, no env/sudo, no cd chains."""
    if not isinstance(command, str) or not command.strip():
        return None
    # Only the first logical line: heredoc bodies and multi-line scripts are data, not the program.
    first, rest = [], command.strip().splitlines()
    for line in rest:
        first.append(line.rstrip("\\"))
        if not line.rstrip().endswith("\\"):
            break
    command = " ".join(first)
    try:
        lex = shlex.shlex(command, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        tokens = list(lex)
    except ValueError:
        tokens = re.split(r"\s+", command.strip())
    segments, cur = [], []
    for t in tokens:
        if t in SEPARATORS or (t and set(t) <= set("&|;()")):
            segments.append(cur)
            cur = []
        else:
            cur.append(t)
    segments.append(cur)
    for seg in segments:
        i = 0
        while i < len(seg):
            w = seg[i]
            if ASSIGN.match(w):
                i += 1
            elif w in SKIP_WORDS:
                i = _skip_wrapper(seg, i)
            else:
                break
        if i >= len(seg):
            continue
        prog = os.path.basename(seg[i])
        if prog in LEADERS:
            continue
        m = re.match(r"^[A-Za-z0-9_.+-]+$", prog)
        return prog if m else "shell"
    return None


FILE_TOOLS = {"Read", "Edit", "Write", "MultiEdit", "NotebookEdit"}


def now_doing(tool, tool_input, repo_path):
    """`<Tool> <target>`: file tools get a short path, Bash gets the program name only, all else the tool name."""
    tool = tool if isinstance(tool, str) and re.match(r"^[A-Za-z0-9_:.\-]{1,80}$", tool) else "Tool"
    tool_input = tool_input if isinstance(tool_input, dict) else {}
    if tool in FILE_TOOLS:
        p = tool_input.get("file_path") or tool_input.get("notebook_path") or tool_input.get("path")
        target = rel_or_base(p, repo_path) if isinstance(p, str) else ""
        return mask("%s %s" % (tool, target)).strip()
    if tool == "Bash":
        prog = program_name(tool_input.get("command"))
        return mask("Bash %s" % prog).strip() if prog else "Bash"
    return tool
