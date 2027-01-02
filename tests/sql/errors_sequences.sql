-- Statements about sequences that have to fail.
create sequence s; create sequence small maxvalue 2; create table t (id int default nextval('s'), v varchar);
-- end setup
-- check
select nextval('nothing');
-- check
select currval('s');
-- check
select nextval('small') from range(3);
-- check
select nextval('small'), nextval('small'); select nextval('small');
-- check
create sequence s;
-- check
drop sequence s;
-- check
drop sequence nothing;
-- check
create sequence a increment by 0;
-- check
create sequence a minvalue 5 maxvalue 4;
-- check
create sequence a start 1 minvalue 5;
-- check
create sequence a start 10 maxvalue 5;
-- check
create sequence a start 1 start 2;
-- check
create sequence a cycle no cycle;
-- check
create sequence a nothing;
-- check
select nextval();
-- check
select nextval('s', 1);
-- check
select nextval(v) from t;
-- check
create table u (x int default nextval('nothing'));
-- check
create sequence small maxvalue 9;
-- check
create sequence a start 99999999999999999999;
