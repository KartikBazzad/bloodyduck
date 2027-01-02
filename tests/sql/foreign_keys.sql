-- FOREIGN KEY: which rows get in, which can go, and how foreign keys look.
create table p (id int primary key, tag varchar unique, n int); create table c (id int primary key, pid int references p (id), ptag varchar references p (tag)); insert into p values (1, 'a', 10), (2, 'b', 20), (3, 'c', 30), (4, null, 40); insert into c values (1, 1, 'b'), (2, 1, null), (3, null, 'c'), (4, 3, 'c');
-- end setup
-- check
insert into c values (5, 2, 'a'), (6, null, null); select * from c order by id;
-- check
insert into c select range + 10, range % 4 + 1, null from range(1000); select pid, count(*) from c group by pid order by pid;
-- check
delete from p where id = 4; select count(*) from p;
-- check
delete from c where pid = 1; delete from p where id = 1; select id from p order by id;
-- check
update p set n = n + 1; select sum(n) from p;
-- check
update c set pid = 2 where id = 1; select pid from c order by id;
-- check
update c set pid = null, ptag = null; delete from p; select count(*) from p, c;
-- check
delete from c; drop table c; drop table p; select count(*) from duckdb_tables();
-- check
drop table c; delete from p where id = 1; select count(*) from p;
-- check
create table g (x int, y int, primary key (x, y)); create table h (a int, b int, foreign key (a, b) references g (x, y)); insert into g values (1, 1), (1, 2), (2, 1); insert into h values (1, 2), (2, 1), (1, null), (null, 7), (null, null); select * from h order by all;
-- check
create table g (x int, y int, primary key (x, y)); create table h (a int, b int, foreign key (a, b) references g); insert into g values (1, 1), (1, 2), (2, 1); insert into h values (1, 2); select * from h order by all;
-- check
create table g (x varchar, y date, unique (x, y)); create table h (a varchar, b date, foreign key (a, b) references g (x, y)); insert into g values ('a', '2020-01-01'), ('b', '2020-01-02'), (null, '2020-01-01'); insert into h values ('b', '2020-01-02'), ('zz', null); select * from h order by all;
-- check
create table tree (id int primary key, up int references tree (id)); insert into tree values (1, null); insert into tree values (2, 1), (3, 1); insert into tree values (4, 3); delete from tree where id = 4; select * from tree order by id;
-- check
insert into c values (1, 2, 'a') on conflict (id) do update set pid = excluded.pid; select * from c order by id;
-- check
insert into c values (1, 77, 'a') on conflict do nothing; select count(*) from c;
-- check
insert into p values (1, 'z', 5) on conflict (id) do update set n = excluded.n; select * from p order by id;
-- check
begin; insert into p values (9, 'i', 0); insert into c values (9, 9, 'i'); rollback; select count(*) from p; 
-- check
begin; insert into p values (9, 'i', 0); insert into c values (9, 9, 'i'); commit; select * from p join c on pid = p.id order by all;
-- check
create table k (x double primary key); create table l (x double references k); insert into k values (0.0), (1.5), ('nan'::double); insert into l values (1.5), ('nan'::double), (0.0); select * from l order by x;
-- check
create table k (x decimal(10,2) primary key); create table l (x decimal(10,2) references k); insert into k values (1.50), (2); insert into l values (1.5), (2.00); select * from l order by x;
-- check
create temp table k (x int primary key); create temp table l (x int references k); insert into k values (1); insert into l values (1); select * from l;
-- check
select constraint_type, constraint_text, expression, constraint_column_indexes, constraint_column_names, constraint_name, referenced_table, referenced_column_names from duckdb_constraints() where table_name = 'c' order by all;
-- check
create table g (x int, y int, primary key (x, y)); create table h (a int, b int, foreign key (a, b) references g); select constraint_text, constraint_name, referenced_table, referenced_column_names from duckdb_constraints() where table_name = 'h' order by all;
-- check
select constraint_name, constraint_type, table_name from information_schema.table_constraints order by all;
-- check
select table_name, column_name, constraint_name, constraint_type, constraint_text from information_schema.constraint_column_usage order by all;
-- check
select constraint_name, table_name, column_name, ordinal_position, position_in_unique_constraint from information_schema.key_column_usage order by all;
-- check
select constraint_name, unique_constraint_name, match_option, update_rule, delete_rule from information_schema.referential_constraints order by all;
-- check
truncate c; truncate p; select count(*) from p;
-- check
alter table c add column more int default 1; insert into c values (9, 1, 'a', 2); select sum(more) from c;
