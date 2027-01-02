-- CHECK has to refuse these.
create table t (a int check (a > 0), b int default 5, c varchar check (c is null or length(c) < 4), check (b is null or a <> b)); insert into t values (1, 2, 'x'), (2, null, 'yz'), (null, 7, null); create table s (n int); insert into s select range from range(-1, 30);
-- end setup
-- check
insert into t values (0, 1, 'x');
-- check
insert into t values (3, 4, 'x'), (-3, 4, 'x');
-- check
insert into t values (4, 4, 'x');
-- check
insert into t (a) values (5);
-- check
insert into t (c) values ('long');
-- check
insert into t select n, 100, 'n' from s;
-- check
update t set a = a - 1;
-- check
update t set b = a;
-- check
update t set b = 1 where a = 1;
-- check
update t set c = c || 'zz' where a = 2;
-- check
create table u (x int primary key check (x > 0)); insert into u values (1); insert into u values (1) on conflict (x) do update set x = 0;
-- check
create table u (x int primary key check (x < 5)); insert into u values (1); insert into u values (1) on conflict (x) do update set x = excluded.x + 9;
-- check
create table u (x int check (y > 0));
-- check
create table u (x int check (sum(x) > 0));
-- check
create table u (x int check (x > (select 1)));
-- check
create table u (x int check (row_number() over () > 0));
-- check
create table u (x int check);
-- check
create table u (x int, check x > 0);
-- check
create table u (x varchar check (nofunc(x) > 0));
-- check
create table u (x int check (x / 0 > 1 and nothing));
-- check
create table u (x int, y int, check (x > 0), check (z > 0));
-- check
alter table t drop column b;
-- check
alter table t rename to w; insert into w values (0, 1, 'x');
-- check
merge into t using s on t.a = s.n when not matched then insert (a, b) values (n, 100);
-- check
create table u (d decimal(5,2) check (d > 0.5)); insert into u values (0.5);
-- check
create table u (x int, y int, constraint x check (x > 0), check (y > 0)); insert into u values (1, 0);
-- check
create table u (x int default -1 check (x > 0)); insert into u default values;
-- check
create table u (x varchar check (x::int > 0)); insert into u values ('abc');
