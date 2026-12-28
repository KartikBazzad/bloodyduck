-- Views, ALTER TABLE, temporary tables, DEFAULT and RETURNING.
create table t (a bigint, b varchar); insert into t values (1, 'p'), (2, 'q'), (3, null); create table u (x bigint, d date); insert into u values (5, date '2024-01-02'), (6, null);
-- end setup
-- check
create view v as select a, b || '!' as c from t; from v order by a;
-- check
create view v(x, y) as from t; select x, y from v where x > 1 order by x;
-- check
create view v(x) as from t; from v order by x;
-- check
create view v as select * from t; alter table t add column z bigint; from v order by a;
-- check
create view v as select * from t; alter table t rename column a to q; select q from v order by 1;
-- check
create view v as select 1 as a; create or replace view v as select 2 as z; from v;
-- check
create view v as select a from t; create view w as select a + 1 as a from v; select v.a, w.a from v join w using (a) order by 1;
-- check
create view v as select a from t; with t as (select 9 as z) select * from v, t order by 1;
-- check
create view v as with t as (select 9 as a) select a from t; select v.a, t.a from v, t order by 2;
-- check
create view v as select a from t; select * from u where exists (from v where v.a = u.x - 4) order by 1;
-- check
create view v as select a from t; select x, (select max(a) from v where v.a < u.x - 3) as m from u order by 1;
-- check
create view v as select x.a from t x; select v.a, x.a from v, t x where v.a = x.a order by 1;
-- check
create view v as select a from t order by a desc limit 2; from v; 
-- check
create view v as select a, count(*) over () as n from t; select sum(n) from v y where y.a > 1;
-- check
create view v as from range(3) r(i); create view w as from range(4) r(i); select v.i, w.i, k.i from v, w, v as k where v.i = w.i and k.i = v.i order by 1;
-- check
create view main.v as from main.t; select count(*) from main.v; 
-- check
create view if not exists v as select 1 as x; create view if not exists v as select 2 as x; from v;
-- check
create view v as select 1 as x; drop view v; drop view if exists v; create table v (z bigint); insert into v values (7); from v;
-- check
create view v as select a from t; alter view v rename to w; from w order by a;
-- check
create view v as select a from t; alter table v rename to w; select a from w order by a;
-- check
create view v as select a, b from t; select table_name, table_type from information_schema.tables order by 1;
-- check
create view v as select a, b from t; select column_name, data_type from information_schema.columns where table_name = 'v' order by ordinal_position;
-- check
create view v as select a, b from t; describe v;
-- check
create view v as select a, b from t; select view_name, column_count from duckdb_views() where not internal;
-- check
create view v as select a from t where a in (select a from t where b is null); from v;
-- check
create view v as select b, sum(a) as s from t group by rollup (b); select * from v where s > 2 order by s, b;
-- check
create view v as select a from t union all select x from u; select count(*), sum(a) from v;
-- check
create view v as pivot t on b in ('p', 'q') using sum(a); from v;
-- check
create view "My View" as select a as "a b" from t; select "a b" from "My View" order by 1;
-- check
create view v as select a -- the key
 from t; from v order by a;
