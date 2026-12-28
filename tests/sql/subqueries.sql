create table t as select range a, case when range % 7 = 3 then null else range % 5 end k, 'n' || (range % 4) s from range(40);
create table u as select case when range % 9 = 4 then null else range % 13 end x, case when range % 8 = 5 then null else range % 6 end k, range c, 'n' || (range % 3) s from range(60);
create table w as select range id, range * 2 v from range(5);
create table none (x bigint, k bigint);
-- end setup
-- check
select a, (select count(*) from u where u.x > t.a) n from t order by a;
-- check
select a, (select sum(x) from u where u.x > t.a and u.k = t.k) n from t order by a;
-- check
select a, (select coalesce(sum(x), 0) from u where u.k = t.k and x > 100) n, (select count(*) + 1 from none where none.k = t.k) m from t order by a;
-- check
select a, (select count(*) from u where u.k = t.k having count(*) > 9) n from t order by a;
-- check
select a, (select t.a + count(x) from u where u.k = t.k) n from t order by a;
-- check
select id, (select v from w x where x.id = w.v) n from w order by id;
-- check
select id, (select v from w x where x.id >= w.id order by x.id limit 1) n from w order by id;
-- check
select a, (select c from u where u.k = t.k order by c desc limit 1) n, (select c from u where u.k = t.k order by c limit 1 offset 2) m from t order by a;
-- check
select a, (select a + 1) n, (select a where a > 20) m from t order by a;
-- check
select a from t where a in (select x from u where u.k = t.k order by c limit 3) order by a;
-- check
select a from t where exists (select x, c from u where u.k = t.k union all select 1, 1 where t.a = 3) order by a;
-- check
select a from t where a in (select x from u where u.k = t.k union select 5) order by a;
-- check
select a from t where a in (select x from u where u.k = t.k except select 2) order by a;
-- check
select a from t where a in (select x from u where u.k = t.k intersect select c from u where u.c > t.k) order by a;
-- check
select k, (select max(x) from u where u.k = t.k) m, count(*) n from t group by k order by k;
-- check
select k, sum((select count(*) from u where u.k = t.k and u.x > t.a)) m from t group by k order by k;
-- check
select k, sum(a) + (select count(*) from u where u.k = t.k) m from t group by k having sum(a) > (select max(c) from u where u.k = t.k) order by k;
-- check
select (select max(x) from u where u.k = t.k) m, count(*) n from t group by m order by m;
-- check
select a from t where not exists (select 1 from u where u.k = t.k and u.x > t.a) order by a;
-- check
select a from t where a not in (select x from u where u.k = t.k) order by a;
-- check
select a from t where a not in (select x from u where u.k = t.k and x is not null) order by a;
-- check
select a from t where a % 13 not in (select x from u where u.c > t.a) order by a;
-- check
select a, k in (select x from u where u.c < t.a) y from t order by a;
-- check
select a, k in (select x from u where u.s = t.s) y, k not in (select x from u where u.s = t.s and x is not null) z from t order by a;
-- check
select a, exists (select 1 from u where u.x = t.a) y, not exists (select 1 from u where u.x > t.a and u.s = t.s) z from t order by a;
-- check
select a from t where a = 3 or exists (select 1 from u where u.x = t.a and u.k = t.k) order by a;
-- check
select a from t where a = 30 or a in (select x from u where u.k = t.k) order by a;
-- check
select a, case when k > 2 then (select min(c) from u where u.k = t.k) else (select max(c) from u where u.x = t.a) end y from t order by a;
-- check
select a from t where k > any (select x from u where u.s = t.s and c < 10) order by a;
-- check
select a, k > all (select x from u where u.s = t.s and c < 4) y, k <= any (select x from u where u.s = t.s) z from t order by a;
-- check
select a, k = any (select x from u where u.s = t.s and c < 4) y, k <> all (select x from u where u.s = t.s and c < 9) z, k <> any (select x from u where c = 7) q, k = all (select k from u where c = t.a) r from t order by a;
-- check
select a, a > all (select x from none) y, a > any (select x from none) z, null > all (select x from none) q, null > all (select x from u) r from t where a < 3 order by a;
-- check
select a, s < any (select s from u) y, s >= all (select s from u) z from t order by a;
-- check
select a, (select count(distinct x) from u where u.k = t.k) n, (select string_agg(x, ',' order by c) from u where u.k = t.k) m, (select median(x) from u where u.x < t.a) q from t order by a;
-- check
select a, (select sum(y) from (select distinct x y from u where u.k = t.k) v) n from t order by a;
-- check
select a, (select max(n) from (select count(*) n from u where u.k = t.k group by x) v) n from t order by a;
-- check
select a, (select n from (select count(*) n from u where u.k = t.k and u.x > t.a) v) n from t order by a;
-- check
select a, (select sum(r) from (select row_number() over (order by c) r from u where u.k = t.k) v) n from t order by a;
-- check
select a, (select sum(x) over (order by c) from u where u.k = t.k qualify row_number() over (order by c desc) = 1) n from t order by a;
-- check
select a, (select count(*) from u join w on u.k = w.id where w.v = t.k) n from t order by a;
-- check
select a, (select count(*) from u left join w on u.k = w.id and w.v > t.a) n, (select count(w.id) from u left join w on u.k = w.id and w.v > t.a) m from t order by a;
-- check
select a, (select count(w.id) from u left join (select * from w where w.v < t.a) w on u.k = w.id) m from t order by a;
-- check
select a, (select count(u.x) from (select * from u where u.c < t.a) u right join w on u.k = w.id) m from t order by a;
-- check
select a from t where exists (select 1 from u where u.k = t.k and exists (select 1 from w where w.id = u.k and w.v = t.k + 2)) order by a;
-- check
select a from t where exists (select 1 from u where u.k = t.k and u.x in (select v from w where w.id > t.a)) order by a;
-- check
select a, (select count(*) from u where u.k = t.k and u.c > (select avg(c) from u y where y.k = t.k)) n from t order by a;
-- check
select a, (select count(*) from u where u.c > (select avg(c) from u y where y.k = u.k and y.x < t.a)) n from t order by a;
-- check
select a, (select max((select count(*) from w where w.id < u.k and w.v < t.a)) from u) n from t order by a;
-- check
select a, (with q as (select * from u where u.k = t.k) select count(*) from q x, q y where x.c < y.c) n from t order by a;
-- check
with q as (select k, count(*) n from u group by k) select a, (select n from q where q.k = t.k) n, (select sum(n) from q) m from t order by a;
-- check
select a, (select count(*) from u group by rollup(k) having k is null order by 1 limit 1) n from t where a < 3 order by a;
-- check
select a, (select sum(n) from (select count(*) n from u where u.x = t.k group by rollup(s)) v) n from t order by a;
-- check
select a, (select first(x order by c) from u where u.k = t.k) n, (select arg_max(x, c) from u where u.k = t.k) m, (select approx_count_distinct(x) from u where u.k = t.a) q from t order by a;
-- check
select count(*) from t where (select count(*) from u where u.k = t.k) = 0;
-- check
select * from w, (select v + 1 b) q order by id;
-- check
select id, n from w, lateral (select count(*) n from u where u.k = w.id) q order by id;
-- check
select id, c from w, (select c from u where u.k = w.id order by c desc limit 2) q order by id, c;
-- check
select id, c from w left join lateral (select c from u where u.k = w.id and u.x > w.v order by c limit 2) q on true order by id, c;
-- check
select id, c from w left join lateral (select c from u where u.k = w.id) q on q.c > w.v * 5 order by id, c;
-- check
select id, n, m from w, (select v * 2 n) q, (select n + id m) r order by id;
-- check
select id, m from w cross join lateral (select sum(c) m from u where u.x < w.id) q order by id;
-- check
select id, (select sum(m) from (select x m from u where u.k = w.id) p, (select w.v q) r where p.m > r.q) n from w order by id;
-- check
select a from t order by (select max(c) from u where u.k = t.k), a;
-- check
select a, row_number() over (order by (select max(c) from u where u.k = t.k), a) r from t order by a;
-- check
select distinct (select max(c) from u where u.k = t.k) m from t order by m;
-- check
select a, (select x from u where u.c = t.a) + (select k from u where u.c = t.a + 1) n from t order by a;
-- check
select s, (select min(c) from u where u.s = t.s) m from t group by all order by s;
-- check
select a, (select count(*) from u where u.k is not distinct from t.k) n from t order by a;
-- check
update t set a = a + (select count(*) from u where u.x > t.a) where k in (select k from u where u.x = t.a); select * from t order by all;
-- check
delete from t where exists (select 1 from u where u.x > t.a and u.s <> t.s); select * from t order by all;
