create table t (a bigint, b varchar); insert into t values (1, 'p'), (2, 'q'), (null, 'n'); create view v as select 1 as x;
-- end setup
-- check
create view w as select * from nope;
-- check
create view w(x, y, z) as select 1, 2;
-- check
create view w as from t; alter table t rename to z; from w;
-- check
create view v as select 2 as x;
-- check
create or replace view t as select 1;
-- check
create or replace table v as select 1;
-- check
insert into v values (1);
-- check
update v set x = 2;
-- check
delete from v;
-- check
drop table v;
-- check
drop view t;
-- check
drop view nope;
-- check
drop table nope;
-- check
create view w as from t; create view y as from w; create or replace view w as from y; from w;
-- check
alter table t add column a bigint;
-- check
alter table t add column c bigint not null;
-- check
alter table t add column c bigint, add column d bigint;
-- check
alter table t drop column a; alter table t drop column b;
-- check
alter table t drop column zz;
-- check
alter table t rename a to b;
-- check
alter table t rename a to z; select a from t;
-- check
alter table t rename to v;
-- check
alter table t alter b type bigint;
-- check
alter table t alter a set not null;
-- check
alter table nope add column x bigint;
-- check
alter view v rename column x to z;
-- check
create table d (a bigint default nope);
-- check
create table d (a bigint, b bigint default a);
-- check
create table d (a bigint default (select 1));
-- check
create table d (a bigint default sum(1));
-- check
create table d (a bigint default 'abc'); insert into d default values;
-- check
create table d (a bigint not null, b bigint default 1); insert into d (b) values (2);
-- check
insert into t select default;
-- check
insert into t by name select 1 as zz;
-- check
insert into t values (3, 'r') returning sum(a);
-- check
insert into t values (3, 'r') returning (select 1);
-- check
insert into t values (3, 'r') returning row_number() over ();
-- check
insert into t values (3, 'r') returning nope;
-- check
truncate t returning *;
-- check
create temp table t as select 1 as x; create temp table t as select 2 as x;
