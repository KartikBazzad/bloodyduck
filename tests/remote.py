#!/usr/bin/env python3
"""Files from the web and from S3, read from servers that are part of these tests (web.py), against the same files on the disk.

remote.py [PART ...]
  servers   servers of all kinds, good and bad ones      needed   only what a query needs is fetched, and nothing twice
  s3        keys, lists, regions and secrets             theirs   the same as DuckDB, if that can read from the web here
  stop      Ctrl-C, timeouts and what is left behind     serve    `bloodyduck serve`, which reads files only if it may
  library   the Python package                           (needs tools/build-lib.sh)
"""
import csv, io, os, pathlib, random, re, signal, subprocess, sys, tempfile, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import web
ROOT = pathlib.Path(__file__).resolve().parent.parent
DUCK = os.environ.get("BLOODYDUCK") or str(ROOT / "bin/bloodyduck")
# Whatever goes wrong here, nothing reaches the internet.
ENV = {**{k: v for k, v in os.environ.items() if not k.startswith("AWS") and not k.lower().endswith("_proxy")}, "https_proxy": "http://127.0.0.1:1", "no_proxy": "127.0.0.1", "TZ": "UTC", "HOME": "/nowhere"}
TMP = tempfile.TemporaryDirectory(prefix="remote")
TOP = pathlib.Path(TMP.name)
KEYS = {"AWS_ACCESS_KEY_ID": "DUCKKEY", "AWS_SECRET_ACCESS_KEY": web.KEYS["DUCKKEY"][0]}

def ours(q, code=0, **env):
    """What a script prints, or its error message if `code` is 1."""
    p = subprocess.run([DUCK, "-csv", "-c", q], capture_output=True, text=True, timeout=100, env={**ENV, **env}, cwd=TOP)
    assert p.returncode == code, f"{q}\nended with {p.returncode}: {p.stderr[:500]}{p.stdout[:200]}"
    return p.stderr.strip() if code else p.stdout

def write(name, text):
    p = TOP / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text if isinstance(text, bytes) else text.encode())

def rows(n, seed=1):
    r = random.Random(seed)
    return "id,name,when,x,note\n" + "".join(f'{i},{r.choice(["Ann", "Bob", "Zoë"])},2024-{i % 12 + 1:02}-{i % 28 + 1:02},{r.randrange(10**6) / 100},"{"q, " * (i % 5)}""{i}\n"""\n' for i in range(n))

def make():
    write("data/small.csv", rows(500)); write("data/big.csv", rows(150000)); write("data/empty.csv", ""); write("data/one.csv", "a\n1\n"); write("data/no.parquet", "this is not a Parquet file, whatever its name says")
    # What is looked at first ends in the middle of a record, and the first lines are longer than that.
    write("data/late.csv", "a,b\n" + "".join(f'{i},"{"x" * 7}"\n' for i in range(400000)) + "word,z\n"); write("data/long.csv", "a,b\n" + f'1,"{"y" * 5000000}"\n2,z\n')
    write("data/small.json", "".join(f'{{"id": {i}, "l": [{i}, null], "s": {{"a": "é{i}"}}}}\n' for i in range(500))); write("data/arr.json", "[" + ",\n".join(f'{{"id": {i}, "t": "{"v" * 50}"}}' for i in range(100000)) + "]")
    write("data/sp ace+&%41é.csv", "a\n5\n")
    ours("""copy (select range id, 'n' || range % 100 as name, range * 1.5 x, case when range % 10 > 0 then date '2020-01-01' + (range // 1000)::int end d, md5(range::varchar) wide from range(1000000)) to 'data/wide.parquet';
      copy (select range id, [range, null, range % 3] l, {'a': 'x' || range, 'b': [{'c': range}]} s, repeat('t', 10) t from range(300000)) to 'data/nested.parquet'; copy (select 1 a where false) to 'data/none.parquet'; copy (select 1 a, 'é' b) to 'data/tiny.parquet'""")
    ours("""copy (select range id, range % 12 m, 2020 + range % 3 y, 'v' || range v, md5(range::varchar) w from range(300000)) to 'data/parts' (format parquet, partition_by (y, m)); copy (select range id, range % 4 k, 'v' || range v from range(20000)) to 'data/texts' (format csv, partition_by (k))""")
    for b in ("ducks", "far", "farther", "open"):
        for i in range(8): write(f"s3/{b}/k/y={2020 + i % 2}/ä &+{i}.csv", f"a,note\n{i},{'x' * (i + 1)}\n")
        for f in ("wide.parquet", "nested.parquet", "small.csv", "arr.json"): os.link(TOP / f"data/{f}", TOP / f"s3/{b}/{f}")