-- check
create view v as select a from t; begin; drop view v; create view v as select 5 as z; rollback; from v order by 1;
-- check
alter table t add column c bigint default 7; insert into t(a) values (9); from t order by a;
-- check
alter table t add c varchar; from t order by a;
-- check
alter table t add column if not exists a varchar; describe t;
-- check
alter table t add column e double default 1.5; alter table t add column f date default date '2020-02-29'; alter table t add column g decimal(5,2) not null default 2; from t order by a;
-- check
alter table t drop column a; from t order by b;
-- check
alter table t add column c bigint default 1; alter table t drop b; insert into t values (8, 9); from t order by a;
-- check
alter table t drop column if exists zz; describe t;
-- check
alter table t rename a to z; select z from t order by z;
-- check
alter table t rename column a to A; describe t;
-- check
alter table t rename to w; create table t (z bigint); select count(*) from w; select count(*) from t;
-- check
alter table t alter column a type varchar; select a || 'x' from t order by 1;
-- check
alter table t alter a set data type double using a * 1.5; from t order by a;
-- check
alter table t alter b type bigint using length(b); from t order by a;
-- check
alter table t alter a type decimal(10,2); select a, a / 4 from t order by a;
-- check
alter table t alter a set default 5; insert into t(b) values ('z'); alter table t alter a drop default; insert into t(b) values ('y'); from t order by b, a;
-- check
alter table t alter a set not null; describe t;
-- check
alter table t alter a set not null; alter table t alter a drop not null; insert into t values (null, null); select count(*) from t;
-- check
alter table if exists nope add column x bigint; from t order by a;
-- check
begin; alter table t add column c bigint default 1; alter table t rename a to z; alter table t drop b; insert into t values (4, 5); alter table t rename to w; drop table u; rollback; from t order by a;
-- check
begin; insert into t values (4, 'r'); alter table t drop b; alter table t alter a type varchar; commit; from t order by a;
-- check
create temp table q (a bigint); insert into q values (1), (2); update q set a = a + 1; delete from q where a = 2; from q;
-- check
create temporary table q as select a from t; select count(*) from q join t using (a);
-- check
create temp table q as select 1 as x; select table_name, table_type from information_schema.tables order by 1;
-- check
create temp view v as select 1 as x; from v;
-- check
create table d (a bigint default 1 + 1, b varchar default 'x' || 'y', c date default current_date, e double default random()); insert into d(a) values (9); insert into d default values; select a, b, c = current_date, e >= 0 and e < 1 from d order by a;
-- check
create table d (a bigint default 5, b bigint); insert into d values (default, 3), (4, default), (default, default); from d order by a, b;
-- check
create table d (a bigint default 5, b bigint); insert into d (b, a) values (1, default), (2, 3); from d order by b;
-- check
create table d (a bigint default 5, b bigint); insert into d(b) select range from range(3000); update d set a = 1 where b > 10; update d set a = default where b > 20; select a, count(*) from d group by a order by a;
-- check
create table d (a bigint default 5, b bigint); insert into d by name select 7 as b; insert into d by name select 8 as b, 9 as a; from d order by b;
-- check
create table d (a bigint default '12' not null, b varchar default 'it''s'); insert into d(a) values (1); insert into d default values; from d order by a;
-- check
create table d (a varchar default 5, b bigint default 2.6, c timestamp default '2024-01-01 10:00:00'); insert into d default values; select a, b, c::varchar from d;
-- check
create table d (i bigint, e double default random()); insert into d(i) from range(5000); select count(distinct e) = 5000, count(*) from d;
-- check
create table d (a bigint default 5, b varchar default 'x', c bigint not null); select column_name, column_default, is_nullable from information_schema.columns where table_name = 'd' order by ordinal_position;
-- check
create table d (a bigint default 5, b varchar default 'x', c bigint not null); describe d;
-- check
create table d (a bigint default 5, b varchar default 'x', c bigint not null); pragma table_info('d');
-- check
insert into t by position select 5, 'p'; from t order by a;
-- check
create table c (x, y) as select * from t; select y, x from c order by x;
-- check
create table c as select * from t with no data; insert into c values (1, 'a'); from c;
-- check
create table c as select * from t with data; select count(*) from c;
-- check
insert into t values (4, 'r') returning *;
-- check
insert into t values (4, 'r'), (5, 's') returning a + 1 as z, b, t.a, upper(b);
-- check
insert into t (b) values ('r') returning a is null, t.*;
-- check
insert into t select x, 'n' from u where x > 5 returning a;
-- check
update t set a = a * 10 where a >= 2 returning a, b;
-- check
update t set a = a * 10, b = coalesce(b, 'none') where a >= 2 returning *, a / 10 as before; 
-- check
update t set a = 100 where a = 2 returning a; from t order by a;
-- check
update t set b = 'k' where a = 77 returning b;
-- check
update t as x set a = x.a + 5 where x.b = 'p' returning x.a;
-- check
update t x set b = 'w' where x.a = 1; from t order by a;
-- check
delete from t where a = 1 returning *;
-- check
delete from t where a = 1 returning b; from t order by a;
-- check
delete from t as x where x.a = 1 or x.b is null returning x.b, a;
-- check
delete from t returning a; 
-- check
delete from t where a > 50 returning *;
-- check
create table n as select range as i from range(20000); delete from n where random() < 0.5; select count(*) between 8000 and 12000 as ok, count(distinct i) = count(*) from n;
-- check
create table n as select range as i, 0::bigint as k from range(20000); update n set k = 1 where random() < 0.5; select sum(k) between 8000 and 12000 as ok, count(*), sum(i) from n;
-- check
begin; delete from t where a = 1 returning a; rollback; select count(*) from t;
