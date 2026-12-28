create table t as select range a, range % 3 k from range(9);
create table u as select range x, range % 4 k from range(12);
-- end setup
-- check
select a, (select x from u where u.k = t.k) from t;
-- check
select a, (select x, k from u where u.k = t.k) from t;
-- check
select a from t where a in (select x, k from u where u.k = t.k);
-- check
select a from t where a > any (select x, k from u);
-- check
select k, (select max(x) from u where u.x > t.a) from t group by k;
-- check
select a, (select sum(t.a) from u where nope = 1) from t;
-- check
select * from t right join lateral (select * from u where u.k = t.k) q on true;
-- check
select * from (select * from u where u.k = t.k) q, t;
-- check
with q as (select t.a) select (select * from q) from t;
-- check
select a from t where k > any (select 'x' from u where u.k = t.k);