QUERIES = {
    "small.csv": ["from {}", "select count(*), sum(x), max(note) from {} where name <> 'Bob'"], "big.csv": ["select count(*), sum(id), max(\"when\"), min(note), sum(x) from {}", "select name, count(*) from {} where id % 7 = 3 group by all order by all"],
    "empty.csv": ["from {}"], "one.csv": ["from {}"], "late.csv": ["describe from {}", "select count(*), max(b) from {}"], "long.csv": ["select a, len(b) from {}"], "small.json": ["from {}"], "arr.json": ["select count(*), sum(id), min(t) from {}"],
    "sp%20ace+&%2541%C3%A9.csv": ["from {}"], "none.parquet": ["from {}"], "tiny.parquet": ["from {}"],
    "wide.parquet": ["select count(*) from {}", "select sum(id), max(wide), min(x), count(d) from {}", "select * from {} where id between 700000 and 700010 order by id", "select name, count(*), max(d) from {} group by all order by all", "select * from {} order by wide limit 5", "from {} limit 3",
        "select count(*) from {} a join {} b using (id) where b.x < 100", "select (select max(id) from {}), count(*) from {} where d is null", "describe from {}", "summarize select d from {}"],
    "nested.parquet": ["select sum(id), sum(l[1]), max(s.a), max(s.b[1].c) from {}", "select * from {} where id % 60000 = 7 order by id", "select count(t) from {}"]}

def outcome(q):
    p = subprocess.run([DUCK, "-csv", "-c", q], capture_output=True, text=True, timeout=100, env=ENV, cwd=TOP)
    # The sum of fractions depends a little on their order.
    return p.returncode, re.sub(r"\d+\.\d{6,}", lambda m: f"{float(m[0]):.12g}", p.stdout), re.sub(r"http://127[^\"]*", "FILE", p.stderr).replace("data/", "FILE")

def same(s, how, name):
    for q in QUERIES[name]:
        want = outcome(q.replace("{}", "'data/" + urllib.parse.unquote(name).replace("'", "''") + "'"))
        got = outcome(q.replace("{}", f"'http://127.0.0.1:{s.port}/{how}/{name}?x=1.csv&b#c'" if how == "plain" else f"'http://127.0.0.1:{s.port}/{how}/{name}'"))
        assert got == want, f"{how}/{name}: {q}\n{str(got)[:300]}\n--- instead of\n{str(want)[:300]}"

