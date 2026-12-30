-- MERGE INTO.
create table t (a bigint primary key, b varchar, c bigint default 7, d double); insert into t values (1, 'p', 10, 1.5), (2, 'q', 20, 2.5), (3, null, null, null), (4, 'p', 10, -0.0); create table n (k bigint, v varchar); insert into n values (2, 'two'), (3, 'three'), (9, 'nine'), (null, 'none');
-- end setup
-- check
merge into t using n on a = k when matched then update set b = v; select a, b from t order by a;
-- check
merge into t using n on a = k when matched then update set b = v when not matched and k is not null then insert (a, b) values (k, v); select * from t order by a;
-- check
merge into t using n on a = k when matched and v = 'two' then delete when matched then update set b = v; select a, b from t order by a;
-- check
merge into t using n on a = k when matched then delete when not matched and k is not null then insert values (k, v, 0, 0); select * from t order by a;
-- check
merge into t using n on a = k when not matched by source then delete; select a from t order by a;
-- check
merge into t using n on a = k when matched then update set b = v when not matched by source then update set b = 'left'; select a, b from t order by a;
-- check
merge into t using n on a = k when matched then update set b = v when not matched by source and c is not null then delete when not matched by target and k > 0 then insert (a, b) values (k, upper(v)); select a, b from t order by a;
-- check
merge into t using n on a = k when matched then do nothing when not matched and k is not null then insert (a) values (k); select a, b, c from t order by a;
-- check
merge into t as x using n as y on x.a = y.k when matched then update set b = x.b || y.v, c = x.c + 1; select a, b, c from t order by a;
-- check
merge into t using (select 1 as a, 'one' as b, 5 as c, 0.5::double as d union all select 11, 'eleven', 6, 0.25) using (a) when matched then update when not matched then insert; select * from t order by a;
-- check
merge into t using (select 1 as a, 'one' as b, 5 as c, 0.5::double as d union all select 11, 'eleven', 6, 0.25) s on t.a = s.a when matched then update set * when not matched then insert *; select * from t order by a;
-- check
merge into t using (select 'one' as b, 1 as a) s on t.a = s.a when matched then update set b = s.b when not matched then insert by name; select * from t order by a;
-- check
merge into t using (select 'twelve' as b, 12 as a) s on t.a = s.a when not matched then insert by name; select * from t order by a;
-- check
merge into t using n on a = k when matched then update set b = v when not matched and k is not null then insert (a, b) values (k, v) returning a, b;
-- check
with s as (select k + 1 as k, v from n where k < 5) merge into t using s on a = k when matched then update set b = v; select a, b from t order by a;
-- check
create table s (x bigint, y bigint); insert into s select range, 0 from range(200000); merge into s using (select range * 3 as k from range(100000)) on x = k when matched then update set y = 1 when not matched then insert values (k, 2) when not matched by source and x % 3 = 1 then delete; select y, count(*), sum(x) from s group by y order by y;
-- check
create table s (x bigint primary key, y bigint); insert into s select range, 0 from range(200000); merge into s using (select range * 1000 as k from range(300)) on x = k when matched then update set y = 1 when not matched then insert values (k, 2); select y, count(*), sum(x) from s group by y order by y;
-- check
merge into t using n on a = k when matched then update set c = default; select a, c from t order by a;
