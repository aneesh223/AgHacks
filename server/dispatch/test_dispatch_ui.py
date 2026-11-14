#!/usr/bin/env python3
"""Regression for the CUT dispatch UI. Run: python3 test_dispatch_ui.py

Orders, savings, and one-tap purchasing are CUT. The UI must show only
Queue, Activity, and Ledger, render real /api/ledger events safely,
and say that the queue is SIMULATED mission plumbing that does not
authorize treatment.

Isolation: this directory is copied into a fresh temp dir, the copy is
served with --fresh on a free 127.0.0.1 port, and headless Chrome runs
with a throwaway profile. The real state.json, ledger.jsonl, outbox,
the root servers on 8000 and 8001, and the user browser profile are
never touched. Everything temporary is removed on exit.

The fixture deliberately loads hotspots with species and legacy product
data so the server still returns order and savings payloads; none of
that may reach the DOM.
"""

import html.parser
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CHROME_CANDIDATES = [
    os.environ.get("CHROME_BIN", ""),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    shutil.which("google-chrome") or "",
    shutil.which("chromium") or "",
]
INJECT = "<img src=x onerror=alert(1)>ledger-xss-probe"
# Quoted attribute breakout probe, used as a queued hotspot ID in the
# scratch fixture only. Harmless: the handler only sets a body data
# attribute. Carries both quote types.
ATTR_HS_ID = ("q'probe\" autofocus "
              "onfocus=\"document.body.dataset.attrInjected='1'\" x=\"")