def servers(pool):
    s = web.Server(TOP / "data", web.Web)
    at = f"http://127.0.0.1:{s.port}"
    jobs = [pool.submit(same, s, how, name) for how in ("plain", "whole", "old", "moved", "chunked", "torn", "busy", "cut") for name in QUERIES]
    jobs += [pool.submit(same, s, "slow", n) for n in ("tiny.parquet", "one.csv")]
    for j in jobs: j.result()
    def fails(q, *words, **env):
        said = ours(q.replace("'@", "'" + at), 1, **env)
        assert all(w in said for w in words), f"{q}: {said}"
    for q, *words in [("from '@/plain/nope.csv'", "nope.csv\" does not exist (HTTP 404)"), ("from '@/plain/nope.parquet'", "does not exist"), ("from '@/secret/small.csv?token=abc'", "no access to", "/secret/small.csv\" (HTTP 403)"), ("from '@/dead/small.csv'", "(HTTP 500)"),
        ("select sum(id) from '@/new/wide.parquet'", "has changed while it was read"), ("select count(*) from '@/new/big.csv'", "has changed while it was read"), ("from '@/wrong/small.csv'", "another part of the file"), ("from '@/plain/no.parquet'", "is not a Parquet file"), ("from read_parquet('@/plain/small.csv')", "is not a Parquet file"),
        ("from 'http://127.0.0.1:1/x.csv'", "cannot read \"http://127.0.0.1:1/x.csv\": Fail"), ("from 'https://example.invalid/x.csv'", "cannot read"), ("from read_csv(['@/plain/one.csv', '@/plain/nope.csv'])", "nope.csv\" does not exist"), ("from read_parquet(['@/plain/tiny.parquet', '@/plain/none.parquet', '@/plain/wide.parquet'])", "is in"),
        ("copy (select 1) to '@/plain/x.csv'", "writing files to the web"), ("copy (select 1 a) to '@/plain/x' (format csv, partition_by (a))", "writing files to the web")]: fails(q, *words)
    fails(f"from 'http://me:pass123@127.0.0.1:{s.port}/secret/a.csv?sig=hush'", f"\"http://127.0.0.1:{s.port}/secret/a.csv\"")
    fails("from '@/plain/one.csv'", "needs the program curl", PATH="/nowhere")
    fails("set temp_directory = '/nowhere'; from '@/plain/one.csv'", "files from the web are read through the disk", "set temp_directory")
    # The usual ways to use a file, over the web.
    got = ours(f"create table t(a int); copy t from '{at}/plain/one.csv'; insert into t from '{at}/moved/one.csv'; create view v as from '{at}/plain/one.csv'; create table p as from '{at}/plain/tiny.parquet'; copy p from '{at}/plain/tiny.parquet'; select sum(a) from t; from v; from p; select filename from read_csv('{at}/plain/one.csv', filename=true); from glob('{at}/plain/*')")
    assert got.split() == ["sum(a)", "2", "a", "1", "a,b", "1,é", "1,é", "filename", f"{at}/plain/one.csv", "file", f"{at}/plain/*"], got
    assert ours(f"select k, count(*) c from read_csv(['{at}/plain/texts/k=1/data_0.csv', '{at}/plain/texts/k=2/data_0.csv']) where k = 2 group by all") == "k,c\n2,5000\n"
    return len(jobs) + 22

def cost(s, q, **env):
    s.clear()
    out = ours(q.replace("@", f"http://127.0.0.1:{s.port}/plain"), **env)
    parts = [(p, r) for p, r, status, _ in s.log if status in (200, 206)]
    assert len(parts) == len(set(parts)), f"{q} fetched something twice: {sorted(x for x in set(parts) if parts.count(x) > 1)[:5]}"
    return s.bytes(), len(s.log), out

def needed(_):
    s = web.Server(TOP / "data", web.Web)
    size = os.path.getsize(TOP / "data/wide.parquet")
    def said(ok, *what): assert ok, f"{what}, of {size} bytes"
    n, k, _ = cost(s, "select count(*) from '@/wide.parquet'"); said(n <= 65536 and k == 1, "counting rows", n, k)
    n, k, _ = cost(s, "explain select * from '@/wide.parquet' where id > 5"); said(n <= 65536 and k == 1, "a plan", n, k)
    one, k, _ = cost(s, "select sum(x) from '@/wide.parquet'"); said(one < size * .25, "one of five columns", one, k)
    n, k, _ = cost(s, "select max(wide) from '@/wide.parquet' where id = 777777"); said(n < size * .12, "one row group of nine", n, k)
    n, k, _ = cost(s, "from '@/wide.parquet' limit 5"); said(n < size * .15, "five rows", n, k)
    n, k, _ = cost(s, "select sum(a.x) from '@/wide.parquet' a join '@/wide.parquet' b using (id)"); said(n < size * .5, "a join with itself", n, k)
    n, k, _ = cost(s, "select name, count(distinct wide), max(x) from '@/wide.parquet' group by all", ); said(n < size * 1.01, "too many groups for memory", n, k)
    n, k, _ = cost(s, "set memory_limit = '3MB'; select wide, count(*) c from '@/wide.parquet' group by all order by c, wide limit 1"); said(n < size * 1.01, "little memory", n, k)
    n, k, _ = cost(s, "select sum(s.b[1].c) from '@/nested.parquet'"); said(k > 0, "nested", n, k)
    files = sorted(str(p.relative_to(TOP / "data")) for p in (TOP / "data/parts").rglob("*.parquet"))
    all_of = "read_parquet([" + ", ".join(f"'@/{f}'" for f in files) + "])"
    n, k, out = cost(s, f"select count(*), sum(id) from {all_of} where y = 2021 and m = 7"); said(k <= 4 and out.split()[1] == "25000,3750025000", "one folder of 36", n, k, out)
    n, k, out = cost(s, f"select count(*), sum(id), max(v) from {all_of}".replace("@", f"http://127.0.0.1:{s.port}/late")); said(out.split()[1] == "300000,44999850000,v99999" and s.connections <= 40 and (s.most > 1 or os.cpu_count() == 1), "36 files", k, s.connections, s.most, out)
    out = cost(s, "explain analyze select sum(x) from '@/wide.parquet'")[2]; m = re.search(r"From the web: ([\d.]+) MB in (\d+) requests", out); said(m and abs(float(m[1]) - s.bytes() / 1e6) < .06 and int(m[2]) == len(s.log), "EXPLAIN ANALYZE", out)
    n, k, _ = cost(s, "select count(*) from '@/big.csv'"); said(n == os.path.getsize(TOP / "data/big.csv"), "a CSV file", n, k)
    return 13

