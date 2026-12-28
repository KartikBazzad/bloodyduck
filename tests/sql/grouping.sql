create table g as select range as id, range % 7 as few, range % 16 as edge, range % 17 as over, range // 3 as runs,
  (range * 7919) % 5003 as mixed, case when range % 11 = 0 then null else range % 100 end as v,
  case when range % 5 = 0 then null else (range % 1000) * 0.25 end as f, 'k' || (range % 6) as word
from range(200000);
-- end setup
-- check
select few, sum(f), avg(f), count(f), count(*), sum(v), avg(v), count(v) from g group by few order by few;
select edge, sum(id * 0.5), avg(id * 0.5), count(*), avg(id), sum(id) from g group by edge order by edge;
select over, sum(id * 0.5), avg(id * 0.5), count(*), avg(id), sum(id) from g group by over order by over;
select word, avg(f), sum(f), min(f), max(f), count(distinct f), sum(distinct v), avg(distinct v) from g group by word order by word;
select few, avg(id * 0.5), sum(id * 0.5) filter (where id % 2 = 0), sum(id * 0.5) from g group by few order by few;
select count(*), sum(c), min(c), max(c), sum(s) from (select runs, count(*) as c, sum(id) as s from g group by runs) t;
select count(*), sum(c), max(s), sum(a) from (select mixed, count(*) as c, sum(f) as s, avg(f) as a from g group by mixed) t;
select k, c, s from (select -id * 8 as k, count(*) as c, sum(v) as s from g group by -id * 8) t order by k limit 20;
select count(*), sum(c), sum(s) from (select id * 1099511627776 as k, count(*) as c, sum(f) as s from g where id < 100000 group by id * 1099511627776) t;
select count(*), sum(c), min(k), max(k) from (select nullif(runs, 5) as k, count(*) as c from g group by nullif(runs, 5)) t;
select k, count(*), sum(f), avg(f) from (select case when id < 199990 then null else id end as k, f from g) t group by k order by k nulls first;
select count(*), sum(a), sum(b) from (select runs, few, sum(f) as a, avg(v) as b from g group by runs, few) t;
select count(*), sum(d) from (select runs, count(distinct v) as d from g group by runs) t;
select count(*), sum(x), max(y) from (select date '1970-01-01' + cast(runs as int) as d, sum(v) as x, max(f) as y from g group by date '1970-01-01' + cast(runs as int)) t;
select few, sum(f), avg(f), count(*) from g where id < 0 group by few;
select sum(f), avg(f), sum(v), avg(v), count(*) from g where id < 0;
select few, stddev(f), var_pop(v), min(word), max(word) from g group by few order by few;
