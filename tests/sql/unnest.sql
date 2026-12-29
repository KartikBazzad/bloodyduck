create table t (id int, l int[]); insert into t select range, range(range % 6) from range(20000);
-- end setup
-- check
create view v as select id, unnest(l) x from t; select count(*), sum(x) from v where id > 100 and x > 2;
insert into t select unnest([-1, -2]), [9]; select * from t where id < 0 order by id;
delete from t where id in (select unnest([1, 2, 3])); select count(*) from t;
update t set l = list_transform(l, lambda x: x + id) where id < 4; select * from t where id < 5 order by id;
with c as (select id, unnest(l) x from t) select a.x, count(*) from c a join c b on a.id = b.id and a.x < b.x group by all order by all;
select count(*) from (select unnest(range(3000000)));
select * from (select unnest(range(10000000)) x) limit 3;
select unnest(l) x from t order by x desc, id limit 5;
select id, unnest(l) x, sum(id) over (order by id) s from t where id < 9 order by id, x;
select x from (select unnest(l) x, id from t) where id = 17 order by x;
select id, x from t, unnest(l) u(x) where x = id % 5 and id < 40 order by id;
select t.id, u.x, w.y from t, unnest(l) u(x), unnest([u.x, t.id]) w(y) where t.id = 9 order by all;
select a.id from t a join t b on a.l = b.l and a.id = b.id + 6 where a.id < 20 order by 1;
select * from t t1 where exists (select 1 from unnest(t1.l) u(x) join t t2 on t2.id = u.x where t2.id = 4) and id < 30 order by id;
select distinct on (len(l)) id, l from t order by len(l), id;
select id, l from t where l = (select max(l) from t) order by id limit 2;
select unnest(l) x, count(*) over () from t where id < 7 order by x;
select (select list(x order by x desc) from unnest(l) u(x)) r from t where id = 5;
select list(l) from (select l from t where id between 1 and 3 order by id);
select l[1] a, count(*) from t group by l[1] order by a;
select count(*) from t group by grouping sets ((l), ()) order by 1;
pivot (select id % 2 k, len(l) n from t) on n using count(*) group by k order by k;
