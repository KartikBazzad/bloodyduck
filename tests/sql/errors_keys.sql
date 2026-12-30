-- Statements about keys that have to fail.
create table t (a bigint primary key, b varchar, c bigint default 7, d double); insert into t values (1, 'p', 10, 1.5), (2, 'q', 20, 2.5), (3, null, null, null), (4, 'p', 10, -0.0); create table n (k bigint, v varchar); insert into n values (2, 'two'), (3, 'three'), (3, 'drei'), (9, 'nine'), (null, 'none');
-- end setup
-- check
insert into t values (1, 'x', 1, 1);
-- check
insert into t values (null, 'x', 1, 1);
-- check
insert into t (b) values ('x');
-- check
insert into t values (8, 'x', 1, 1), (8, 'y', 1, 1);
-- check
insert into t select 5, 'x', 1, 1 from range(2);
-- check
update t set a = 1;
-- check
update t set a = 1 where a = 2;
-- check
update t set a = null where a = 2;
-- check
create unique index i on t (b);
-- check
create unique index i on t (c);
-- check
create index i on t (z);
-- check
create index i on nothing (a);
-- check
create index i on t (b); create index i on t (c);
-- check
drop index nothing;
-- check
create index i on t (b); drop index i; drop index i;
-- check
create table s (x bigint, primary key (y));
-- check
create table s (x bigint, primary key (x), primary key (x));
-- check
create table s (x bigint primary key, y bigint primary key);
-- check
alter table t add primary key (b);
-- check
alter table n add primary key (k);
-- check
alter table t drop column a;
-- check
insert into t values (1, 'x', 1, 1) on conflict (b) do nothing;
-- check
insert into n values (1, 'x') on conflict do nothing;
-- check
insert into n values (1, 'x') on conflict (k) do nothing;
-- check
insert or replace into n values (1, 'x');
-- check
insert into t values (1, 'x', 1, 1) on conflict (a) do update set nothing = 1;
-- check
insert into t values (1, 'x', 1, 1) on conflict (a) do update set b = excluded.nothing;
-- check
insert into t values (1, 'x', 1, 1) on conflict (a) do update set a = 2;
-- check
insert into t values (1, 'x', 1, 1) on conflict do update set b = max(excluded.b);
-- check
create table s (x bigint unique, y bigint unique); insert into s values (1, 1) on conflict do update set y = 2;
-- check
merge into t using n on a = k when matched then update set b = v;
-- check
merge into t using n on a = k when matched then error;
-- check
merge into t using n on a = k when not matched then insert (a) values (k);
-- check
merge into t using n on a = k when matched then update set nothing = 1;
-- check
merge into nothing using n on a = k when matched then delete;
-- check
merge into t using nothing on a = k when matched then delete;
-- check
merge into t using n on a = k when not matched then update set b = v;
-- check
merge into t using n on a = k when matched then insert values (1, 'x', 1, 1);
-- check
merge into t using n on a = k when not matched by source then update set b = v || nothing;
-- check
update t set b = v from nothing where a = k;
-- check
delete from t using nothing where a = k;
-- check
begin; insert into t values (1, 'x', 1, 1);
-- check
select nothing from (select rowid from t);
-- check
create table s (x bigint[] primary key);
-- check
create table s (x struct(a int) unique);
