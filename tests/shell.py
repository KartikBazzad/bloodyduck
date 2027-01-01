#!/usr/bin/env python3
"""Drives the interactive shell through a pseudo-terminal.

A small terminal emulator draws what the program sends, so the checks compare what a user would
see, and where the cursor is, with what plain text would look like.

usage: tests/shell.py [SEED [CHECK ...]]
"""
import concurrent.futures, ctypes, fcntl, os, pty, random, re, select, shutil, signal, stat, struct, subprocess, sys, tempfile
import termios, time, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.environ.get("BLOODYDUCK") or os.path.join(ROOT, "bin", "bloodyduck")
UP, DOWN, RIGHT, LEFT = "\x1b[A", "\x1b[B", "\x1b[C", "\x1b[D"
WORD_LEFT, WORD_RIGHT, DELETE = "\x1b[1;5D", "\x1b[1;5C", "\x1b[3~"
HISTORY = ".bloodyduck_history"


def cells(ch):
    if unicodedata.combining(ch): return 0
    return 2 if unicodedata.east_asian_width(ch) in "WF" else 1


def tty_name(fd):
    """os.ptsname(), which Python has only since 3.13."""
    find = ctypes.CDLL(None).ptsname
    find.restype = ctypes.c_char_p
    return find(fd).decode()

class Screen:
    """The few terminal functions the shell uses. Anything else is an error."""
    def __init__(self, rows, cols):
        self.rows, self.cols, self.lines, self.y, self.x = rows, cols, [[]], 0, 0
        self.full = False  # The last column was just written: the next character wraps.
        self.left = ""

    def feed(self, text):
        text, self.left = self.left + text, ""
        i = 0
        while i < len(text):
            c = text[i]
            if c == "\x1b":
                if text.startswith("\x1b]8;;\x1b\\", i): i += 7; continue  # The end of a link, sent on every abnormal exit.
                m = re.compile(r"\x1b\[([?\d;]*)([A-Za-z])").match(text, i)
                if not m:
                    if len(text) - i < 12: self.left = text[i:]; return
                    raise AssertionError("unexpected sequence %r" % text[i:i + 12])
                self.control(m[1], m[2])
                i = m.end()
                continue
            if c == "\r": self.x, self.full = 0, False
            elif c == "\n": self.down(); self.full = False
            elif c == "\a": pass
            elif c == "\b": self.x = max(self.x - 1, 0)
            elif ord(c) < 32: raise AssertionError("control character %r on screen" % c)
            else: self.put(c)
            i += 1

    def control(self, args, last):
        n = int(args) if args.isdigit() else 1
        if last == "h" or last == "l": assert args == "?2004", args; return
        if last == "A": self.y = max(self.y - n, len(self.lines) - self.rows, 0)
        elif last == "C": self.x = min(self.x + n, self.cols - 1)
        elif last == "H": self.y, self.x = max(len(self.lines) - self.rows, 0), 0
        elif last == "J":
            if args == "2": del self.lines[max(len(self.lines) - self.rows, 0):]; self.lines.append([]); self.y = len(self.lines) - 1
            else: del self.lines[self.y + 1:]; del self.lines[self.y][self.x:]
        else: raise AssertionError("unexpected sequence %r%s" % (args, last))
        self.full = False

    def down(self):
        self.y += 1
        if self.y == len(self.lines): self.lines.append([])

    def put(self, c):
        w = cells(c)
        line = self.lines[self.y]
        if w == 0:
            if line: line[-1] += c
            return
        if self.full or self.x + w > self.cols: self.down(); self.x, self.full = 0, False; line = self.lines[self.y]
        line += [" "] * (self.x - len(line))
        line[self.x:self.x + w] = [c] + [""] * (w - 1)
        self.x += w
        if self.x >= self.cols: self.x, self.full = self.cols - 1, True

    def text(self): return "\n".join("".join(l).rstrip() for l in self.lines)

    def cursor(self):
        """The line it is on, and the text before it."""
        return "".join(self.lines[self.y][:self.x])


