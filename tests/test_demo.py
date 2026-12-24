import json
import os
import re
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
from command_centre import demo  # noqa: E402

AGENT = {"id": "", "kind": "", "session": "", "description": "", "agent_type": None, "model": "", "model_family": "",
         "state": "", "started_at": "", "last_activity_at": "", "finished_at": None, "stopped_at": None, "runtime_s": 0,
         "now_doing": None, "tokens": {"input": 0, "cache_write": 0, "cache_read": 0, "output": 0}, "relative_cost": 0.0}
MACH = {"status": "", "host": "", "os": "", "cores": 0, "pcores": 0, "cpu_pct": 0, "load": "", "ram_total_mb": 0,
        "ram_available_mb": 0, "ram_used_pct": 0, "swap_total_mb": 0, "swap_used_mb": 0, "swap_used_pct": 0,
        "mem_pressure": "", "disk_free": ""}
BLOCK = lambda item: {"status": "", "items": [item]}  # noqa: E731
SKELETON = {
    "version": "", "generated_at": "", "demo": True,
    "machines": {"local": MACH, "worker": dict(MACH, battery={"percent": 0, "status": "", "on_charger": True}),
                 "history": {"local": [{"t": 0, "cpu_pct": 0, "ram_used_pct": 0}],
                             "worker": [{"t": 0, "cpu_pct": 0, "ram_used_pct": 0}]}},
    "alerts": [{"id": "", "level": "", "text": "", "since": ""}],
    "projects": [{
        "id": "", "name": "", "github_repo": "",
        "now": {"waves": [{"name": "", "packages": [{"name": "", "phase": "", "ticket": ""}]}], "waves_updated": "",
                "counts": {"agents_running": 0, "agents_waiting": 0, "jobs_running": 0, "prs_ready": 0}, "last_update": ""},
        "needs_you": {"status": "", "items": [""]},
        "alerts": [{"id": "", "level": "", "text": "", "since": ""}],
        "agents": {"status": "", "items": [AGENT], "model_share_today": {"opus": 0, "sonnet": 0, "haiku": 0, "other": 0},
                   "top_cost": [{"id": "", "description": "", "relative_cost": 0}]},
        "jobs": BLOCK({"name": "", "state": "", "exit": 0, "result": "", "summary": "", "stage": "", "step": "",
                       "started_at": "", "runtime_s": 0}),
        "worktrees": BLOCK({"name": "", "branch": "", "dirty": 0, "ahead": 0, "behind": 0, "last_commit_age_s": 0,
                            "last_commit_subject": ""}),
        "prs": {"status": "", "items": [{"number": 0, "title": "", "state": "", "draft": False, "branch": "",
                                         "updated_at": "", "mergeable": "", "column": "", "url": "", "review": None}],
                "building": [{"branch": "", "worktree": ""}]},
        "tickets": BLOCK({"id": "", "title": "", "status": "", "phase": "", "verify_result": "", "next_action": "",
                          "ac_done": 0, "ac_total": 0}),
        "reviews": BLOCK({"name": "", "age_s": 0, "pictures": 0, "subfolders": [""], "link": "", "pr": None}),
    }],
    "timeline": [{"t": "", "project": "", "text": ""}],
}


def check(skel, val, path="state", problems=None):
    problems = [] if problems is None else problems
    if isinstance(skel, dict):
        if not isinstance(val, dict):
            problems.append(path + " is not an object")
            return problems
        for k, sv in skel.items():
            if k not in val:
                problems.append("%s.%s missing" % (path, k))
            else:
                check(sv, val[k], path + "." + k, problems)
    elif isinstance(skel, list):
        if not isinstance(val, list):
            problems.append(path + " is not a list")
        elif skel:
            for i, v in enumerate(val):
                check(skel[0], v, "%s[%d]" % (path, i), problems)
    return problems


class DemoTest(unittest.TestCase):
    def setUp(self):
        self.s = demo.build_state(time.time())

    def test_every_contract_key_present(self):
        self.assertEqual(check(SKELETON, self.s), [])

    def test_every_agent_state(self):
        states = {a["state"] for p in self.s["projects"] for a in p["agents"]["items"]}
        self.assertEqual(states, {"running", "waiting", "idle", "stopped", "finished"})

    def test_workers_cover_every_health_state(self):
        m = self.s["machines"]
        self.assertEqual(len(m["workers"]), 4)
        hs = [w["health"] for w in m["workers"] if w["health"]]
        self.assertTrue(any(h["uptime_s"] < 900 for h in hs) and any(h["cleanup"] == "missing" for h in hs))
        self.assertTrue(any(h["io_errors"] for h in hs) and any(h["containers"] is None for h in hs))
        self.assertTrue(any(w["status"] == "unreachable" and w["last_seen"] for w in m["workers"]))
        self.assertEqual((m["fleet"]["online"], m["fleet"]["total"]), (3, 4))
        self.assertEqual(m["worker"], m["workers"][0])
        self.assertEqual(set(m["history"]["workers"]), {w["name"] for w in m["workers"]})
        self.assertLess(min(w["disk_free_pct"] for w in m["workers"] if w["status"] == "ok"), 10)
        self.assertTrue(any(w["battery"] and w["battery"]["status"] == "Not charging" and w["battery"]["on_charger"] for w in m["workers"]))
        ids = {a["id"] for a in self.s["alerts"]}
        self.assertTrue(any(i.endswith("-disk") for i in ids) and any(i.endswith("-not-charging") for i in ids))

    def test_alerts_and_needs_you(self):
        self.assertTrue(self.s["alerts"])
        sizes = [len(p["needs_you"]["items"]) for p in self.s["projects"]]
        self.assertIn(2, sizes)
        self.assertIn(0, sizes)
        self.assertTrue(all(p["alerts"] for p in self.s["projects"][:1]))

    def test_no_private_data(self):
        text = json.dumps(self.s)
        for m in re.finditer("/Users/", text):
            self.assertTrue(text[:m.start()].endswith("vscode://file"), text[max(0, m.start() - 30):m.end() + 10])
        self.assertNotIn("@", text)

    def test_job_log(self):
        self.assertTrue(all(isinstance(x, str) for x in demo.job_log("web-app", "web-e2e-0")))


if __name__ == "__main__":
    unittest.main()