ATTR_TASK_ID = "task-" + ATTR_HS_ID

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("PASS %s" % name)
    else:
        FAIL += 1
        print("FAIL %s %s" % (name, detail))


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def call(base, path, body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(base + path, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as res:
        return json.loads(res.read().decode("utf-8"))


class Dom(html.parser.HTMLParser):
    """Collects ids, nav button labels, element tags, and visible text."""

    def __init__(self):
        super().__init__()
        self.ids = set()
        self.tags = []
        self.nav_buttons = []
        self.links = []
        self.text = []
        self._in_nav = False
        self._in_nav_button = False
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append((tag, a))
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "nav":
            self._in_nav = True
        if tag == "button" and self._in_nav:
            self._in_nav_button = True
            self.nav_buttons.append("")
        if tag in ("a", "link") and "href" in a:
            self.links.append(a["href"])
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag == "nav":
            self._in_nav = False
        if tag == "button":
            self._in_nav_button = False
        if tag in ("script", "style"):
            self._skip -= 1

    def handle_data(self, data):
        if self._skip:
            return
        if self._in_nav_button:
            self.nav_buttons[-1] += data.strip()
        self.text.append(data)


def find_chrome():
    for c in CHROME_CANDIDATES:
        if c and os.path.exists(c):
            return c
    return None


def main():
    chrome = find_chrome()
    if not chrome:
        print("FAIL no Chrome binary found; set CHROME_BIN")
        return 1
    scratch = tempfile.mkdtemp(prefix="dispatch-ui-test-")
    copy = os.path.join(scratch, "dispatch")
    profile = os.path.join(scratch, "chrome-profile")
    shutil.copytree(HERE, copy, ignore=shutil.ignore_patterns(
        "__pycache__", "outbox", "state.json", "ledger.jsonl"))
    fixture = os.path.join(copy, "hotspots.example.json")
    with open(fixture, "r", encoding="utf-8") as f:
        fx = json.load(f)
    # Second hotspot by pressure, so the first task still dispatches.
    fx["hotspots"][1]["id"] = ATTR_HS_ID
    with open(fixture, "w", encoding="utf-8") as f:
        json.dump(fx, f)
    port = free_port()
    base = "http://127.0.0.1:%d" % port
    server = subprocess.Popen(
        [sys.executable, os.path.join(copy, "dispatch_server.py"),
         "--fresh", "--host", "127.0.0.1", "--port", str(port)],
        cwd=copy, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                call(base, "/api/state")
                break
            except OSError:
                time.sleep(0.1)
        call(base, "/api/hotspots/load", {"path": os.path.join(
            copy, "hotspots.example.json")})
        st = call(base, "/api/state")
        check("fixture: server still returns legacy orders",
              len(st.get("orders") or []) > 0)
        check("fixture: tasks carry legacy product data",
              any(t.get("product_id") for t in st["tasks"]))
        first = [t for t in st["tasks"] if t["status"] == "queued"][0]
        check("fixture: first queued task is not the attribute probe",
              first["task_id"] != ATTR_TASK_ID)
        check("fixture: attribute probe task is queued",
              any(t["task_id"] == ATTR_TASK_ID and t["status"] == "queued"
                  for t in st["tasks"]))
        call(base, "/api/tasks/%s/dispatch" % first["task_id"], {})
        call(base, "/api/safety/inhibit", {
            "inhibit": True, "reason": INJECT, "source": "ui test"})
        ledger = call(base, "/api/ledger")["ledger"]
        events = [e["event"] for e in ledger]
        check("fixture: ledger has real events",
              "tasks_rebuilt" in events and "spray_inhibit_on" in events)

        out = subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--no-first-run",
             "--no-default-browser-check", "--disable-extensions",
             "--user-data-dir=" + profile, "--virtual-time-budget=4000",
             "--dump-dom", base + "/"],
            capture_output=True, text=True, timeout=60)
        dom_html = out.stdout
        dom = Dom()
        dom.feed(dom_html)
        text = " ".join(" ".join(dom.text).split())
        low = text.lower()

        check("only Queue, Activity, Ledger nav",
              dom.nav_buttons == ["Queue", "Activity", "Ledger"],
              "got %r" % dom.nav_buttons)
        for bad_id in ("tab-orders", "tab-savings", "order-list",
                       "savings-box", "savings-product", "overhead"):
            check("no #%s in DOM" % bad_id, bad_id not in dom.ids)
        check("no confirm-quote controls",
              not any("data-confirm" in a for _, a in dom.tags))
        check("no mailto or supplier links",
              not any(h.startswith("mailto:") or "supplier" in h
                      or h.startswith("https://") for h in dom.links),
              "got %r" % dom.links)
        for word in ("order", "savings", "save", "checkout", "purchase",
                     "quote", "supplier", "price", "$", "pack",
                     "product", "encarsia", "whitefly", "species",
                     "pocketguard", "people tracker"):
            check("no %r in visible text" % word, word not in low)
        check("favicon declared inline",
              any(t == "link" and "icon" in (a.get("rel") or "")
                  and (a.get("href") or "").startswith("data:")
                  for t, a in dom.tags))
        check("ledger view present", "ledger-list" in dom.ids)
        for ev in ("tasks_rebuilt", "task_dispatched", "spray_inhibit_on"):
            if ev in events:
                check("ledger renders %s" % ev, ev in text)
        check("ledger text escaped, no injected img",
              not any(t == "img" for t, _ in dom.tags)
              and "ledger-xss-probe" in text)
        check("CSV download kept",
              any("/api/ledger?format=csv" in h for h in dom.links))
        check("activity shows mission status", "mission-status" in dom.ids
              and first["task_id"] in text)
        check("SIMULATED plumbing label visible",
              "simulated" in low and "plumbing" in low)
        check("authorization distinction visible",
              "does not authorize" in low and "localization" in low)
        check("inhibit labelled SYNTHETIC", "synthetic" in low)

        injected = [(t, k) for t, a in dom.tags for k in a
                    if k.startswith("on") or k == "autofocus"]
        check("no injected event or autofocus attributes", not injected,
              "got %r" % injected)
        body = [a for t, a in dom.tags if t == "body"]
        check("no injected body marker",
              body and "data-attr-injected" not in body[0],
              "got %r" % body)
        check("probe task ID round-trips literally in data-dispatch",
              any(t == "button" and a.get("data-dispatch") == ATTR_TASK_ID
                  for t, a in dom.tags),
              "got %r" % [a.get("data-dispatch") for t, a in dom.tags
                          if t == "button" and "data-dispatch" in a])
        qa = os.environ.get("DISPATCH_QA_DOM")
        if qa:
            with open(qa, "w", encoding="utf-8") as f:
                f.write(dom_html)
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
        shutil.rmtree(scratch, ignore_errors=True)
    print("\n%d passed, %d failed" % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
