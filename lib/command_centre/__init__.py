"""command_centre: a localhost command centre for projects, agents, jobs and PRs (Python 3.9, standard library only)."""
import os as _os


def _read_version():
    here = _os.path.dirname(_os.path.realpath(__file__))
    for p in (_os.path.join(here, "..", "..", "VERSION"), _os.path.join(here, "VERSION")):
        try:
            with open(p) as f:
                return f.read().strip() or "unknown"
        except OSError:
            continue
    return "unknown"


VERSION = _read_version()