def s3(pool):
    s = web.Server(TOP / "s3", web.S3)
    env = {"AWS_ENDPOINT_URL": f"http://127.0.0.1:{s.port}"}
    key = {**env, **KEYS}
    def fails(q, *words, **e):
        said = ours(q, 1, **e)
        assert all(w in said for w in words) and "Quack" not in said and "tempword" not in said, f"{q}: {said}"
    want = lambda q: ours(q.replace("s3://B/", "data/"))
    for b in ("ducks", "far", "farther", "open"):
        for q in ("select count(*), sum(id), max(name) from 's3://B/wide.parquet'", "from 's3://B/small.csv'", "select sum(id) from 's3://B/arr.json'"):
            assert ours(q.replace("B/", b + "/"), **(env if b == "open" else key)) == want(q), (b, q)
        got = ours(f"select a, len(note) n, y from 's3://{b}/k/*/*.csv' order by a", **(env if b == "open" else key))
        assert got == "a,n,y\n" + "".join(f"{i},{i + 1},{2020 + i % 2}\n" for i in range(8)), (b, got)
    all_of = lambda pattern: ours(f"from glob('{pattern}')", **key).splitlines()[1:]
    assert [len(all_of(f"s3://ducks/{p}")) for p in ("**", "*", "k/**/*.csv", "**/ä*3.csv", "k/y=2020/*[0-4].csv", "nope*", "*.parquet", "k/*", "k/y=2021/ä &+?.csv", "wide.parquet")] == [12, 4, 8, 1, 3, 0, 2, 0, 4, 1]
    s.clear(); assert ours("select count(*) from 's3://ducks/k/**/*.csv' where y = 2021", **key).split()[1] == "4"
    # Keys from everywhere, the closest first.
    temp = "TYPE s3, KEY_ID 'DUCKTEMP', SECRET 'tempword', SESSION_TOKEN 'token+/=1'"
    count = "select count(*) from 's3://ducks/small.csv'"
    ok = lambda q, **e: ours(q, **{**env, **e}).split()[-1] == "500"
    assert ok(f"create secret ({temp}); {count}") and ok(f"create or replace temporary secret if not exists x ({temp}); {count}") and ok(f"set s3_access_key_id = 'DUCKKEY'; set s3_secret_access_key = 'Quack/Secret+1'; {count}")
    assert ok(f"create secret a (type s3, key_id 'no', secret 'no'); create secret b ({temp}, scope 's3://ducks'); {count}") and ok(f"create secret b (type s3, key_id 'no', secret 'no', scope ['s3://duck/', 's3://ducks/k']); {count}", **KEYS)
    assert ok(f"create secret a (type s3, key_id 'no', secret 'no'); create or replace secret a ({temp}); {count}") and ok(f"create secret a (type s3, key_id 'no', secret 'no'); drop secret a; drop secret if exists a; {count}", **KEYS)
    assert ok(f"create secret e (type s3, key_id 'DUCKKEY', secret 'Quack/Secret+1', endpoint '127.0.0.1:{s.port}', use_ssl false, url_style 'path', region 'us-east-1'); {count}", AWS_ENDPOINT_URL="http://127.0.0.1:1")
    assert ok(f"create secret f ({temp}); select count(*) from 's3://far/small.csv'", AWS_REGION="ap-south-1") and ok(f"create secret f ({temp}, region 'eu-west-1'); select count(*) from 's3://far/small.csv'")
    write("home/.aws/credentials", "[default]\naws_access_key_id = no\n[ducks]\naws_access_key_id=DUCKTEMP\n# a comment\naws_secret_access_key = tempword\naws_session_token= token+/=1\n"); write("home/.aws/config", "[profile ducks]\nregion = us-east-1\n")
    home = str(TOP / "home")
    assert ok(f"create secret (type s3, provider credential_chain); {count}", HOME=home, AWS_PROFILE="ducks") and ok(f"create secret (type s3, provider credential_chain); {count}", **KEYS)
    listed = ours(f"create secret a ({temp}, scope 's3://ducks'); from duckdb_secrets(); select current_setting('s3_secret_access_key')", **key)
    assert "tempword" not in listed and "token+" not in listed and "Quack" not in listed and "DUCKTEMP" in listed, listed
    for q, *words in [("from 's3://ducks/no.csv'", "does not exist (HTTP 404)"), ("from 's3://none/no.csv'", "bucket does not exist"), ("from 's3://ducks/no*'", "no files found"), ("from 's3://d*/a.csv'", "bucket cannot be a pattern"), ("copy (select 1) to 's3://ducks/x.csv'", "writing files to the web"),
        ("create secret a (type s3); create secret a (type s3)", "is there already"), ("drop secret a", "there is no secret \"a\""), ("create secret (key_id 'x')", "needs a type"), ("create secret (type r2)", "secrets of type r2"), ("create secret (type s3, size 'x')", "has no size"), ("create secret (type s3, region 'a', region 'b')", "given twice"),
        ("create persistent secret (type s3)", "Not implemented"), ("create secret (type s3, scope 'http://x')", "begins with s3://"), ("create secret (type s3, use_ssl 'maybe')", "true or false"), ("create secret (type s3, url_style 'x')", "path or vhost"), ("create secret (type s3, provider credential_chain)", "no keys for S3"), ("create secret (type s3, provider x)", "provider x")]: fails(q, *words, **(key if "credential" not in q else env))
    fails("from 's3://ducks/small.csv'", "Access Denied; CREATE SECRET", **env); fails(f"create secret (type s3, key_id 'DUCKKEY', secret 'Quack'); {count}", "does not match", **env)
    # A key is written nowhere, not even next to what is saved.
    db = TOP / "secrets.bdb"
    subprocess.run([DUCK, str(db), "-c", f"create secret z ({temp}); create table t as from 's3://ducks/small.csv'"], check=True, env={**ENV, **env}, capture_output=True)
    assert b"tempword" not in db.read_bytes() and subprocess.run([DUCK, str(db), "-csv", "-c", "select count(*) from duckdb_secrets()"], capture_output=True, text=True, env=ENV).stdout.split()[1] == "0"
    return 70

