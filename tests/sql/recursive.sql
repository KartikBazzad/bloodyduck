create table emp (id bigint, boss bigint, name varchar);
insert into emp values (1, null, 'ada'), (2, 1, 'bob'), (3, 1, 'cy'), (4, 2, 'dee'), (5, 4, 'eve'), (6, 3, 'fay'), (7, null, 'gus');
create table e (a bigint, b bigint, w double);
insert into e values (1, 2, 1.5), (2, 3, 2), (3, 1, 1), (3, 4, 0.5), (4, 5, 1), (6, 7, 9), (null, 1, 1), (2, null, 1);
create view reach as with recursive r(x) as (select 1::bigint union select b from r join e on r.x = e.a) select * from r;
-- end setup
-- check
with recursive t(n) as (select 1 union all select n + 1 from t where n < 10) select * from t order by n;
-- check
with recursive t(n) as (select 1::bigint union all select n + 1 from t where n < 5000) select count(*), sum(n), max(n), typeof(max(n)) from t group by all;
-- check
with recursive t(n) as (select 1 union all select n + 0.5 from t where n < 3) select * from t order by n;
-- check
with recursive t(n) as (select 'a' union all select n || 'b' from t where length(n) < 6) select * from t order by n;
-- check
with recursive t(n) as (select 1::bigint union select (n * 3) % 7 from t) select * from t order by n;
-- check
with recursive t(n) as (select 1 union all select 5 union all select n + 1 from t where n < 3) select * from t order by n;
-- check
with recursive t(n) as (select 1::bigint union all select a.n + b.n from t a, t b where a.n < 20) select * from t order by n;
-- check
with recursive t(n) as (select 1::bigint union all select sum(n) + 1 from t having sum(n) < 5) select * from t order by n;
-- check
with recursive t(n) as (select 1::bigint union all select (select max(n) from t) + 1 from t where n < (select max(id) from emp)) select * from t order by n;
-- check
with recursive t(n) as (select 1), u as (select n + 1 m from t) select * from u;
-- check
with recursive a(n) as (select 1::bigint union all select n + 1 from a where n < 3), b(m) as (select n * 10 from a union all select m + 1 from b where m % 10 < 2) select * from b order by m;
-- check
with recursive t(n) as (values (1::bigint) union all select n + 1 from t where n < 3) select * from t x, t y order by x.n, y.n;
-- check
with recursive up(id, name, depth, path) as (select id, name, 0::bigint, name from emp where boss is null union all select e.id, e.name, depth + 1, path || '/' || e.name from emp e join up on e.boss = up.id) select * from up order by path;
-- check
with recursive up as (select id, id top from emp union all select e.id, up.top from up join emp e on e.boss = up.id) select top, count(*) n from up group by top order by top;
-- check
with recursive r(x) as (select 1::bigint union select b from r join e on r.x = e.a) select * from r order by x;
-- check
select * from reach order by x;
-- check
select count(*) from reach where x > 2;
-- check
with recursive d(x, w, n) as (select 1::bigint, 0::double, 0::bigint union all select b, d.w + e.w, n + 1 from d join e on d.x = e.a where n < 12) select x, min(w), count(*) from d group by x order by x;
-- check
with recursive t(n) as (select 1 union all select n + 1 from (select * from t) q where n < 3 and exists (select 1 from t where t.n = q.n)) select * from t order by n;
-- check
with recursive t(n) as (select 1 where false union all select n + 1 from t) select * from t;
-- check
with recursive t(n) as materialized (select 1 union all select n + 1 from t where n < 3), u as not materialized (select n * 2 m from t) select * from u order by m;
-- check
with recursive t(n) as (with u as (select 3 x) select x from u union all select n + 1 from t where n < 6) select * from t order by n;
-- check
select id, (with recursive t(n) as (select 1::bigint union all select n * 2 from t where n < 100) select count(*) from t where n > id) c from emp order by id;
-- check
with recursive m(x, y, i, zx, zy) as (select a.v, b.v, 0::bigint, 0::double, 0::double from (select range / 4.0::double - 2 v from range(12)) a, (select range / 4.0::double - 1 v from range(9)) b union all select x, y, i + 1, round(zx * zx - zy * zy + x, 9), round(2 * zx * zy + y, 9) from m where i < 20 and zx * zx + zy * zy < 4) select x, y, max(i) from m group by x, y order by x, y;
-- check
create table made as with recursive t(n) as (select 1::bigint union all select n + 1 from t where n < 4) select * from t; select * from made order by n;
-- check
create table made (n bigint); insert into made with recursive t(n) as (select 10::bigint union all select n + 1 from t where n < 12) select * from t; select * from made order by n;
-- check
create table made as select range n from range(20); delete from made where n in (with recursive t(n) as (select 1::bigint union all select n + 2 from t where n < 12) select * from t); select * from made order by n;
-- check
with recursive reach(x) as (select 10::bigint union all select x + 1 from reach where x < 13) select * from reach order by x;
