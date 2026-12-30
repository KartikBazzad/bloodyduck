-- INSERT with ON CONFLICT, OR REPLACE and OR IGNORE.
create table t (a bigint primary key, b varchar, c bigint default 7, d double); insert into t values (1, 'p', 10, 1.5), (2, 'q', 20, 2.5), (3, null, null, null), (4, 'p', 10, -0.0); create table n (k bigint, v varchar); insert into n values (2, 'two'), (3, 'three'), (3, 'drei'), (9, 'nine'), (null, 'none');
-- end setup
-- check
insert into t values (1, 'new', 1, 1), (5, 'five', 5, 5) on conflict do nothing; select * from t order by a;
-- check
insert into t values (1, 'new', 1, 1), (5, 'five', 5, 5) on conflict (a) do update set b = excluded.b; select * from t order by a;
-- check
insert into t values (1, 'new', 1, 1) on conflict (a) do update set c = t.c + excluded.c, b = t.b || excluded.b; select * from t order by a;
-- check
insert into t values (1, 'new', 1, 1), (2, 'new', 1, 1) on conflict (a) do update set b = excluded.b where t.c < 15; select * from t order by a;
-- check
insert into t (a, b) values (1, 'new'), (6, 'six') on conflict do update set b = excluded.b, c = excluded.c; select * from t order by a;
-- check
insert or replace into t values (1, 'new', 1, 1), (7, 'x', 1, 1); select * from t order by a;
-- check
insert or replace into t (a, b) values (1, 'new'), (7, 'x'); select * from t order by a;
-- check
insert or ignore into t values (1, 'new', 1, 1), (7, 'x', 1, 1); select * from t order by a;
-- check
insert or ignore into t values (8, 'one', 1, 1), (8, 'two', 1, 1); select b from t where a = 8;
-- check
insert into t values (8, 'one', 1, 1), (8, 'two', 1, 1) on conflict do nothing; select b from t where a = 8;
-- check
insert into t values (1, 'one', 1, 1), (1, 'two', 1, 1) on conflict (a) do update set b = excluded.b; select b from t where a = 1;
-- check
insert into t select k, v, 1, 1 from n where k is not null and v <> 'drei' on conflict do update set b = excluded.b; select a, b from t order by a;
-- check
insert into t values (1, 'new', 1, 1), (5, 'five', 5, 5) on conflict do update set b = excluded.b returning a, b;
-- check
insert into t values (1, 'new', 1, 1), (5, 'five', 5, 5) on conflict do nothing returning a, b;
-- check
insert into t as x values (1, 'new', 1, 1) on conflict (a) do update set b = x.b || excluded.b; select b from t where a = 1;
-- check
create table s (x bigint, y varchar, z bigint, unique (x, y)); insert into s values (1, 'a', 1), (1, null, 2), (null, 'a', 3); insert into s values (1, 'a', 10), (1, null, 20), (null, 'a', 30) on conflict (x, y) do update set z = excluded.z; select * from s order by all;
-- check
create table s (x bigint, y varchar, z bigint, unique (x, y)); insert into s values (1, 'a', 1); insert into s values (1, 'a', 10) on conflict (y, x) do update set z = excluded.z; select * from s order by all;
-- check
create table s (x bigint, z bigint); create unique index i on s (x); insert into s values (1, 1); insert into s values (1, 5), (2, 6) on conflict (x) do update set z = excluded.z; select * from s order by all;
-- check
create table s (x bigint primary key, y bigint); insert into s select range, 0 from range(200000); insert into s select range * 2, 1 from range(200000) on conflict do update set y = excluded.y + 1; select y, count(*), sum(x) from s group by y order by y;
-- check
create table s (x varchar primary key, y bigint); insert into s select 'k' || (range % 100), 1 from range(1000) on conflict do nothing; insert into s select 'k' || range, 1 from range(150) on conflict do update set y = s.y + 1; select y, count(*) from s group by y order by y;
-- check
insert into t (a) values (1) on conflict (a) do update set c = default; select c from t where a = 1;
-- check
insert into t values (1, 'x', 1, 1) on conflict (a) do update set (b, c) = (excluded.b, 99); select * from t where a = 1;
-- check
insert into t by name select 1 as a, 'nm' as b on conflict do update set b = excluded.b; select * from t where a = 1;
