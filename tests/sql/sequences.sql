-- Sequences: numbers, and how sequences look.
create sequence s; create sequence down increment by -3 start 10 minvalue -5 maxvalue 10; create sequence round start 2 maxvalue 4 cycle; create table t (id int default nextval('s'), v varchar);
-- end setup
-- check
select nextval('s'), nextval('s');
-- check
select nextval('s') from range(5);
-- check
select nextval('s'); select nextval('s'); select currval('s'), nextval('s');
-- check
select nextval('s') + 10 * nextval('down') from range(3);
-- check
select nextval('round') from range(7);
-- check
select nextval('down') from range(6);
-- check
insert into t (v) values ('a'), ('b'); insert into t (v) select 'c' || range from range(3); insert into t values (70, 'x'), (default, 'y'); select * from t order by id;
-- check
insert into t default values; insert into t default values; select * from t order by id;
-- check
insert into t (v) select 'r' || range from range(300000); select count(*), count(distinct id), min(id), max(id), sum(case when v = 'r' || (id - 1) then 1 end) from t;
-- check
insert into t (v) values ('a') returning id, v;
-- check
insert into t (v) values ('a'), ('b'); update t set id = nextval('s') where v = 'a'; select * from t order by id;
-- check
create table u as select nextval('s') k, range r from range(4); select * from u order by k;
-- check
select case when range % 2 = 0 then nextval('s') end x from range(6);
-- check
select range, nextval('s') from range(5) where range > 2;
-- check
with q as (select nextval('s') n from range(3)) select sum(n), count(*) from q;
-- check
select max(nextval('s')) from range(10);
-- check
create sequence if not exists s start 100; select nextval('s');
-- check
create sequence a; create or replace sequence a start 100; select nextval('a');
-- check
create sequence a increment 5 start with 20; select nextval('a'), nextval('a');
-- check
create sequence a minvalue 3; select nextval('a');
-- check
create sequence a increment by -1; select nextval('a'), nextval('a');
-- check
create sequence a increment by -1 maxvalue 9; select nextval('a');
-- check
create temp sequence a start 4; select nextval('a');
-- check
create sequence a no cycle maxvalue 2; select nextval('a'), nextval('a');
-- check
create sequence a; select nextval('a'); drop sequence a; create sequence a start 9; select nextval('a');
-- check
drop sequence if exists nothing; select 1;
-- check
begin; create sequence a; select nextval('a'); commit; select nextval('a');
-- check
select nextval('s'); create table u (k int default (nextval('s') * 10)); insert into u default values; select * from u;
-- check
select sequence_name, temporary, start_value, min_value, max_value, increment_by, cycle, last_value, sql from duckdb_sequences() order by all;
-- check
select nextval('s'); select nextval('s'); select sequence_name, start_value, last_value, sql from duckdb_sequences() where sequence_name = 's';
-- check
select nextval('S'), nextval('"s"');
-- check
select count(*) from duckdb_tables(); 
-- check
select column_name, column_default from duckdb_columns() where table_name = 't' order by all;
-- check
select nextval('s') from range(3) order by 1 desc;
-- check
select nextval('s') n from range(2) a, range(2) b order by 1;
-- check
create view v as select nextval('s') n; select n from v; select n from v;
-- check
select nextval('round') as n from range(3) union all select 50;
