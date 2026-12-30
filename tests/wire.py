"""A small client for PostgreSQL's protocol, with nothing but Python's own modules. It does what it is told, message
by message, so that the tests can also do what no driver would."""
import base64, hashlib, hmac, os, socket, struct


class Refused(Exception):
    def __init__(self, fields):
        self.code, self.text, self.place, self.fatal = fields.get("C"), fields.get("M"), fields.get("P"), fields.get("S") == "FATAL"
        super().__init__(f"{self.code}: {self.text}")


class Closed(Exception):
    pass


class Result:
    def __init__(self):
        self.names, self.oids, self.mods, self.forms, self.rows, self.tag, self.columns = [], [], [], [], [], None, False


class Client:
    def __init__(self, port, user="tester", password=None, host="127.0.0.1", login=True, **settings):
        self.s = socket.create_connection((host, port), timeout=60)
        self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.got, self.settings, self.state, self.key = b"", {}, None, None
        if login:
            self.start(user, password, settings)

    def start(self, user, password=None, settings={}):
        body = struct.pack(">I", 196608) + b"".join(k.encode() + b"\0" + v.encode() + b"\0" for k, v in {"user": user, "database": user, **settings}.items()) + b"\0"
        self.s.sendall(struct.pack(">I", len(body) + 4) + body)
        while True:
            k, m = self.next()
            if k == b"E":
                raise Refused(self.fields(m))
            if k == b"R":
                self.login(struct.unpack(">I", m[:4])[0], m[4:], password)
            elif k == b"S":
                self.note(m)
            elif k == b"K":
                self.key = m
            elif k == b"Z":
                self.state = m.decode()
                return

    def login(self, kind, m, password):
        if kind == 10:
            assert b"SCRAM-SHA-256\0" in m
            self.nonce = base64.b64encode(os.urandom(18)).decode()
            self.bare = "n=,r=" + self.nonce
            first = ("n,," + self.bare).encode()
            self.send(b"p", b"SCRAM-SHA-256\0" + struct.pack(">I", len(first)) + first)
        elif kind == 11:
            parts = dict(p.split("=", 1) for p in m.decode().split(","))
            assert parts["r"].startswith(self.nonce)
            salted = hashlib.pbkdf2_hmac("sha256", (password or "").encode(), base64.b64decode(parts["s"]), int(parts["i"]))
            sign = lambda k, t: hmac.new(k, t, hashlib.sha256).digest()
            key = sign(salted, b"Client Key")
            last = "c=biws,r=" + parts["r"]
            whole = f"{self.bare},{m.decode()},{last}".encode()
            proof = bytes(a ^ b for a, b in zip(key, sign(hashlib.sha256(key).digest(), whole)))
            self.proof = base64.b64encode(sign(sign(salted, b"Server Key"), whole)).decode()
            self.send(b"p", f"{last},p={base64.b64encode(proof).decode()}".encode())
        elif kind == 12:
            assert m.decode() == "v=" + self.proof, "the server does not know the password itself"

    # ---- messages

    def send(self, kind, body=b""):
        self.s.sendall(kind + struct.pack(">I", len(body) + 4) + body)

    def take(self, n):
        while len(self.got) < n:
            b = self.s.recv(1 << 20)
            if not b:
                raise Closed()
            self.got += b
        out, self.got = self.got[:n], self.got[n:]
        return out

    def next(self):
        head = self.take(5)
        return head[:1], self.take(struct.unpack(">I", head[1:])[0] - 4)

    def note(self, m):
        k, v, _ = m.split(b"\0")
        self.settings[k.decode()] = v.decode()

    @staticmethod
    def fields(m):
        return {p[:1].decode(): p[1:].decode() for p in m.split(b"\0") if p}

    def results(self, until=b"Z"):
        """Reads up to the client's next turn. Returns the results, or raises the first error."""
        out, r, bad = [], Result(), None
        while True:
            k, m = self.next()
            if k == b"T":
                r.columns, at = True, 2
                for _ in range(struct.unpack(">H", m[:2])[0]):
                    end = m.index(b"\0", at)
                    _, _, oid, _, mod, form = struct.unpack(">IHIhih", m[end + 1:end + 19])
                    r.names.append(m[at:end].decode()); r.oids.append(oid); r.mods.append(mod); r.forms.append(form)
                    at = end + 19
            elif k == b"D":
                row, at = [], 2
                for _ in range(struct.unpack(">H", m[:2])[0]):
                    n = struct.unpack(">i", m[at:at + 4])[0]
                    at += 4
                    row.append(None if n < 0 else m[at:at + n])
                    at += max(n, 0)
                r.rows.append(row)
            elif k in b"CIs":
                r.tag = {b"C": m[:-1].decode(), b"I": "", b"s": "more"}[k]
                out.append(r)
                r = Result()
            elif k == b"E":
                f = self.fields(m)
                bad = bad or Refused(f)
                if f.get("S") == "FATAL":
                    raise bad
            elif k == b"S":
                self.note(m)
            elif k == b"t":
                self.params = list(struct.unpack(f">{(len(m) - 2) // 4}I", m[2:]))
            elif k == b"n":
                r.columns = False
            elif k == b"G" and until == b"G":
                return m
            elif k == b"d":
                r.rows.append(m)
            if k == b"Z":
                self.state = m.decode()
                if bad:
                    raise bad
                if r.columns:
                    out.append(r)
                return out

    # ---- what drivers do

    def all(self, sql):
        self.send(b"Q", sql.encode() + b"\0")
        return self.results()

    def ask(self, sql):
        """The rows of the last statement as text."""
        r = self.all(sql)[-1]
        return [tuple(None if v is None else v.decode() for v in row) for row in r.rows]

    def parse(self, sql, name="", oids=()):
        self.send(b"P", name.encode() + b"\0" + sql.encode() + b"\0" + struct.pack(f">H{len(oids)}I", len(oids), *oids))

    def bind(self, values=(), name="", portal="", binary_in=False, binary_out=False):
        b = portal.encode() + b"\0" + name.encode() + b"\0" + struct.pack(">HHH", 1, int(binary_in), len(values))
        for v in values:
            b += struct.pack(">i", -1) if v is None else struct.pack(">i", len(v)) + v
        self.send(b"B", b + struct.pack(">HH", 1, int(binary_out)))

    def describe(self, kind="P", name=""):
        self.send(b"D", kind.encode() + name.encode() + b"\0")

    def execute(self, portal="", most=0):
        self.send(b"E", portal.encode() + b"\0" + struct.pack(">I", most))

    def sync(self):
        self.send(b"S")
        return self.results()

    def run(self, sql, *values, oids=(), binary=False):
        """One statement with values given as text."""
        self.parse(sql, oids=oids)
        self.bind([None if v is None else str(v).encode() for v in values], binary_out=binary)
        self.describe()
        self.execute()
        return self.sync()[-1]

    def stop(self):
        """Asks to stop what runs, on a connection of its own as the protocol has it."""
        with socket.create_connection(self.s.getpeername()) as s:
            s.sendall(struct.pack(">II", 16, 80877102) + self.key)

    def close(self):
        try:
            self.send(b"X")
        except OSError:
            pass
        self.s.close()
