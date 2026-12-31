"""A web server and an imitation of S3 for tests. Both note what they are asked for. See remote.py.

The first folder of an address says how the server behaves:
/plain      as servers do, with ranges           /whole   knows no ranges
/old        no ranges, no lengths, HTTP/1.0      /moved   sends you to /plain
/busy       says 503 to every other request      /cut     breaks every other answer off half way
/new        another version at every request      /secret  refuses with 403
/dead       always 500                           /slow    sends a little every tenth of a second
/chunked    no ranges, in chunks of any size     /wrong   sends other bytes than it was asked for
/torn       in chunks, every other half of them  /late    answers after a moment
"""
import hashlib, hmac, http.server, os, pathlib, re, threading, time, urllib.parse

class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 256
    def __init__(self, root, handler):
        super().__init__(("127.0.0.1", 0), handler)
        self.root, self.log, self.connections, self.seen, self.lock, self.busy, self.most = pathlib.Path(root), [], 0, {}, threading.Lock(), 0, 0
        self.port = self.server_address[1]
        threading.Thread(target=self.serve_forever, daemon=True).start()
    def clear(self):
        with self.lock: self.log, self.connections, self.seen, self.most = [], 0, {}, 0
    def bytes(self): return sum(x[3] for x in self.log)
    def handle_error(self, request, address): pass