class Shell:
    """The program in a terminal of its own, started by a parent that does what a shell does for
    job control: the program alone is in the foreground, and can be stopped and continued."""
    def __init__(self, *args, rows=24, cols=80, home=None, term="xterm-256color", stdout=None, env=None):
        self.home = home or tempfile.mkdtemp(dir=WORK)
        env = {"PATH": os.environ["PATH"], "HOME": self.home, "TERM": term, **(env or {})}
        env = {k: v for k, v in env.items() if v is not None}
        news, tell = os.pipe()
        orders, self.order = os.pipe()
        self.leader, self.fd = pty.fork()
        if self.leader == 0:
            os.close(self.order)
            try: self.lead(args, env, tell, orders, stdout)
            finally: os._exit(0)
        os.close(tell); os.close(orders)
        self.news = news
        self.tty = os.open(tty_name(self.fd), os.O_RDWR | os.O_NOCTTY)
        self.size(rows, cols)
        # Settings nobody has by default, so that putting back "normal" ones does not count.
        mode = termios.tcgetattr(self.tty)
        mode[3] &= ~termios.ECHOK
        mode[6][termios.VQUIT] = b"\x07"
        termios.tcsetattr(self.tty, termios.TCSANOW, mode)
        self.before = termios.tcgetattr(self.tty)
        self.screen, self.raw, self.told, self.half = Screen(rows, cols), b"", "", b""
        self.tell("go")
        self.pid = int(self.hear(r"pid (\d+)")[1])

    @staticmethod
    def lead(args, env, tell, orders, stdout):
        os.read(orders, 1)
        signal.signal(signal.SIGTTOU, signal.SIG_IGN)
        pid = os.fork()
        if pid == 0:
            os.setpgid(0, 0)
            os.tcsetpgrp(0, os.getpid())
            # Ctrl-C would be ignored if this script was started in the background.
            for sig in (signal.SIGTTOU, signal.SIGTSTP, signal.SIGINT, signal.SIGQUIT, signal.SIGHUP): signal.signal(sig, signal.SIG_DFL)
            if stdout: os.dup2(os.open(stdout, os.O_WRONLY | os.O_CREAT), 1)
            os.execve(BIN, [BIN, *args], env)
        os.write(tell, b"pid %d\n" % pid)
        while True:
            _, status = os.waitpid(pid, os.WUNTRACED)
            if not os.WIFSTOPPED(status): break
            os.tcsetpgrp(0, os.getpid())
            os.write(tell, b"stopped\n")
            os.read(orders, 1)
            os.tcsetpgrp(0, pid)
            os.killpg(pid, signal.SIGCONT)
        os.write(tell, b"exit %d\n" % os.waitstatus_to_exitcode(status))
        # The terminal goes away with its session, so stay until its settings are checked.
        os.read(orders, 1)

    def tell(self, _): os.write(self.order, b"x")

    def hear(self, pattern, within=8):
        end = time.time() + within
        while not (m := re.search(pattern, self.told)):
            self.pump(0.01)
            if select.select([self.news], [], [], 0)[0]: self.told += os.read(self.news, 100).decode()
            if time.time() > end: raise AssertionError("no %r within %d s; screen:\n%s" % (pattern, within, self.screen.text()))
        self.told = self.told[m.end():]
        return m

    def pump(self, wait):
        while select.select([self.fd], [], [], wait)[0]:
            try: got = os.read(self.fd, 65536)
            except OSError: return
            if not got: return
            self.raw += got
            data = self.half + got
            keep = next((k for k in (1, 2, 3) if len(data) >= k and data[-k] >= 0xC0 and len(data[-k:]) < (4 if data[-k] >= 0xF0 else 3 if data[-k] >= 0xE0 else 2)), 0)
            self.half = data[len(data) - keep:] if keep else b""
            self.screen.feed(data[:len(data) - keep].decode("utf-8", "replace"))
            wait = 0

    def keys(self, *keys):
        data = "".join(keys).encode()
        while data:
            self.pump(0)
            if select.select([], [self.fd], [], 0.05)[1]: data = data[os.write(self.fd, data[:512]):]

    def until(self, what, within=8):
        """Waits until `what` is on screen, or is true."""
        # Cells of a result are padded: "│ 1 │" also finds "│      1 │".
        cell = re.compile("│ *" + re.escape(what[2:])) if isinstance(what, str) and what.startswith("│ ") else None
        test = what if callable(what) else (lambda: cell.search(self.screen.text())) if cell else (lambda: what in self.screen.text())
        end = time.time() + within
        while not test():
            self.pump(0.01)
            if time.time() > end: raise AssertionError("not within %d s: %s\nscreen:\n%s\nraw: %r" % (within, what, self.screen.text()[-4000:], self.raw[-600:]))
        return self

    def ready(self, text="", cursor=None):
        """Waits for the prompt with `text` typed, and the cursor behind it (or behind `cursor`)."""
        lines = [("duck> " if i == 0 else "  ..> ") + l for i, l in enumerate(text.split("\n"))]
        at = lines[-1] if cursor is None else cursor
        def there():
            s = self.screen.text().split("\n")
            return s[-len(lines):] == [l.rstrip() for l in lines] and self.screen.cursor() == at
        return self.until(there)

    def blank(self):
        """Waits for an empty prompt, whatever is above it."""
        return self.until(lambda: self.screen.text().endswith("duck>") and self.screen.cursor() == "duck> ")

    def prompts(self): return sum(l.startswith("duck>") for l in self.screen.text().split("\n"))

    def run(self, sql, *answers):
        # The prompt that is there now is not the one to wait for: between two prompts the terminal
        # is not raw, and Linux would swallow a Ctrl-D that came then.
        old = self.prompts()
        self.keys(sql, "\r")
        for a in answers: self.until(a)
        self.until(lambda: self.prompts() > old)
        return self.ready()

    def size(self, rows, cols): fcntl.ioctl(self.tty, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

    def mode(self): return termios.tcgetattr(self.tty)
    def is_raw(self): return not self.mode()[3] & termios.ICANON

    def restored(self):
        # PENDIN only says that the terminal has typed-ahead input to go through again.
        a, b = self.mode(), [*self.before]
        a[3] &= ~termios.PENDIN; b[3] &= ~termios.PENDIN
        return a == b

    def ended(self, status=0):
        """Waits for the program to end, and checks how it left the terminal."""
        got = int(self.hear(r"exit (-?\d+)")[1])
        self.pump(0.05)
        assert got == status, "exit status %d, not %d; screen:\n%s" % (got, status, self.screen.text())
        assert self.restored(), "terminal settings were not restored: %r, not %r" % (self.mode(), self.before)
        assert self.raw.rfind(b"\x1b[?2004l") >= self.raw.rfind(b"\x1b[?2004h"), "pasted text is still marked"
        self.close()

    def close(self):
        if self.fd is None: return
        try: os.kill(self.pid, signal.SIGKILL)
        except OSError: pass
        for fd in (self.order, self.news, self.tty, self.fd): os.close(fd)
        self.fd = None
        try: os.kill(self.leader, signal.SIGKILL)
        except OSError: pass
        os.waitpid(self.leader, 0)

    def saved(self):
        with open(os.path.join(self.home, HISTORY), "rb") as f: return f.read().decode().splitlines()


def paste(text): return "\x1b[200~" + text.replace("\n", "\r") + "\x1b[201~"


def editing():
    s = Shell().ready()
    s.keys("selct 42;" + LEFT * 6 + "e"); s.ready("select 42;", "duck> sele")
    s.keys("\r"); s.until("│ 42 │"); s.ready()
    s.keys("b c", "\x01", "a ", "\x05", " d"); s.ready("a b c d")
    s.keys("\x1b[H", RIGHT, "\x1b[F", "\x7f"); s.ready("a b c ")
    s.keys(WORD_LEFT * 2, DELETE); s.ready("a  c ", "duck> a ")
    s.keys("\x15"); s.ready(" c ", "duck> ")
    s.keys("\x0b"); s.ready("")
    s.keys("one two three", "\x17"); s.ready("one two ")
    s.keys("\x1bb", "\x0b"); s.ready("one ")
    s.keys("\x04", LEFT, "\x04"); s.ready("one")
    s.keys("\x0c"); s.until(lambda: s.screen.y == max(len(s.screen.lines) - 24, 0)); s.ready("one")
    s.keys("\x15", "\x04"); s.ended()


def leaving():
    s = Shell().ready()
    s.keys("select 1", "\x03"); s.until("select 1^C"); s.ready()
    s.keys("select\r"); s.ready("select\n")
    s.keys("2", "\x03"); s.ready()
    s.keys("\x03"); s.ready()
    s.run("select 3;", "│ 3 │")
    s.run("select nope;", "Error"); s.run("select 4;", "│ 4 │")
    s.keys("\x04"); s.ended()
    s = Shell().ready()
    s.keys(".quit\r"); s.ended()


def statements():
    s = Shell().ready()
    s.keys("select 'a;'\r"); s.ready("select 'a;'\n")
    s.keys(" as x\r"); s.ready("select 'a;'\n as x\n")
    s.keys("; -- done\r"); s.until("│ a;"); s.ready()
    # All of it comes back at once, and can be changed in the first line.
    s.keys(UP); s.ready("select 'a;'\n as x\n; -- done")
    s.keys(UP * 2, "\x05", LEFT, "b"); s.ready("select 'a;b'\n as x\n; -- done", "duck> select 'a;b")
    s.keys("\r"); s.until("│ a;b"); s.ready()
    s.keys(DOWN); s.ready()
    s.keys("draft", UP * 1, DOWN); s.ready("draft")
    s.keys("\x03"); s.ready()
    s.run(".mode csv"); s.run("select 5 as five;", "\nfive\n5\n")
    s.run(""); s.run("")
    s.keys("\x04"); s.ended()
    assert s.saved() == ["select 'a;'\\n as x\\n; -- done", "select 'a;b'\\n as x\\n; -- done", ".mode csv", "select 5 as five;"], s.saved()


def history():
    s = Shell().ready()
    for _ in range(2): s.run("select 1;", "│ 1 │")
    s.run("select 'é\\n日本';", "日本"); s.run("select 1;")
    path = os.path.join(s.home, HISTORY)
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    s.keys("\x04"); s.ended()
    assert s.saved() == ["select 1;", "select 'é\\\\n日本';", "select 1;"], s.saved()
    os.chmod(path, 0o644)
    s = Shell(home=s.home).ready()
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    s.keys(UP * 2); s.ready("select 'é\\n日本';")
    s.keys(UP * 9); s.ready("select 1;")
    # Killed without a chance to save: nothing is lost, because every statement is saved at once.
    s.keys("\x15"); s.run("select 7;", "│ 7 │")
    os.kill(s.pid, signal.SIGKILL); s.hear(r"exit -9"); s.close()
    assert s.saved()[-1] == "select 7;"
    # A file that grew too long is cut back, and stays private.
    with open(path, "w") as f: f.writelines("select %d;\n" % i for i in range(2500))
    s = Shell(home=s.home).ready()
    s.keys(UP); s.ready("select 2499;")
    s.keys("\x15"); s.run("select 0;")
    s.keys("\x04"); s.ended()
    assert len(s.saved()) == 1000 and s.saved()[-2:] == ["select 2499;", "select 0;"]
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    with open(path, "w") as f: f.writelines("select '%s';\n" % ("x" * 9990) for i in range(500)); f.write("select 8;\n")
    s = Shell(home=s.home).ready()
    s.keys(UP); s.ready("select 8;")
    s.keys("\x15"); s.run("select 0;")
    s.keys("\x04"); s.ended()
    assert os.path.getsize(path) <= 1 << 20 and s.saved()[-2:] == ["select 8;", "select 0;"]
    # A link stays a link.
    home = tempfile.mkdtemp(dir=WORK)
    os.symlink(path, os.path.join(home, HISTORY))
    s = Shell(home=home).ready()
    s.keys(UP); s.ready("select 0;")
    s.keys("\x15"); s.run("select 6;")
    s.keys("\x04"); s.ended()
    assert os.path.islink(os.path.join(home, HISTORY)) and s.saved()[-1] == "select 6;"


def broken_history():
    def works(home, **more):
        s = Shell(home=home, **more).ready()
        s.run("select 1;", "│ 1 │"); s.keys(UP); s.ready("select 1;")
        s.keys("\x15\x04"); s.ended()
    works(None, env={"HOME": None})
    works(os.path.join(WORK, "missing"))
    home = tempfile.mkdtemp(dir=WORK); os.chmod(home, 0o500); works(home); os.chmod(home, 0o700)
    home = tempfile.mkdtemp(dir=WORK); os.mkdir(os.path.join(home, HISTORY)); works(home)
    home = tempfile.mkdtemp(dir=WORK); os.mkfifo(os.path.join(home, HISTORY)); works(home)
    home = tempfile.mkdtemp(dir=WORK); os.symlink("/dev/null", os.path.join(home, HISTORY)); works(home)
    home = tempfile.mkdtemp(dir=WORK); path = os.path.join(home, HISTORY)
    with open(path, "w") as f: f.write("select 9;\n")
    os.chmod(path, 0); works(home)
    # Bytes that are not text, and sequences that would act on the terminal.
    home = tempfile.mkdtemp(dir=WORK)
    with open(os.path.join(home, HISTORY), "wb") as f: f.write(b"\xff\xfe\x00\n\n\x1b[2Jselect\\n 9;\\")
    s = Shell(home=home).ready()
    s.keys(UP); s.ready("[2Jselect\n 9;\\")
    s.keys("\x03"); s.ready(); s.keys("\x04"); s.ended()


def expected(text, at, cols):
    """The lines a terminal shows for the prompt and `text`, a list of characters, and the place
    of the cursor before character `at`."""
    def show(part):
        t = Screen(1000, cols)
        t.feed("duck> " + "".join(part).replace("\n", "\r\n  ..> "))
        return t
    lines, head = ["".join(l).rstrip() for l in show(text).lines], show(text[:at])
    ends = at == len(text) or text[at] == "\n"
    if head.full:
        # Behind a full line, the cursor stands on a line of its own.
        if ends: lines.insert(head.y + 1, "")
        return lines, head.y + 1, 0
    # Before a wide character that does not fit, it stands where that character went.
    if not ends and head.x + cells(text[at][0]) > cols: return lines, head.y + 1, 0
    return lines, head.y, head.x


def random_keys(rng):
    """Random editing against a simple model, on terminals of any size."""
    chars = list("abc  ;_'9") + ["é", "日", "本", "ß", "👍", "e\u0301"]
    for _ in range(12):
        cols, rows = rng.choice([9, 17, 40, 80]), rng.choice([60, 200])
        s = Shell(rows=rows, cols=cols).blank()
        text, at = [], 0
        for step in range(60):
            kind = rng.random()
            if kind < 0.55:
                more = rng.choices(chars, k=rng.randint(1, 9)); text[at:at] = more; at += len(more); s.keys("".join(more))
            elif kind < 0.60: text[at:at] = ["a", "\n", "b"]; at += 3; s.keys(paste("a\nb"))
            elif kind < 0.72: n = rng.randint(1, 12); at = max(at - n, 0); s.keys(LEFT * n)
            elif kind < 0.80: n = rng.randint(1, 12); at = min(at + n, len(text)); s.keys(RIGHT * n)
            elif kind < 0.86:
                if at: at -= 1; del text[at]
                s.keys("\x7f")
            elif kind < 0.90: del text[at:at + 1]; s.keys(DELETE)
            else:
                start = max((i + 1 for i in range(at) if text[i] == "\n"), default=0)
                end = next((i for i in range(at, len(text)) if text[i] == "\n"), len(text))
                key = rng.choice("AEKU")
                if key == "A": at = start; s.keys("\x01")
                elif key == "E": at = end; s.keys("\x05")
                elif key == "K" and end > at and rng.random() < 0.5: del text[at:end]; s.keys("\x0b")
                elif key == "U" and start < at and rng.random() < 0.5: del text[start:at]; at = start; s.keys("\x15")
            lines, y, x = expected(text, at, cols)
            def same():
                top = s.screen.y - y
                return s.screen.x == x and top >= 0 and s.screen.text().split("\n")[top:] == lines
            try: s.until(same, 5)
            except AssertionError: raise AssertionError("step %d, %d columns, text %r, cursor %d\nwant (%d, %d):\n%s\ngot (%d, %d):\n%s" % (step, cols, "".join(text), at, y, x, "\n".join(lines), s.screen.y, s.screen.x, s.screen.text()))
        s.keys("\x03"); s.blank(); s.keys("\x04"); s.ended()


def wide_and_narrow():
    s = Shell(cols=20).blank()
    s.keys("select 'é日本👍';", LEFT * 2)
    s.keys("x\r"); s.until("│ é日本👍x"); s.blank()
    # Longer than the screen is high: the part around the cursor is shown, and all of it at the end.
    s.close()
    s = Shell(rows=8, cols=40).blank()
    s.keys(paste("select 0\n" + "".join(",%d\n" % i for i in range(1, 30)) + ";")); s.until("  ..> ,29\n  ..> ;")
    s.keys(UP * 30)
    s.keys("\x01"); s.until(lambda: s.screen.cursor() == "duck> " and "  ..> ,29" not in s.screen.text().split("\n")[s.screen.y:])
    s.keys("\r"); s.until("1 row"); s.blank()
    whole = "duck> select 0\n" + "".join("  ..> ,%d\n" % i for i in range(1, 30)) + "  ..> ;\n"
    assert whole in s.screen.text(), s.screen.text()
    s.keys("\x04"); s.ended()


def pasting():
    s = Shell().ready()
    s.keys(paste("select 1\n  as a;\n\nselect 2 as b;")); s.ready("select 1\n  as a;\n\nselect 2 as b;")
    s.keys("\r"); s.until("│ 1 │"); s.until("│ 2 │"); s.ready()
    s.keys(paste(".mode csv\nselect 3 as c;\n.mode box\n")); s.keys("\r"); s.until("\nc\n3\n"); s.blank()
    # A terminal that does not mark pasted text: each statement runs when its line ends.
    s.keys("".join("select %d\r + 1000;\r" % i for i in range(60)))
    s.until("│ 1059 │"); s.blank()
    for i in range(60): s.until("│ %d │" % (1000 + i))
    big = "select length('" + "x" * 100000 + "') as n;"
    s.keys(paste(big)); s.keys("\r"); s.until("│ 100000 │", 15); s.blank()
    s.keys("\x04"); s.ended()


def completing():
    s = Shell().ready()
    s.run("create table sightings(species text, weight double);", "sightings")
    s.keys("sel\t"); s.ready("select ")
    s.keys("spe\tfrom si\t"); s.ready("select species from sightings ")
    s.keys("\x15da\t"); s.ready("date")
    s.keys("\t"); s.until("date  date_diff  date_part  date_trunc"); s.ready("date")
    s.keys("\x15.sc\tsightings\r"); s.until("CREATE TABLE sightings(species VARCHAR, weight DOUBLE);"); s.ready()
    s.keys("\t"); s.ready(); s.keys("\x04"); s.ended()


SLOW = "select sum(a.range * b.range) from range(3000000) a, range(3000000) b;"


# Statements that would take minutes, each in another part of the program.
LONG = ["select count(*) from range(3000000) a join range(3000000) b on a.range < b.range;",
        "select count(distinct md5((range % 1000)::varchar)) from range(10000000000);",
        "create table t as select a.range from range(3000000) a, range(3000000) b where a.range + b.range < 0;",
        "copy (select a.range from range(3000000) a, range(3000000) b where a.range + b.range < 0) to '%s';"]


def stopped(s, sql, wait=0.2, keys="\x03"):
    """Presses Ctrl-C while `sql` runs, and waits for the prompt."""
    s.keys("\x0c", sql, "\r"); s.until(lambda: not s.is_raw()); s.pump(wait)
    t = time.time()
    s.keys(keys); s.until("Interrupted\nduck>"); s.ready()
    assert time.time() - t < 2, "stopped only after %.1f s: %s" % (time.time() - t, sql)


def interrupted():
    """Ctrl-C stops the statement that is running, and the program goes on."""
    s = Shell().ready()
    stopped(s, SLOW); assert "^C\nInterrupted\nduck>" in s.screen.text()
    never = os.path.join(s.home, "never.csv")
    for sql in LONG: stopped(s, sql % never if "%s" in sql else sql)
    assert not os.path.exists(never)
    s.keys("\x0c"); s.until(lambda: s.prompts() == 1); s.run("show tables;", "0 rows")
    # The rest of the line is not run either. What is typed next is, however often Ctrl-C was pressed.
    stopped(s, SLOW + " select 77;", keys="\x03\x03\x03")
    assert "│ 77 │" not in s.screen.text()
    s.run("select 78;", "│ 78 │")
    script = os.path.join(s.home, "slow.sql")
    with open(script, "w") as f: f.write(SLOW + "\ncreate table after_it (a int);\n")
    stopped(s, ".read " + script)
    s.keys("\x0c"); s.until(lambda: s.prompts() == 1); s.run("show tables;", "0 rows")
    # In a transaction it counts as a statement that failed.
    s.run("create table k as select 5 x;", "created")
    stopped(s, "begin; update k set x = 6; " + SLOW)
    s.run("select x from k;", "Error"); s.run("rollback;", "rolled back"); s.run("select x + 50 from k;", "│ 55 │")
    # A long result stops as well.
    s.run(".mode csv"); s.keys("\x0cselect range + 1000000 from range(2000000);\r")
    # Its many lines go past the picture of the screen, which would take minutes to draw them.
    show = s.screen.feed
    s.screen.feed = lambda text: None
    # pump() and keys() read for as long as more comes, which can be all of it. The program waits if nobody reads on.
    while b"1000050" not in s.raw:
        assert select.select([s.fd], [], [], 8)[0], "no long result"
        s.raw += os.read(s.fd, 4096)
    os.write(s.fd, b"\x03"); s.until(lambda: b"Interrupted\r\n" in s.raw)
    s.until(lambda: s.raw.endswith(b"duck> \r\x1b[6C")); assert b"2999999" not in s.raw
    s.screen.feed = show
    s.keys("\x04"); s.ended()
    # Outside of the line editor, Ctrl-C ends the program.
    for args, term in (("-c", "select 'running' as it;" + SLOW), "xterm"), ((), "dumb"):
        s = Shell(*args, term=term)
        if args: s.until("│ running │")
        else: s.until("duck>"); s.keys(SLOW, "\n")
        s.pump(0.4); s.keys("\x03"); s.ended(-signal.SIGINT)


def during_a_query():
    """The query runs with the user's settings."""
    s = Shell().ready()
    s.keys(SLOW, "\r"); s.until(lambda: not s.is_raw()); s.pump(0.3)
    assert s.restored() and s.is_raw() is False
    s.keys("\x07"); s.ended(-signal.SIGQUIT)
    # What is typed while a statement runs is there afterwards, also an unfinished line.
    s = Shell().ready()
    fifo = os.path.join(WORK, "slow.sql"); os.mkfifo(fifo)
    s.keys(".read %s\r" % fifo); s.until(lambda: not s.is_raw())
    s.keys("select 11;\nselect 1"); s.pump(0.2)
    with open(fifo, "w") as f: f.write("select 10;")
    s.until("│ 10 │"); s.until("│ 11 │"); s.ready("select 1")
    s.keys("2;\r"); s.until("│ 12 │"); s.ready(); s.keys("\x04"); s.ended()


def killed():
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT, signal.SIGSEGV, signal.SIGABRT):
        s = Shell().ready()
        s.keys("select 1"); s.ready("select 1")
        assert s.is_raw()
        os.kill(s.pid, sig); s.ended(-sig)
    # An interrupt that does not come from the keyboard changes nothing about what is typed.
    s = Shell().ready()
    s.keys("select 1"); s.ready("select 1"); os.kill(s.pid, signal.SIGINT); s.pump(0.05)
    s.keys("2;\r"); s.until("│ 12 │"); s.ready(); s.keys("\x04"); s.ended()
    # Stopped with Ctrl-Z, and continued.
    s = Shell().ready()
    s.keys("select 5", "\x1a"); s.hear("stopped"); s.pump(0.05)
    assert s.restored() and b"\x1b[?2004l" in s.raw[-60:]
    s.tell("go on"); s.ready("select 5")
    s.keys("5;\r"); s.until("│ 55 │"); s.ready(); s.keys("\x04"); s.ended()


