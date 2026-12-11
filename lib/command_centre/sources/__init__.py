"""Sources: one adapter per kind of data. Each `poll()` returns a block dict or raises; the caller turns a failure into "unavailable"."""
import calendar
import os
import re
import signal
import subprocess
import time
from datetime import datetime


class Unavailable(Exception):
    """A source could not be read (command failed, timed out, file missing)."""


def run_cmd(argv, timeout=8, cwd=None, env=None, stdin_text=None):
    """Run a command with a hard timeout; returns stdout text. Raises Unavailable on failure or timeout."""
    cap = os.environ.get("COMMAND_CENTRE_MAX_TIMEOUT")  # tests shorten every timeout with this
    if cap:
        timeout = min(timeout, float(cap))
    try:
        p = subprocess.Popen(argv, stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=cwd, env=env,
                             universal_newlines=True, errors="replace", start_new_session=True)
    except (OSError, ValueError) as e:
        raise Unavailable("cannot start %s: %s" % (os.path.basename(str(argv[0])), e.__class__.__name__))
    try:
        out, _ = p.communicate(stdin_text, timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except OSError:
            p.kill()
        try:
            p.communicate(timeout=2)
        except Exception:
            pass
        raise Unavailable("timed out after %ss" % timeout)
    if p.returncode != 0:
        raise Unavailable("exit %s" % p.returncode)
    return out


_TS = re.compile(r"^(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d):(\d\d)(?:\.\d+)?\s*(Z|[+-]\d\d:?\d\d)?$")


def parse_iso(s, assume_local=True):
    """ISO 8601 text to epoch seconds, or None. Text without a zone is read as local time."""
    if not isinstance(s, str):
        return None
    m = _TS.match(s.strip())
    if not m:
        return None
    y, mo, d, h, mi, se = [int(x) for x in m.groups()[:6]]
    tz = m.group(7)
    try:
        if tz is None:
            if not assume_local:
                return float(calendar.timegm((y, mo, d, h, mi, se)))
            return time.mktime((y, mo, d, h, mi, se, 0, 0, -1))
        base = calendar.timegm((y, mo, d, h, mi, se))
    except (OverflowError, ValueError):
        return None
    if tz == "Z":
        return float(base)
    sign = 1 if tz[0] == "+" else -1
    digits = tz[1:].replace(":", "")
    return float(base - sign * (int(digits[:2]) * 3600 + int(digits[2:]) * 60))


def iso(epoch):
    """Epoch seconds to ISO 8601 with the local zone offset; None stays None."""
    if epoch is None:
        return None
    return datetime.fromtimestamp(epoch).astimezone().replace(microsecond=0).isoformat()


def block(status="ok", items=None, **extra):
    b = {"status": status, "items": items if items is not None else []}
    b.update(extra)
    return b


def unavailable(**extra):
    return block("unavailable", [], **extra)


def not_configured(**extra):
    return block("not_configured", [], **extra)


def tool_path(env_name, default):
    """Command to run for a tool; tests point these at stub scripts through environment variables."""
    return os.environ.get(env_name) or default
