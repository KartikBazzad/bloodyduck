create table t(a int, b varchar); insert into t values (1, 'one'), (2, 'two');
create table big as select range a from range(200000);
-- end setup
-- check
begin; insert into t values (3, 'three'); rollback; select * from t order by a;
-- check
begin; insert into t values (3, 'three'); commit; select * from t order by a;
-- check
begin transaction; delete from t where a = 1; update t set b = 'zwei'; select * from t order by a;
-- check
start transaction; update t set a = a + 10; end transaction; select * from t order by a;
-- check
begin work; drop table t; create table t(z varchar); insert into t values ('new'); abort work; select * from t order by a;
-- check
begin; create or replace table t as select a * 2 as a from t; insert into t values (5); rollback transaction; select * from t order by a;
-- check
begin; create or replace table t as select a * 2 as a from t; insert into t values (5); commit work; select * from t order by a;
-- check
begin; insert into big select range from range(100000); delete from big where a % 2 = 0; insert into big values (-1); rollback; select count(*), sum(a), min(a) from big;
-- check
begin; insert into big select range from range(100000); delete from big where a % 2 = 0; insert into big values (-1); commit; select count(*), sum(a), min(a) from big;
-- check
begin; drop table t; rollback; begin; insert into t values (7, null); commit; select * from t order by a;
-- check
begin read only; select count(*) from t; 
-- check
begin read write; insert into t values (4, 'x'); end; select count(*) from t;
-- check
begin read only; drop table if exists nosuch; commit; select count(*) from t;
