-- CHECK: which rows get in, and how checks look.
create table t (a int check (a > 0), b int default 5, c varchar check (c is null or length(c) < 4), check (b is null or a <> b)); insert into t values (1, 2, 'x'), (2, null, 'yz'), (null, 7, null); create table s (n int); insert into s select range from range(1, 30);
-- end setup
-- check
insert into t values (3, 4, 'abc'), (null, null, null); select * from t order by a nulls last, b;
-- check
insert into t (a) values (9); select * from t order by a;
-- check
insert into t select n, n + 1, 'n' from s; select count(*), sum(a), sum(b) from t;
-- check
update t set a = a + 10; select * from t order by a;
-- check
update t set b = null, a = 2 where a = 1; select * from t order by a, c;
-- check
update t set c = c || 'z' where a = 2; select c from t where a = 2;
-- check
insert into t values (5, 6, 'fiv') returning a, c;
-- check
delete from t where a = 1; insert into t values (1, 1000, 'new'); select * from t order by a;
-- check
create table u (x int, y int, constraint sum_is_small check (x + y < 100), check (x in (1, 2, 3)), check (case when x = 1 then y > 0 else true end)); insert into u values (1, 1), (2, -5), (3, 90), (null, null), (1, null); select * from u order by all;
-- check
create table u (x double check (x between 0 and 1), y varchar check (y like 'a%'), z varchar check (regexp_full_match(z, '[a-z]+')), d date check (d >= date '2020-01-01')); insert into u values (0.5, 'abc', 'xyz', '2020-01-01'), (1, 'a', 'x', '2024-02-29'), (null, null, null, null); select * from u order by x;
-- check
create table u (x int, y int check (y > x)); insert into u values (1, 2), (-5, -4); select * from u order by x;
-- check
create table u (x int not null check (x > 0) check (x < 10) unique); insert into u values (1), (9); select * from u order by x;
-- check
create table u (x int primary key check (x > 0)); insert into u values (1), (2); insert into u values (1) on conflict do nothing; insert into u values (2) on conflict (x) do update set x = 3; select * from u order by x;
-- check
create table u (x int check (x > 0)); insert into u values (1), (2); create table v as select * from u; insert into v values (-1); select * from v order by x;
-- check
create temp table u (x int check (x > 0)); insert into u values (1); select * from u;
-- check
create table u (l int[] check (len(l) < 3), m struct(a int, b varchar) check (m.a > 0)); insert into u values ([1, 2], {'a': 1, 'b': 'x'}), (null, null), ([], {'a': null, 'b': null}); select count(*) from u;
-- check
create table u (d decimal(5,2) check (d > 0.5), h decimal(30,2) check (h % 2 = 0)); insert into u values (0.51, 4), (999.99, 100000000000000000000); select * from u order by d;
-- check
select constraint_type, constraint_text, expression, constraint_column_indexes, constraint_column_names from duckdb_constraints() where table_name = 't' and len(constraint_column_names) = 1 and constraint_column_names[1] = 'a' order by all;
-- check
create table u (x int, y int, check (x > 0 and not (y > 0 or 3 = 2 * 4 % 5))); select constraint_text, expression, constraint_name from duckdb_constraints() where table_name = 'u';
-- check
create table u (x int check (x > 0), "My y" int check ("My y" <> 3)); select constraint_text, constraint_column_names from duckdb_constraints() where table_name = 'u' order by all;
-- check
select constraint_name, constraint_type, table_name from information_schema.table_constraints where constraint_name not like '%b%' and constraint_name not like '%c_check' order by all;
-- check
select column_name, constraint_name, constraint_type, constraint_text from information_schema.constraint_column_usage where constraint_name <> 't_b_a_b_check' and constraint_name <> 't_b_a_check' and constraint_name not like '%c_c%' and constraint_name <> 't_c_check' order by all;
-- check
select constraint_name from information_schema.key_column_usage;
-- check
select table_name, column_count, check_constraint_count from duckdb_tables() order by all;
-- check
begin; insert into t values (50, 51, 'ok'); rollback; insert into t values (60, 61, 'ok'); select max(a) from t;
-- check
alter table t rename to w; insert into w values (4, 5, 'w'); select count(*) from w;
-- check
alter table t add column e int default 3; insert into t values (4, 5, 'w', 6); select sum(e) from t;
