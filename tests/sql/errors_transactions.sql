create table t(a int not null);
-- end setup
-- check
commit;
-- check
rollback;
-- check
end transaction;
-- check
begin; begin;
-- check
begin; commit; commit;
-- check
begin read only; insert into t values (1);
-- check
begin read only; create table u(a int);
-- check
begin read only; delete from t;
-- check
begin read only; drop table t;
-- check
begin; insert into t values (1); checkpoint;
-- check
begin isolation level serializable;
-- check
savepoint a;
-- check
begin; commit and chain;
-- check
begin transaction work;
