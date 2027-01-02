-- Foreign keys have to refuse these.
create table p (id int primary key, name varchar unique, n int); create table c (id int primary key, pid int references p (id), pname varchar references p (name)); insert into p values (1, 'a', 10), (2, 'b', 20), (3, 'c', 30), (4, null, 40); insert into c values (1, 1, 'b'), (2, 1, null), (3, null, 'c'), (4, 3, 'c');
-- end setup
-- check
insert into c values (5, 9, null);
-- check
insert into c values (5, 1, 'zz');
-- check
insert into c values (5, 1, null), (6, 7, null);
-- check
insert into c select range + 10, range % 5 + 1, null from range(1000);
-- check
update c set pid = 9 where id = 1;
-- check
update c set pid = pid + 1;
-- check
delete from p where id = 1;
-- check
delete from p where name = 'b';
-- check
delete from p;
-- check
update p set id = 9 where id = 1;
-- check
update p set name = 'q' where id = 2;
-- check
truncate p;
-- check
drop table p;
-- check
create or replace table p (x int);
-- check
create table d (x int references nothing (id));
-- check
create table d (x int references p (nothing));
-- check
create table d (x int references p (n));
-- check
create table d (x int references p (id, name));
-- check
create table d (x varchar references p (id));
-- check
create table d (x int, foreign key (y) references p (id));
-- check
create table k (x int); create table d (x int references k);
-- check
create table d (x int references p (id) on delete nothing);
-- check
create temp table d (x int references p (id));
-- check
insert into c values (1, 9, null) on conflict (id) do update set pid = excluded.pid;
-- check
begin; insert into p values (9, 'i', 0); rollback; insert into c values (9, 9, 'i');
-- check
create table g (x int, y int, primary key (x, y)); create table h (a int, b int, foreign key (a, b) references g); insert into g values (1, 2); insert into h values (2, 1);
-- check
create table tree (id int primary key, up int references tree (id)); insert into tree values (1, 5);
-- check
create table tree (id int primary key, up int references tree (id)); insert into tree values (1, null); insert into tree values (2, 1); delete from tree where id = 1;
-- check
alter table c drop column pid;
-- check
alter table p drop column id;
