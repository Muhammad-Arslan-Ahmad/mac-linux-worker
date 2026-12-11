"""Files: the needs-you checklist and the waves JSON, re-read only when the file changes."""
import json
import os
import re

from .. import sanitize
from . import block, iso, not_configured, parse_iso, unavailable

UNCHECKED = re.compile(r"^\s*[-*]\s*\[ \]\s*(.+?)\s*$")


def parse_needs_you(text):
    return [sanitize.mask(m.group(1), 200) for m in (UNCHECKED.match(ln) for ln in text.splitlines()) if m]


def parse_waves(text, mtime):
    data = json.loads(text)
    waves = []
    for w in data.get("waves", []) if isinstance(data, dict) else []:
        if not isinstance(w, dict):
            continue
        pk = []
        for x in w.get("packages", []) if isinstance(w.get("packages"), list) else []:
            if isinstance(x, dict):
                pk.append({"name": sanitize.mask(str(x.get("name", "")), 80), "phase": sanitize.mask(str(x.get("phase", "")), 80),
                           "ticket": sanitize.mask(str(x["ticket"]), 60) if x.get("ticket") else None})
        waves.append({"name": sanitize.mask(str(w.get("name", "")), 80), "packages": pk})
    upd = data.get("updated") if isinstance(data, dict) else None
    ts = parse_iso(upd) if isinstance(upd, str) else None
    return waves, iso(ts if ts is not None else mtime)


class FilesSource(object):
    """poll() returns {"needs_you": block, "waves": {"status", "waves", "updated"}}; unchanged files are not re-read."""

    def __init__(self, project):
        self.project = project
        self._seen = {}
        self._last = {}

    def configured(self):
        return bool(self.project.needs_you_file or self.project.waves_file)

    def _read(self, key, path, fn, empty):
        if not path:
            return empty
        try:
            m = os.stat(path).st_mtime
        except OSError:
            self._seen.pop(key, None)
            return None
        if self._seen.get(key) == m and key in self._last:
            return self._last[key]
        try:
            with open(path) as f:
                out = fn(f.read(), m)
        except (OSError, ValueError, UnicodeError):
            return None
        self._seen[key], self._last[key] = m, out
        return out

    def poll(self, now=None):
        p = self.project
        ny = self._read("ny", p.needs_you_file, lambda t, m: block("ok", parse_needs_you(t)), not_configured())
        wv = self._read("wv", p.waves_file, lambda t, m: parse_waves(t, m), "none")
        if wv == "none":
            waves = {"status": "not_configured", "waves": [], "updated": None}
        elif wv is None:
            waves = {"status": "unavailable", "waves": [], "updated": None}
        else:
            waves = {"status": "ok", "waves": wv[0], "updated": wv[1]}
        return {"needs_you": ny if ny is not None else unavailable(), "waves": waves}
