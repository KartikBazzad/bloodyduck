-- Functions written in SQL: CREATE FUNCTION, CREATE MACRO.
create table t(a int, b int, x int); insert into t values (1,1,7),(2,2,8),(3,1,9); create table c(b int); insert into c values (1),(2); create macro best(y) as (select max(a) from t where b = y); create function f(v) as v * 2; create macro g(v) as f(v) + f(v + 1); create macro addl(l, a) as list_transform(l, lambda k: k + a); create macro sp(v) as max(v) - min(v); create macro run(v) as sum(v) over (order by v); create macro agg(v) as sum(v) + 1; create macro srt(v) as list(v order by v desc); create macro ff(v) as sum(v) filter (v > 1); create macro mx(s) as s.k.l; create macro d(p := 1, q := 2) as p * 10 + q; create macro ways(p) as p, (p, q) as p - q, (p, q, r) as p + q + r; create macro ty(p int) as 'int', (p varchar) as 'text', (p date) as 'date'; create macro num(p double) as p / 4; create macro word(p) as case when p > 1 then 'big' when p is null then 'none' else 'small' end; create macro known(y) as y in (select a from t); create macro noagg() as count(*); create macro tm(n, m := 2) as table select * from t where a >= n and b <= m; create macro two(y) as table select y, y + 1 as z; create macro lim(n) as table from range(100) limit n; create macro upto(n) as table with recursive r(i) as (select 1 union all select i + 1 from r where i < n) from r; create macro uni(p, q) as table (select p as v union all select q order by v); create macro nested(n) as table from tm(n) where f(a) > 2; create macro lower(p) as upper(p); create macro inlist(p) as p in (1, 3); create view v as select f(a) as k, best(u.b) as m from (select a, b from t) u; create macro next_to(x) as x + 1; create table with_default (a int, b int default next_to(41)); insert into with_default (a) values (1), (next_to(1)); insert into with_default values (3, default), (4, 5); alter table with_default add column c int default next_to(6); update with_default set b = default where a = 4;
-- end setup
-- check
select b, best(b) from c order by b;
-- check
select b, best(c.b), best(b + 0) from c order by b;
-- check
select f(1), g(3), g(f(2)), f(null);
-- check
select f(a), count(*) from t group by f(a) order by f(a) desc;
-- check
select f(sum(a)), sum(f(a)) from t;
-- check
select a from t where f(a) = 4 or inlist(a) order by a;
-- check
select addl([1, 2], x) from t order by x;
-- check
select sp(a), sp(x) from t;
-- check
select b, sp(a), noagg() from t group by b order by b;
-- check
select run(a) from t order by 1;
-- check
select a, agg(a) over (order by a), agg(a) over () from t order by a;
-- check
select f(row_number() over (order by a desc)) from t order by 1;
-- check
select srt(a), ff(a) from t;
-- check
select mx({'k': {'l': 5}});
-- check
select d(), d(5), d(q := 5), d(7, q := 8), d(q := 1, p := 3);
-- check
select ways(1), ways(5, 2), ways(5, 2, 1);
-- check
select ty(1), ty('x'), ty(date '2024-01-01');
-- check
select num(3), num(null);
-- check
select word(a), word(null) from t order by a;
-- check
select known(1), known(77);
-- check
from tm(2) order by a;
-- check
from tm(1, m := 1) z where z.a = 3;
-- check
select * from tm((select 2)) order by a;
-- check
select c.b, q.a from c, tm(c.b) q order by all;
-- check
select c.b, q.a from c, lateral tm(c.b) q order by all;
-- check
from two(4);
-- check
select q.m, n from two(4) as q(m, n);
-- check
from lim(3);
-- check
from upto(4);
-- check
from uni(2, 1);
-- check
from nested(1) order by a;
-- check
select lower('aB');
-- check
select count(*) from tm(1) join t using (a) where f(t.b) = 2;
-- check
select * from t join (values (4)) w(q) on f(t.a) = w.q;
-- check
from v order by k;
-- check
insert into t values (f(5), 1, g(1)); from t order by a;
-- check
update t set b = f(b), x = best(1) where a = f(1); from t order by a;
-- check
delete from t where f(a) = 6; from t order by a;
-- check
create or replace macro f(v) as v * 3; from v order by k;
-- check
begin; drop function f; create function f(v, w) as v + w; create table r as select f(1, 2) as q; commit; from r;
-- check
begin; create or replace function f(v) as 'new'; rollback; select f(1);
-- check
create temp macro here(p) as p || '!'; select here('a');
-- check
create macro if not exists f(v) as 'other'; select f(1);
-- check
drop macro table two; drop macro if exists two; drop function best; select f(2);
-- check
with q as (select 3 as a) select f(a) from q;
-- check
select exists(from tm(3)), (select max(k) from (select f(a) k from tm(1)));
-- check
create table n as select f(a) as k from t; from n order by k;
-- check
select case when f(a) > 2 then g(a) else -a end from t order by a;
-- check
select f(a) as p, f(a) + 1 as q from t qualify run(a) > 1 order by p;
-- check
select distinct best(c.b) from c order by 1;
-- check
from t order by f(b), f(a) desc;
-- check
select * from with_default order by a;