def theirs(pool):
    """The same queries here and in DuckDB, both over the web."""
    try: ready = subprocess.run(["duckdb", "-no-agent", "-c", "load httpfs"], capture_output=True).returncode == 0
    except FileNotFoundError: ready = False
    if not ready: print("DuckDB cannot read from the web here, so it was not compared"); return 0
    s, w = web.Server(TOP / "s3", web.S3), web.Server(TOP / "data", web.Web)
    secret = f"create secret (type s3, key_id 'DUCKKEY', secret 'Quack/Secret+1', endpoint '127.0.0.1:{s.port}', use_ssl false, url_style 'path', region 'us-east-1')"
    qs = ["select count(*), sum(id), max(name), min(d) from 's3://ducks/wide.parquet'", "select * from 's3://ducks/wide.parquet' where id % 99999 = 5 order by id", "select a, note, y from read_csv('s3://ducks/k/*/*.csv', hive_partitioning = true) order by a", "select file from glob('s3://ducks/**') order by file", "select file from glob('s3://ducks/k/*/*[2-5].csv') order by file",
        "select count(*), sum(x) from 's3://ducks/small.csv'", "select count(*), max(t) from 's3://ducks/arr.json'", f"select name, sum(x) s from 'http://127.0.0.1:{w.port}/plain/wide.parquet' group by all order by all", f"select sum(l[1]), max(s.a) from 'http://127.0.0.1:{w.port}/plain/nested.parquet'", f"select count(*), max(id) from 'http://127.0.0.1:{w.port}/plain/big.csv'", f"select id, l, s.a from 'http://127.0.0.1:{w.port}/plain/small.json' order by id limit 20"]
    def one(q):
        a = ours(f"{secret}; {q}")
        p = subprocess.run(["duckdb", "-no-agent", "-csv", "-nullvalue", "", "-cmd", f"load httpfs; {secret}", "-c", q], capture_output=True, text=True, env={**ENV, "HOME": os.environ["HOME"]})
        assert p.returncode == 0, p.stderr
        b = p.stdout[p.stdout.index("\n", p.stdout.index("Success")) + 1:] if "Success" in p.stdout else p.stdout
        b = re.sub(r"\Atrue\n", "", b)
        rows = lambda t: [[f"{float(x):.9g}" if re.fullmatch(r"-?\d+\.\d+", x) else x for x in r] for r in csv.reader(io.StringIO(t))]
        assert rows(a)[1:] == rows(b)[1:], f"{q}\n{a[:400]}\n--- DuckDB\n{b[:400]}"
    list(pool.map(one, qs))
    return len(qs)

