#!/usr/bin/env python3
"""Times window functions in both databases over the TPC-H data: best of 5 runs inside one process."""
import pathlib, re, subprocess
ROOT = pathlib.Path(__file__).resolve().parent.parent
Q = {"default sum over key":"select sum(s) from (select sum(l_quantity) over (partition by l_orderkey order by l_linenumber) s from lineitem)",
"row_number by part":"select max(r) from (select row_number() over (partition by l_partkey order by l_shipdate, l_orderkey, l_linenumber) r from lineitem)",
"rank whole table":"select sum(r) from (select rank() over (order by o_totalprice) r from orders)",
"lag":"select sum(r) from (select o_totalprice - lag(o_totalprice) over (partition by o_custkey order by o_orderdate, o_orderkey) r from orders)",
"share of total":"select max(r) from (select o_totalprice / sum(o_totalprice) over (partition by o_custkey) r from orders)"}
N = {"moving avg 7 (decimal)":"select max(r) from (select avg(o_totalprice) over (order by o_orderkey rows between 6 preceding and current row) r from orders)",
"moving avg 100 (double)":"select max(r) from (select avg(o_totalprice::double) over (order by o_orderkey rows between 99 preceding and current row) r from orders)",
"moving max 1000":"select sum(r) from (select max(o_totalprice) over (order by o_orderkey rows between 500 preceding and 500 following) r from orders)",
"range 30 days":"select sum(r) from (select sum(o_totalprice) over (partition by o_custkey order by o_orderdate range between interval 30 day preceding and current row) r from orders)",
"running stddev":"select max(r) from (select stddev(o_totalprice) over (order by o_orderkey) r from orders)",
"max of text":"select min(r) from (select max(o_clerk) over (order by o_orderkey rows between 50 preceding and 50 following) r from orders)",
"three, one order":"select max(a), max(b), max(c) from (select sum(o_totalprice) over w a, row_number() over w b, last_value(o_totalprice) over w c from orders window w as (partition by o_custkey order by o_orderdate, o_orderkey rows between 3 preceding and 1 following))"}
Q.update(N)
for k,s in Q.items():
    out=[]
    for c,p in (([str(ROOT / "bin/bloodyduck"), "-readonly", str(ROOT / "data/tpch/tpch.bdb"), "-csv", "-timer"],r"Run Time: ([\d.]+) ms"),(["duckdb","-no-agent","-readonly","-csv",str(ROOT / "data/tpch/tpch.duckdb"),"-cmd",".timer on"],r"real ([\d.]+)")):
        r=subprocess.run(c+["-c",s]*5,capture_output=True,text=True); t=[float(x) for x in re.findall(p,r.stdout+r.stderr)]
        out.append((min(t)*(1000 if c[0]=="duckdb" else 1) if t else -1, r.stdout.split("\n")[1] if t else r.stderr[:100]))
    print(f"{k:26} {out[0][0]:7.0f} ms  duckdb {out[1][0]:7.0f} ms  {out[0][0]/out[1][0]:.2f}x  {out[0][1]} | {out[1][1]}",flush=True)
