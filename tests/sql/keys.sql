-- PRIMARY KEY, UNIQUE, indexes, and rows found by them. UPDATE ... FROM and DELETE ... USING.
create table t (a bigint primary key, b varchar, c bigint default 7, d double); insert into t values (1, 'p', 10, 1.5), (2, 'q', 20, 2.5), (3, null, null, null), (4, 'p', 10, -0.0); create table n (k bigint, v varchar); insert into n values (2, 'two'), (3, 'three'), (3, 'drei'), (9, 'nine'), (null, 'none');
-- end setup
-- check
select * from t where a = 3;
-- check
select * from t where a in (4, 1, null, 77, 1) order by a;
-- check
select * from t where a = null;
-- check
select * from t where a = 2 and b = 'x';
-- check
select * from t where 1 = a;
-- check
create index i on t (b); select a from t where b = 'p' order by a;
-- check
create index i on t (b, c); select a from t where b = 'p' and c = 10 order by a;
-- check
create index i on t (c, b); select a from t where b in ('p', 'q') and c in (10, 20, 30) order by a;
-- check
create index i on t (d); select a from t where d = 0.0;
-- check
create index i on t (d); select a from t where d = 'nan'::double; 
-- check
create index i on t (d); insert into t values (5, 'n', 1, 'nan'); select a from t where d = 'nan'::double;
-- check
create index i on t (b); select count(*) from t where b is null;
-- check
create index i on t (b); drop index i; select a from t where b = 'q';
-- check
create index if not exists i on t (b); create index if not exists i on t (c); drop index if exists nothing; drop index i; select index_name from duckdb_indexes();
-- check
create unique index i on t (b, a); insert into t values (6, 'p', 1, 1); select count(*) from t where b = 'p' and a = 6;
-- check
create table s (x varchar, y date, z decimal(9, 2), primary key (x, y)); insert into s values ('a', '2024-01-01', 1.5), ('a', '2024-01-02', 2.5), ('b', '2024-01-01', 3.5); select z from s where y = date '2024-01-01' and x = 'a';
-- check
create table s (x decimal(9, 2) unique, y decimal(38, 3) unique, z boolean); insert into s values (1.5, 1.5, true), (2.5, 12345678901234567890123.5, false), (null, null, null), (null, null, null); select x, y, z from s where x = 1.50 or y > 5; 
-- check
create table s (y decimal(38, 3) unique, z int); insert into s values (1.5, 1), (12345678901234567890123.5, 2); select z from s where y = 12345678901234567890123.500;
-- check
create table s (x timestamp primary key, y time unique, z timestamptz unique); insert into s values ('2024-01-01 10:00:00', '10:00:00', '2024-01-01 10:00:00+00'); select count(*) from s where x = '2024-01-01 10:00:00' and y = '10:00:00' and z = '2024-01-01 11:00:00+01';
-- check
create table s (x boolean unique); insert into s values (true), (false), (null), (null); select count(*) from s where x = false;
-- check
create table s (x blob primary key); insert into s values ('\xAA'::blob), ('ab'::blob); select count(*) from s where x = 'ab'::blob;
-- check
create table s (x varchar primary key); insert into s select 'k' || range from range(5000); select x from s where x in ('k17', 'k4999', 'k5000') order by x;
-- check
create table s (x bigint primary key, y bigint); insert into s select range, range % 7 from range(300000); create index j on s (y); select count(*), sum(x) from s where y = 3; 
-- check
create table s (x bigint primary key, y bigint); insert into s select range, range % 7 from range(300000); delete from s where x % 3 = 0; select * from s where x in (3, 4, 299999, 299998) order by x;
-- check
create table s (x bigint primary key, y bigint); insert into s select range, range % 1000 from range(300000); create index j on s (y); delete from s where x < 250000; insert into s select range, 5 from range(10); select count(*), min(x), max(x) from s where y = 5;
-- check
create table s (x bigint primary key, y bigint); insert into s select range, range from range(300000); update s set x = -x; select y from s where x = -299999; 
-- check
create table s (x bigint primary key, y bigint); insert into s select range, range from range(300000); update s set x = -x where x % 2 = 0; insert into s values (4, 0); select x, y from s where x in (4, -4, 5, -5) order by x;
-- check
create table s (x bigint, y bigint); insert into s select range % 1000, range from range(200000); alter table s add primary key (y); select x from s where y = 199999;
-- check
select t.a, n.v from n join t on t.a = n.k order by 1, 2;
-- check
select n.k, t.b from n left join t on t.a = n.k order by 1, 2;
-- check
select t.a from t semi join n on t.a = n.k order by 1;
-- check
select a from t where a not in (select k from n where k is not null) order by a;
-- check
create table s (x bigint primary key, y bigint); insert into s select range, range * 2 from range(300000); select k, y from n join s on x = k order by 1, 2;
-- check
create table s (x bigint primary key, y bigint); insert into s select range, range * 2 from range(300000); select k, y from n left join s on x = k order by 1, 2;
-- check
create table s (x bigint primary key, y bigint); insert into s select range, range * 2 from range(300000); select sum(y) from s where x in (select k from n);
-- check
update t set a = a + 1; select a from t order by a;
-- check
update t set a = 5 - a; select a, b from t order by a;
-- check
update t set a = 9 where a = 1; select * from t where a = 9; 
-- check
update t set c = 0 where a = 2; select c from t where a = 2;
-- check
delete from t where a = 2; insert into t values (2, 'new', 0, 0); select b from t where a = 2;
-- check
delete from t; insert into t select range, 'x', 1, 1 from range(3); select count(*) from t where a = 2;
-- check
truncate t; insert into t values (1, 'z', 1, 1); select b from t where a = 1;
-- check
create or replace table t (a bigint unique); insert into t values (null), (null), (1); select count(*) from t;
-- check
drop table t; create table t (a bigint); insert into t values (1), (1); select count(*) from t where a = 1;
-- check
create temp table s (x bigint primary key); insert into s values (1), (2); select * from s where x = 2;
-- check
begin; insert into t values (5, 'e', 1, 1); rollback; insert into t values (5, 'f', 1, 1); select b from t where a = 5;
-- check
begin; delete from t where a = 1; insert into t values (1, 'again', 1, 1); commit; select b from t where a = 1;
-- check
alter table t add column e bigint default 4; select e from t where a = 3;
-- check
alter table t drop column c; select d from t where a = 2;
-- check
alter table t alter column c type varchar; select c from t where a = 2;
-- check
update t set b = v from n where a = k and k <> 3; select a, b from t order by a;
-- check
update t set (b, c) = (v, k * 2) from n where a = k and v like 't%'; select a, b, c from t order by a;
-- check
update t as x set c = x.c + s.m from (select max(k) as m from n) s; select a, c from t order by a;
-- check
update t set b = null, c = default where a = 1 returning a, b, c;
-- check
update t set b = v from n where a = k and v = 'two' returning a, b;
-- check
update t set d = n.k from n join t as o on n.k = o.a where t.a = o.a and v <> 'drei'; select a, d from t order by a;
-- check
delete from t using n where a = k; select a from t order by a;
-- check
delete from t using n, range(2) r(i) where a = k and v = 'two' returning a, b;
-- check
describe t;
-- check
select column_name, key from (describe t);
-- check
create table s (x bigint, y bigint unique, z bigint, primary key (x, z)); select column_name, "null", key from (describe s);
-- check
select name, pk from pragma_table_info('t');
-- check
create table s (x bigint, y bigint unique, z bigint not null, primary key (x, z)); create unique index j on s (y, x); select table_name, constraint_type, constraint_text, constraint_column_indexes, constraint_column_names, constraint_name from duckdb_constraints() order by all;
-- check
create index j on t (b, c); create unique index k on t (a); select index_name, table_name, is_unique, is_primary, expressions, sql from duckdb_indexes() order by 1;
-- check
create table s (x bigint, y bigint unique, z bigint, primary key (x, z)); select table_name, column_name, constraint_name, ordinal_position from information_schema.key_column_usage order by all;
-- check
create table s (x bigint, y bigint unique, z bigint, primary key (x, z)); select table_name, constraint_name, constraint_type from information_schema.table_constraints order by all;
-- check
select table_name, column_name, constraint_type, constraint_text from information_schema.constraint_column_usage order by all;
-- check
select index_count, has_primary_key from duckdb_tables() order by table_name;
-- check
with q as (select k from n where v = 'two') delete from t where a in (select k from q); select a from t order by a;
-- check
with q as (select max(k) as m from n) update t set c = m from q where a = 1; select c from t where a = 1;
-- check
with q(x) as (select 5) insert into t select x, 'five', 1, 1 from q; select b from t where a = 5;
-- check
select rowid, a from t order by rowid;
-- check
select a from t where rowid = 2;
-- check
select max(rowid) from t;
