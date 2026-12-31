-- Functions written in SQL that have to be refused, and calls that do not fit.
create table t(a int, b int, x int); insert into t values (1,1,7),(2,2,8),(3,1,9); create table c(b int); insert into c values (1),(2); create macro best(y) as (select max(a) from t where b = y); create function f(v) as v * 2; create macro g(v) as f(v) + f(v + 1); create macro addl(l, a) as list_transform(l, lambda k: k + a); create macro sp(v) as max(v) - min(v); create macro run(v) as sum(v) over (order by v); create macro agg(v) as sum(v) + 1; create macro srt(v) as list(v order by v desc); create macro ff(v) as sum(v) filter (v > 1); create macro mx(s) as s.k.l; create macro d(p := 1, q := 2) as p * 10 + q; create macro ways(p) as p, (p, q) as p - q, (p, q, r) as p + q + r; create macro ty(p int) as 'int', (p varchar) as 'text', (p date) as 'date'; create macro num(p double) as p / 4; create macro word(p) as case when p > 1 then 'big' when p is null then 'none' else 'small' end; create macro known(y) as y in (select a from t); create macro noagg() as count(*); create macro tm(n, m := 2) as table select * from t where a >= n and b <= m; create macro two(y) as table select y, y + 1 as z; create macro lim(n) as table from range(100) limit n; create macro upto(n) as table with recursive r(i) as (select 1 union all select i + 1 from r where i < n) from r; create macro uni(p, q) as table (select p as v union all select q order by v); create macro nested(n) as table from tm(n) where f(a) > 2; create macro lower(p) as upper(p); create macro inlist(p) as p in (1, 3); create view v as select f(a) as k, best(u.b) as m from (select a, b from t) u; create macro next_to(x) as x + 1; create table with_default (a int, b int default next_to(41)); insert into with_default (a) values (1), (next_to(1)); insert into with_default values (3, default), (4, 5); alter table with_default add column c int default next_to(6); update with_default set b = default where a = 4;
-- end setup
-- check
select f();
-- check
select f(1, 2);
-- check
select f(w := 2);
-- check
select d(q := 5, 1);
-- check
select d(3, p := 1);
-- check
select ty(1.5);
-- check
create macro e(a, a) as a;
-- check
create macro e(a := 1, b) as a;
-- check
create macro f(v) as v;
-- check
create macro nn(p) as p + nn(p);
-- check
create macro n1(p) as n2(p);
-- check
create macro n1(p) as p + q;
-- check
create macro n1(p) as (select max(nope) from t);
-- check
create macro n1(p) as (select max(a) from nope);
-- check
create macro n1(p) as table select nope from t;
-- check
create macro n1(p) as p, (p) as p + 1;
-- check
create macro n1(p) as p, (p, q) as table select 1;
-- check
create macro n1(p);
-- check
create macro n1 as 1;
-- check
drop macro nope;
-- check
drop function tm2;
-- check
drop macro table f;
-- check
select tm(1);
-- check
from f(1);
-- check
from tm();
-- check
from tm(1, k := 3);
-- check
select f(a) over () from t;
-- check
drop function f; select g(1);
-- check
drop function f; from v;
-- check
create or replace macro f(v) as g(v); select g(1);
-- check
create macro n1(p) as $1;
-- check
create macro n1(p := a) as p;
-- check
drop macro next_to;