def curls(): return set(subprocess.run(["pgrep", "-x", "curl"], capture_output=True, text=True).stdout.split())

def stop(_):
    signal.signal(signal.SIGINT, signal.default_int_handler)  # Programs in the background would ignore it.
    s = web.Server(TOP / "data", web.Web)
    before = curls()
    for q in (f"select count(*) from 'http://127.0.0.1:{s.port}/slow/big.csv'", f"select max(wide) from 'http://127.0.0.1:{s.port}/slow/wide.parquet'"):
        p = subprocess.Popen([DUCK, "-c", q], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=ENV, cwd=TOP)
        time.sleep(1)
        seen = subprocess.run(["ps", "-axww", "-o", "command"], capture_output=True, text=True).stdout
        assert "curl -q -K -" in seen and f"curl -q -K - http" not in seen
        t = time.time(); p.send_signal(signal.SIGINT); out, err = p.communicate(timeout=20)
        assert time.time() - t < 2 and p.returncode == -signal.SIGINT, (time.time() - t, p.returncode, err)
    # A terminal tells curl too, and that may end first.
    for _ in range(6):
        p = subprocess.Popen([DUCK, "-c", q], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=ENV, cwd=TOP)
        time.sleep(.4)
        for c in subprocess.run(["pgrep", "-P", str(p.pid), "-x", "curl"], capture_output=True, text=True).stdout.split(): os.kill(int(c), signal.SIGINT)
        time.sleep(.03); p.send_signal(signal.SIGINT); out, err = p.communicate(timeout=20)
        assert p.returncode == -signal.SIGINT and "curl" not in err, (p.returncode, err)
    # In the shell only the statement ends. What it remembers has no keys in it.
    import shell
    shell.WORK = str(TOP)
    x = shell.Shell(env={k: ENV[k] for k in ("https_proxy", "no_proxy")}).ready()
    shell.stopped(x, q + ";", wait=1)
    x.keys("\x0c"); x.until(lambda: x.prompts() == 1)
    x.run("create secret (type s3, key_id 'k', secret 'hush');", "created the secret"); x.run("set s3_secret_access_key = 'hush';", "is set"); x.run("select 41 + 1;", "42")
    x.keys("\x04"); x.ended()
    past = (pathlib.Path(x.home) / shell.HISTORY).read_text()
    assert "41 + 1" in past and "hush" not in past, past
    # Killed in the middle, it leaves nothing behind either.
    p = subprocess.Popen([DUCK, "-c", q], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=ENV, cwd=TOP); time.sleep(.5); p.kill(); p.wait()
    for _ in range(50):
        if curls() <= before: break
        time.sleep(.1)
    assert curls() <= before, "curl is still running"
    assert not [f for f in os.listdir(TOP) if f.startswith(".bloodyduck")], os.listdir(TOP)
    return 12

