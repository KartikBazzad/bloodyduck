create table t (a bigint, b bigint, s varchar); insert into t values (1,2,'x'),(1,3,'y'),(2,1,'z'),(null,5,'w'),(2,1,'v'),(null,null,null);
create table u (b bigint, c varchar, d date); insert into u values (3,'c',date '2024-01-02'),(1,'d',null),(9,'e',date '2023-05-06');
-- end setup
-- check
select * from t order by all;
select * from t order by all desc;
select * from t order by all desc nulls first;
select b, a, count(*) from t group by all order by all;
select s, a from t order by all limit 3;
select a, b from t union all select b, 7 from u order by all;
values (3, 'a'), (1, 'b'), (1, 'a') order by all;
select distinct a, b from t order by all;
-- check
select * exclude a from t order by all;
select * exclude (a, B) from t order by 1;
select t.* exclude (s) from t order by all;
select * exclude (t.b) from t join u on t.b = u.b order by all;
select * exclude (b) from t join u using (b) order by all;
select * replace (a + 1 as a) from t order by all;
select * replace (a + 1 as a, upper(s) as s), 5 from t order by all;
select * exclude (a) replace (b * 2 as b) from t order by all;
select * rename (a as q) from t order by q, b, s;
select * exclude (s) replace (b * 2 as b) rename (a as q) from t order by q, b;
select q from (select * rename (a as q) from t) order by q;
select t.*, u.* exclude (c, d) from t, u where t.b = u.b order by all;
select exclude from (select 1 as exclude);
-- check
select max(columns(*)) from t;
select columns(* exclude (s)) + 1 from t order by all;
select min(columns(t.*)), max(columns(t.*)) from t;
select a, count(columns(* exclude (a))) from t group by a order by all;
-- check
select a, b from t union by name select b, 7 as c from t order by all;
select a, b from t union all by name select c as b, b as a from u order by all;
select a, b from t union by name select b, a from t order by all;
select A from t union by name select a, s from t union all by name select d from u order by all;
select 1 as x union all by name select 2.5 as x union all by name select null as y order by all;
-- check
select distinct on (a) a, b from t order by a, b;
select distinct on (a) a, b, s from t order by a desc nulls last, b desc, s;
select distinct on (a) b, s from t order by b desc, s;
select distinct on (a) s from t order by a, s desc;
select distinct on (1) a, b from t order by 1, 2;
select distinct on (a, b) a, b, s from t order by a, b, s;
select distinct on (a % 2) a, b, s from t order by b, s, a;
select distinct on (a) a, sum(b) over (partition by a) from t order by a, 2;
select distinct on (n) a, count(*) as n from t group by a order by n, a;
select count(*) from (select distinct on (a) * from t);
select distinct on (a) a, b from t order by a, b limit 1 offset 1;
select distinct on (q) a as q, b from t order by q, b;
-- check
select * from t order by all limit 50%;
select * from t order by all limit 50 percent;
select * from t order by all limit 33.4%;
select * from t order by all limit 0%;
select * from t order by all limit 100% offset 2;
select * from t order by all limit 50% offset 1;
select count(*) from (select * from range(1000003) limit 12.5%);
select * from t order by all limit 1 + 1 offset 2 - 1;
select * from t order by all limit (select 2);
select * from t order by all limit null;
select * from t order by all limit 2 offset (select count(*) from u);
select * from t order by all offset 4 rows;
(select a from t order by a offset 4) order by a;
-- check
truncate t; select count(*) from t;
truncate table t; insert into t values (1, 1, 'a'); select * from t;
-- check
select total: sum(b), n: count(*) from t;
select "my a": a, b from t order by "my a", b;
-- check
select random() < 1 and random() >= 0;
select count(distinct r) from (select random() as r from range(100000));
select count(*) from (select random() as r from range(100000)) where r >= 1 or r < 0;
select count(*) from (select r, r as q from (select random() as r from range(50000))) where r <> q;
select count(*) from (select random() as r from range(50000)) where r > 0.5 and r < 0.5;
select count(*) between 24000 and 26000 from range(50000) where random() < 0.5;
select avg(r) between 0.49 and 0.51, min(r) < 0.001, max(r) > 0.999 from (select random() as r from range(100000));
select count(*) between 40 and 160 from range(100) a, range(1000) b where random() < 0.001;
select count(*) from (select random() as x, random() as y from range(1000)) where x = y;
select count(*) from (select a from t order by random());
insert into t values (1, 2, random()); select count(*) from t where s <> '0';
-- check
select now() = now(), current_date = today(), current_date = now()::date;
select now()::timestamp > timestamp '2025-01-01', current_date - current_date;
select current_timestamp = now(), typeof(current_date), typeof(localtimestamp);
create table e (w timestamp, d date); insert into e values (now(), current_date); select count(*) from e where w <= now() and d = current_date;
-- check
select a from t union all select s from t order by all;
select 1 as x union all select 'a' order by all;
select b from u intersect select '3';