class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def setup(self):
        super().setup()
        with self.server.lock: self.server.connections += 1
    def log_message(self, *_): pass
    def note(self, status, n):
        with self.server.lock: self.server.log.append((self.path, self.headers.get("Range"), status, n))
    def say(self, status, body=b"", headers={}):
        self.note(status, len(body) if self.command != "HEAD" else 0)
        self.send_response(status)
        for k, v in {"Content-Length": str(len(body)), **headers}.items(): self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(body)
    def nth(self):
        with self.server.lock:
            k = (self.path, self.headers.get("Range")); self.server.seen[k] = self.server.seen.get(k, 0) + 1
            return self.server.seen[k]
    def file(self, path, how="plain"):
        """Answers with a file or the part of it that was asked for."""
        size = os.path.getsize(path)
        tag = f'"{size}-{os.stat(path).st_mtime_ns}{time.time_ns() if how == "new" else ""}"'
        r = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if r and how not in ("whole", "old", "chunked", "torn"):
            a, b = (max(size - int(r[2]), 0), size) if r[1] == "" else (int(r[1]), min(int(r[2] or size) + 1, size))
            if a >= b: return self.say(416, b"no such part", {"Content-Range": f"bytes */{size}"})
            if how == "wrong": a, b = a + 1, b + 1
            head = (206, {"Content-Range": f"bytes {a}-{b - 1}/{size}"})
        else: a, b, head = 0, size, (200, {})
        with open(path, "rb") as f: f.seek(a); body = f.read(b - a)
        if how == "old": self.protocol_version, self.close_connection = "HTTP/1.0", True
        self.note(head[0], len(body) if self.command != "HEAD" else 0)
        self.send_response(head[0])
        for k, v in {"ETag": tag, **head[1], **({"Transfer-Encoding": "chunked"} if how in ("chunked", "torn") else {} if how == "old" else {"Content-Length": str(len(body))})}.items(): self.send_header(k, v)
        self.end_headers()
        if self.command == "HEAD": return
        if how == "cut" and self.nth() % 2: self.wfile.write(body[:len(body) // 2]); self.close_connection = True; return
        if how == "slow":
            for i in range(0, len(body), 1000): self.wfile.write(body[i:i + 1000]); self.wfile.flush(); time.sleep(.1)
            return
        if how in ("chunked", "torn"):
            at, n = 0, 1
            # Only that the last chunk is missing says that this is not all.
            torn = how == "torn" and self.nth() % 2
            if torn: body = body[:len(body) // 2]
            while at < len(body): part = body[at:at + n]; self.wfile.write(b"%x\r\n" % len(part) + part + b"\r\n"); at += n; n = min(n * 3 + 1, 100000)
            if torn: self.close_connection = True; return
            self.wfile.write(b"0\r\n\r\n"); return
        self.wfile.write(body)
    def do_HEAD(self): self.do_GET()
    def do_GET(self):
        with self.server.lock: self.server.busy += 1; self.server.most = max(self.server.most, self.server.busy)
        try: self.answer()
        except (BrokenPipeError, ConnectionResetError): self.close_connection = True
        finally:
            with self.server.lock: self.server.busy -= 1

class Web(Handler):
    def answer(self):
        how, _, name = urllib.parse.unquote(self.path.partition("?")[0]).lstrip("/").partition("/")
        if how == "moved": return self.say(302, b"over there", {"Location": f"/plain/{urllib.parse.quote(name)}"})
        if how == "secret": return self.say(403, b"no")
        if how == "dead" or (how == "busy" and self.nth() % 2): return self.say(500 if how == "dead" else 503, b"later")
        if how == "late": time.sleep(.05)
        path = self.server.root / name
        self.file(path, how) if path.is_file() else self.say(404, b"<html>no such page</html>")

KEYS = {"DUCKKEY": ("Quack/Secret+1", ""), "DUCKTEMP": ("tempword", "token+/=1")}

class S3(Handler):
    """Folders of `root` are buckets, reached by path. Those that begin with "far" are in eu-west-1, the others in us-east-1, and "open" needs no key."""
    def refuse(self, status, code, message, more="", headers={}):
        self.say(status, f'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>{code}</Code><Message>{message}</Message>{more}</Error>'.encode(), {"Content-Type": "application/xml", **headers})
    def signed_for(self, place):
        """Checks the signature as Amazon describes it, from what came over the wire. None if it is right, or what is wrong."""
        a = re.fullmatch(r"AWS4-HMAC-SHA256 Credential=([^/]+)/(\d{8})/([^/]+)/s3/aws4_request, ?SignedHeaders=([^,]+), ?Signature=([0-9a-f]{64})", self.headers.get("Authorization") or "")
        if not a: return "AccessDenied", "Access Denied"
        key, day, area, names, theirs = a.groups()
        if key not in KEYS: return "InvalidAccessKeyId", "The AWS Access Key Id you provided does not exist in our records."
        if area != place: return "AuthorizationHeaderMalformed", f"The authorization header is malformed; the region '{area}' is wrong; expecting '{place}'"
        word, token = KEYS[key]
        if (self.headers.get("x-amz-security-token") or "") != token: return "InvalidToken", "The provided token is malformed or otherwise invalid."
        sent = self.headers.get("x-amz-date")
        if abs(time.time() - time.mktime(time.strptime(sent, "%Y%m%dT%H%M%SZ")) + time.timezone) > 900 or sent[:8] != day: return "RequestTimeTooSkewed", "The difference between the request time and the current time is too large."
        if not {"host", "x-amz-date", "x-amz-content-sha256"} <= set(names.split(";")): return "AccessDenied", "There were headers present in the request which were not signed"
        path, _, query = self.path.partition("?")
        query = "&".join(sorted(x if "=" in x else x + "=" for x in query.split("&"))) if query else ""
        text = "\n".join([self.command, path, query, *(f"{n}:{' '.join((self.headers.get(n) or '').split())}" for n in names.split(";")), "", names, self.headers["x-amz-content-sha256"]])
        scope = f"{day}/{area}/s3/aws4_request"
        k = ("AWS4" + word).encode()
        for x in (day, area, "s3", "aws4_request", f"AWS4-HMAC-SHA256\n{sent}\n{scope}\n{hashlib.sha256(text.encode()).hexdigest()}"): k = hmac.new(k, x.encode(), hashlib.sha256).digest()
        if k.hex() != theirs: return "SignatureDoesNotMatch", "The request signature we calculated does not match the signature you provided."
    def answer(self):
        path, _, query = self.path.partition("?")
        bucket, _, key = urllib.parse.unquote(path).lstrip("/").partition("/")
        place = "eu-west-1" if bucket.startswith("far") else "us-east-1"
        if not (self.server.root / bucket).is_dir(): return self.refuse(404, "NoSuchBucket", "The specified bucket does not exist")
        if bucket != "open" and (bad := self.signed_for(place)):
            # Some servers only say it in the text.
            wrong = bad[0] == "AuthorizationHeaderMalformed"
            return self.refuse(400 if wrong else 403, *bad, f"<Region>{place}</Region>" if wrong else "", {} if bucket == "farther" else {"x-amz-bucket-region": place})
        if not key: return self.list(bucket, dict(urllib.parse.parse_qsl(query, keep_blank_values=True)))
        file = self.server.root / bucket / key
        if not file.is_file(): return self.refuse(404, "NoSuchKey", "The specified key does not exist.")
        self.file(file)
    def list(self, bucket, q):
        top = self.server.root / bucket
        want = q.get("prefix", "")
        names = sorted(str(p.relative_to(top)) for p in top.rglob("*") if p.is_file() and str(p.relative_to(top)).startswith(want))
        names = [n for n in names if n > q.get("continuation-token", "")[4:]]
        page = names[:3]
        esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;")
        code = (lambda s: esc(urllib.parse.quote(s, safe="/"))) if q.get("encoding-type") == "url" else esc
        more = f"<IsTruncated>true</IsTruncated><NextContinuationToken>+/= {esc(page[-1])}</NextContinuationToken>" if len(names) > 3 else "<IsTruncated>false</IsTruncated>"
        self.say(200, ('<?xml version="1.0" encoding="UTF-8"?>\n<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">' + f"<Name>{bucket}</Name>{more}" + "".join(f"<Contents><Key>{code(n)}</Key><Size>1</Size></Contents>" for n in page) + "</ListBucketResult>").encode(), {"Content-Type": "application/xml"})
