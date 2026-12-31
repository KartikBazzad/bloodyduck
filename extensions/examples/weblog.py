#!/usr/bin/env python3
"""Reads the logs of web servers such as nginx and Apache as tables.

    LOAD 'weblog.py';
    SELECT status, count(*) FROM 'access.log' GROUP BY status;
    SELECT browser(agent), count(DISTINCT host) FROM read_log('access.log.gz') GROUP BY ALL;
"""
import datetime, gzip, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))  # Not needed if bloodyduck_extension.py is next to this file.
from bloodyduck_extension import Extension

ext = Extension("weblog", "1.0", "Reads the logs of web servers")
LINE = re.compile(r'(\S+) \S+ (\S+) \[([^]]+)\] "((?:[^"\\]|\\.)*)" (\d+) (\d+|-)(?: "((?:[^"\\]|\\.)*)" "((?:[^"\\]|\\.)*)")?')


@ext.table(endings=[".log", ".log.gz"])
def read_log(path: str, strict: bool = False):
    "Reads a log in the common or the combined format"
    def rows():
        with (gzip.open if path.endswith(".gz") else open)(path, "rt", encoding="utf-8", errors="replace") as file:
            for number, line in enumerate(file, 1):
                m = LINE.match(line)
                if not m:
                    if strict: raise ValueError(f"line {number} of {path} is not one of a log: {line.strip()[:80]}")
                    continue
                host, user, at, request, status, size, referer, agent = m.groups()
                method, _, rest = request.partition(" ")
                yield (host, None if user == "-" else user, datetime.datetime.strptime(at, "%d/%b/%Y:%H:%M:%S %z"), method, rest.rpartition(" ")[0] or rest,
                       int(status), None if size == "-" else int(size), None if referer in (None, "-") else referer, None if agent in (None, "-") else agent)
    if not pathlib.Path(path).is_file(): raise ValueError(f'there is no file "{path}"')
    return {"host": str, "user": str, "at": "TIMESTAMPTZ", "method": str, "path": str, "status": int, "bytes": int, "referer": str, "agent": str}, rows()


@ext.function
def browser(agent: str) -> str:
    "The name of the browser in the text that it sends"
    if re.search(r"bot|crawl|spider|curl|python", agent, re.I): return "program"
    for word, name in (("Edg", "Edge"), ("OPR", "Opera"), ("Firefox", "Firefox"), ("Chrome", "Chrome"), ("Safari", "Safari")):
        if word in agent: return name
    return "other"


ext.run()
