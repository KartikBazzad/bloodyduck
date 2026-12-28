create table t (a bigint not null, b double, s varchar, d date, m decimal(10,2), f boolean, w timestamp); insert into t values (1,2.5,'x',date '2024-01-01',1.25,true,null),(3,null,'yy',date '2024-01-03',7.5,false,timestamp '2024-01-01 10:00:00'),(3,9,'yy',null,null,null,null),(10,0.1,'z',null,3,true,null);
create table "My T" ("a b" bigint, c varchar); create table empty (x decimal(6,3), y varchar);
-- end setup
-- check
select column_name, column_type, min, max, approx_unique, count, null_percentage from (summarize t);
select column_name, avg::double, std::double from (summarize t) where column_type in ('BIGINT', 'DOUBLE', 'DECIMAL(10,2)');
select column_name, avg, q50 from (summarize t) where column_name in ('d', 'w');
select column_name, column_type, min, max, avg, std, q25, count, null_percentage from (summarize empty);
select column_name, min, max, count from (summarize select a + 1 as q, s from t where a > 1);
select column_name, min, max from (summarize from "My T");
select column_name, max from (summarize with q as (select a * 2 as z from t) select z, z as y from q order by z limit 2);
select count(*) from (summarize t) x join (describe t) y on x.column_name = y.column_name and x.column_type = y.column_type;
describe t;
describe "My T";
describe select b, m, s || 'x' as q, m * a from t;
describe summarize t;
describe (select 1.5 as x);
describe values (1.5, 'a');
select column_name from (describe t) where column_type = 'DATE';
pragma table_info('t');
select name from pragma_table_info('t') where type like 'D%';
-- check
select table_name, column_name, data_type, is_nullable, ordinal_position from information_schema.columns where table_name in ('t', 'My T', 'empty') order by 1, 5;
select table_schema, table_name, table_type from information_schema.tables order by all;
select table_name, column_count, estimated_size, sql from duckdb_tables() order by 1;
select c.table_name, count(*) from information_schema.columns c join information_schema.tables t using (table_name) group by all order by all;
select column_name from duckdb_columns() where table_name = 't' order by column_index;
select count(*) from main.t;
select t.a from main.t order by t.a;