def serve(_):
    sys.argv = [sys.argv[0], "none"]
    os.environ.update({k: ENV[k] for k in ("https_proxy", "no_proxy")})
    from server import Server, refused
    from wire import Refused
    s, b = web.Server(TOP / "data", web.Web), web.Server(TOP / "s3", web.S3)
    env = {"AWS_ENDPOINT_URL": f"http://127.0.0.1:{b.port}", **KEYS}
    with Server(env=env) as d:
        c = d.open()
        for q in (f"select * from 'http://127.0.0.1:{s.port}/plain/one.csv'", f"select * from 'http://127.0.0.1:{s.port}/plain/tiny.parquet'", "select * from 's3://ducks/*.csv'", "select * from glob('s3://ducks/*')", "create secret (type s3, provider credential_chain)"):
            try: c.ask(q); raise AssertionError(f"{q} was allowed")
            except Refused as e: assert "-files" in str(e), e
        assert not s.log and not b.log
    with Server("-files", env=env) as d:
        c, e = d.open(), d.open()
        assert c.ask(f"select sum(id) from 'http://127.0.0.1:{s.port}/plain/wide.parquet'") == [("499999500000",)] and c.ask("select count(*) from 's3://ducks/k/*/*.csv'") == [("8",)]
        # What one client says about keys is not for the others.
        c.ask("create secret mine (type s3, key_id 'no', secret 'hush')")
        assert c.ask("select name from duckdb_secrets()") == [("mine",)] and e.ask("select name from duckdb_secrets()") == [] and e.ask("select count(*) from 's3://ducks/small.csv'") == [("500",)]
        c.ask("set statement_timeout = '700ms'"); t = time.time()
        try: c.ask(f"select count(*) from 'http://127.0.0.1:{s.port}/slow/big.csv'"); raise AssertionError("no timeout")
        except Refused as x: assert "statement timeout" in str(x) or "statement_timeout" in str(x), x
        assert time.time() - t < 3
    return 12

def library(_):
    """The Python package reads them too, from several threads and until it is interrupted. Needs tools/build-lib.sh."""
    s = web.Server(TOP / "data", web.Web)
    at = f"http://127.0.0.1:{s.port}"
    code = f"""
import sys, threading, time
sys.path.insert(0, {str(ROOT / 'python')!r})
import bloodyduck
con = bloodyduck.connect()
got = []
ts = [threading.Thread(target=lambda: got.append(bloodyduck.connect().execute("select sum(id) from '{at}/plain/wide.parquet'").fetchall())) for _ in range(6)]
for t in ts: t.start()
for t in ts: t.join()
assert got == [[(499999500000,)]] * 6, got
# Every file gets a temporary one, and the clock tells many threads the same time. Nobody listens at this address.
wrong = []
def many():
    c = bloodyduck.connect()
    for _ in range(5):
        try: c.execute("from read_csv([" + ",".join(f"'http://127.0.0.1:1/{{i}}'" for i in range(200)) + "])")
        except bloodyduck.Error as e:
            if "cannot read" not in str(e): wrong.append(str(e))
ts = [threading.Thread(target=many) for _ in range(12)]
for t in ts: t.start()
for t in ts: t.join()
assert not wrong, wrong[0]
threading.Timer(.7, con.interrupt).start(); t = time.time()
try: con.execute("select count(*) from '{at}/slow/big.csv'").fetchall(); assert False
except bloodyduck.OperationalError as e: assert "Interrupted" in str(e), e
assert time.time() - t < 3 and con.execute("select a from '{at}/plain/one.csv'").fetchall() == [(1,)]
"""
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60, env=ENV)
    assert p.returncode == 0, p.stderr
    return 5

PARTS = {"servers": servers, "needed": needed, "s3": s3, "theirs": theirs, "stop": stop, "serve": serve, "library": library}

if __name__ == "__main__":
    want = sys.argv[1:] or list(PARTS)
    make()
    total = 0
    with ThreadPoolExecutor(8) as pool:
        for w in want:
            t = time.time(); n = PARTS[w](pool); total += n
            print(f"{w}: {n} checks in {time.time() - t:.1f} s", flush=True)
    print(f"{total} checks passed")
