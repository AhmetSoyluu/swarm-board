"""Dependency-free, read-only terminal view. The host retains its own key bindings."""

from __future__ import annotations

import os
import shutil
import sys
import textwrap
import time
import unicodedata
from contextlib import contextmanager

from swarm_core import board


def clean(s):
    return " ".join(
        "".join(
            ch if not unicodedata.category(ch).startswith("C") else " " for ch in str(s)
        ).split()
    )


def cell(s, n):
    used = 0
    result = []
    for c in clean(s):
        size = (
            0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1
        )
        if used + size > n:
            break
        result.append(c)
        used += size
    return "".join(result) + " " * (n - used)


@contextmanager
def keys():
    if os.name == "nt":
        import msvcrt

        def read():
            if not msvcrt.kbhit():
                time.sleep(0.08)
                return ""
            ch = msvcrt.getwch()
            if ch in ("\x00", "\xe0"):
                return {"H": "k", "P": "j", "G": "g", "O": "G", "\x0f": "backtab"}.get(
                    msvcrt.getwch(), ""
                )
            return ch

        yield read
    else:
        import select
        import termios
        import tty

        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)

        def read():
            if not select.select([fd], [], [], 0.1)[0]:
                return ""
            ch = os.read(fd, 1).decode(errors="ignore")
            if ch == "\x1b" and select.select([fd], [], [], 0.03)[0]:
                return {b"[A": "k", b"[B": "j", b"[Z": "backtab"}.get(os.read(fd, 2), "")
            return ch

        try:
            tty.setcbreak(fd)
            yield read
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)


class View:
    def __init__(self):
        self.pane = 1
        self.zoom = False
        self.follow = True
        self.filter = ""
        self.cursor = [0, 0, 0]
        self.members = []
        self.posts = []
        self.details = []
        self.state = None
        self.typing = False
        self.query = ""

    def load(self, snapshot):
        self.state = snapshot
        self.members = snapshot["members"]
        self.posts = []
        for e in snapshot["events"]:
            if self.filter and not (
                self.filter in e["targets"]
                or e["sender"] == self.filter
                or "all" in e["targets"]
                or self.filter in str(e["task"])
            ):
                continue
            if (
                self.query
                and self.query.casefold() not in (e["sender"] + " " + e["body"]).casefold()
            ):
                continue
            self.posts.append(e)
        self.cursor[1] = (
            max(0, len(self.posts) - 1)
            if self.follow
            else min(self.cursor[1], max(0, len(self.posts) - 1))
        )

    def key(self, k):
        if self.typing:
            if k in ("\r", "\n", "\x1b"):
                self.typing = False
                if k == "\x1b":
                    self.query = ""
            elif k in ("\b", "\x7f"):
                self.query = self.query[:-1]
            elif k.isprintable():
                self.query += k
            self.load(self.state)
            return True
        if k in ("q", "\x03"):
            return False
        if k in ("\t", "backtab"):
            self.pane = (self.pane + (1 if k == "\t" else -1)) % 3
        if k in ("[", "]"):
            self.pane = 1
        if k in ("j", "k", "g", "G", "[", "]"):
            last = max(0, len([self.members, self.posts, self.details][self.pane]) - 1)
            val = self.cursor[self.pane] + (1 if k in ("j", "]") else -1)
            self.cursor[self.pane] = 0 if k == "g" else last if k == "G" else min(last, max(0, val))
            if self.pane == 1:
                self.follow = False
                self.cursor[2] = 0
        if k == "f":
            self.follow = not self.follow
        if k in ("o", "\r", " ", "\n"):
            if self.pane == 0 or k == "o":
                if self.pane == 0 and self.members:
                    self.filter = self.members[self.cursor[0]]["name"]
                elif self.posts:
                    self.filter = self.posts[self.cursor[1]]["sender"]
                self.pane = 1
            else:
                self.pane = 2
        if k == "p":
            self.typing = True
            self.query = ""
        if k == "z":
            self.zoom = not self.zoom
        if k == "\x1b":
            self.zoom = False
            self.filter = self.query = ""
            self.pane = 1
        self.load(self.state)
        return True

    def frame(self, width, height):
        w = max(20, width - 1)
        rows = max(1, height - 5)
        full = self.zoom or width < 94
        left = min(34, max(22, w // 4))
        middle = (w - left) // 2
        widths = [w, w, w] if full else [left, middle, w - left - middle - 2]
        panes = [self.pane] if full else [0, 1, 2]
        lines = [[], [], []]
        for m in self.members:
            code = {
                "working": "RUN",
                "waiting": "IDLE",
                "retired": "END",
                "paused": "HOLD",
                "queued": "Q",
            }[m["state"]]
            lines[0].append(f"{code} @{m['name']} {m['model'] or m['role']} #{m['last_post']}")
        for e in self.posts:
            lines[1].append(f"{e['seq']} @{e['sender']} {e['body']}")
        if self.posts:
            e = self.posts[self.cursor[1]]
            blocks = [f"@{e['sender']} > " + ", ".join(e["targets"]), e["kind"], e["body"]]
            if e["task"]:
                task = next((t for t in self.state["tasks"] if t["id"] == e["task"]), None)
                if task:
                    blocks.extend(
                        "#" + task["id"] + " " + k + " " + str(task[k])
                        for k in ["state", "avoid", "check", "result", "evidence"]
                        if task[k]
                    )
            for part in blocks:
                lines[2].extend(textwrap.wrap(clean(part), max(1, widths[2] - 2)))
        self.details = lines[2]
        cols = []
        for i in panes:
            cap = ["Members", "Board", "Detail"][i]
            col = [cell(("> " if self.pane == i else "  ") + cap, widths[i])]
            start = max(0, self.cursor[i] - rows + 1) if i != 2 else self.cursor[i]
            for row in range(start, start + rows):
                val = lines[i][row] if row < len(lines[i]) else ""
                col.append(cell(("> " if row == self.cursor[i] else "  ") + val, widths[i]))
            cols.append(col)
        s = self.state["run"]
        headline = f"{s['title']}  |  {s.get('stage', s['phase'])}  |  {s['seq']} posts  |  {s['pending_input']} inputs"
        foot = f"@{self.filter or 'all'}  /{self.query} " + (
            " [search]" if self.typing else " [follow]" if self.follow else ""
        )
        return "\n".join(
            [cell(headline, w)]
            + ["|".join(parts) for parts in zip(*cols)]
            + [
                cell(foot, w),
                cell(
                    "Tab panes   j/k move   g/G ends   o thread   p find   f follow   z zoom   Esc reset   q exit",
                    w,
                ),
            ]
        )


def show(project, run):
    view = View()

    def refresh():
        with board(project, run, True) as h:
            h.scan()
            view.load(h.snapshot())

    refresh()
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print(view.frame(118, 27))
        return
    next_at = 0
    print("\x1b[?1049h\x1b[?25l", end="", flush=True)
    try:
        with keys() as read:
            key = ""
            while True:
                now = time.monotonic()
                if key or now >= next_at:
                    if now >= next_at:
                        refresh()
                        next_at = now + 1
                    if key and not view.key(key):
                        break
                    print(
                        "\x1b[H\x1b[2J" + view.frame(*shutil.get_terminal_size((120, 32))),
                        end="",
                        flush=True,
                    )
                key = read()
    finally:
        print("\x1b[?25h\x1b[?1049l", end="", flush=True)