def resizing():
    s = Shell(cols=60).ready()
    s.keys("select " + "1 + " * 20 + "1;"); s.pump(0.2)
    s.size(24, 90); s.screen = Screen(24, 90)
    s.screen.feed("duck> select " + "1 + " * 20 + "1;")
    s.keys(LEFT); s.until(lambda: s.screen.y == 1); s.keys("0")
    s.until(lambda: s.screen.text() == "duck> select " + ("1 + " * 20)[:77] + "\n" + ("1 + " * 20)[77:] + "10;")
    s.keys("\r"); s.until("1 row"); s.blank(); s.keys("\x04"); s.ended()


def without_an_editor():
    """Anything that is not a terminal with cursor movement works as it always did."""
    s = Shell(term="dumb").blank()
    assert not s.is_raw()
    s.keys("select\n"); s.until("\n  ..>"); s.keys("7;\n"); s.until("│ 7 │"); s.keys("\x04"); s.ended()
    assert b"\x1b" not in s.raw and not os.path.exists(os.path.join(s.home, HISTORY))
    out = os.path.join(WORK, "out")
    open(out, "w").close()
    s = Shell(stdout=out); s.keys("select 7;\n"); s.until(lambda: "      7 │" in open(out).read()); s.keys("\x04"); s.ended()
    assert "\x1b" not in open(out).read()
    home = tempfile.mkdtemp(dir=WORK)
    env = {**os.environ, "HOME": home, "TERM": "xterm"}
    p = subprocess.run([BIN, "-csv"], input=b".mode json\nselect 1 as a;\n.mode csv\nselect\n2 as b;select 3 as c", capture_output=True, env=env)
    assert (p.returncode, p.stdout, p.stderr) == (0, b'[\n{"a":1}\n]\nb\n2\nc\n3\n', b""), p
    p = subprocess.run([BIN], input=b"select nope;\nselect 1;\n", capture_output=True, env=env)
    assert p.returncode == 1 and p.stdout == b"" and b"Error" in p.stderr, p
    assert os.listdir(home) == []


CHECKS = [editing, leaving, statements, history, broken_history, random_keys, wide_and_narrow, pasting, completing,
          interrupted, during_a_query, killed, resizing, without_an_editor]


def attempt(name, seed):
    """Runs one check in a folder of its own: its name, seconds, and what failed."""
    global WORK
    WORK = tempfile.mkdtemp(prefix="bloodyduck-shell-")
    t0 = time.time()
    try: globals()[name](*([random.Random(seed)] if name == "random_keys" else [])); problem = None
    except Exception as e: problem = str(e) if isinstance(e, AssertionError) else repr(e)
    finally: shutil.rmtree(WORK, ignore_errors=True)
    return name.replace("_", " "), time.time() - t0, problem


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    only = sys.argv[2:] or [c.__name__ for c in CHECKS]
    failed = 0
    with concurrent.futures.ProcessPoolExecutor(4) as pool:
        for name, took, problem in pool.map(attempt, only, [seed] * len(only)):
            print(f"FAIL  {name}: {problem}" if problem else f"ok    {name:<20} {took:.1f} s", flush=True)
            failed += problem is not None
    print(f"{len(only) - failed} of {len(only)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__": sys.exit(main())
