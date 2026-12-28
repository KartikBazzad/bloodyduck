create table t (a bigint, b bigint, s varchar); insert into t values (1,2,'x'),(1,3,'y');
-- end setup
-- check
select * exclude (a, zz) from t;
select * exclude (a, b, s) from t;
select * replace (1 as zz) from t;
select * exclude (a;
select distinct on (3) a, b from t;
select a, a from t union by name select b from t;
select * from t limit 101%;
select * from t limit -1;
select * from t limit a;
select * from t limit 'x';
truncate nothing;
select now(1);
select random(1);
select columns(*) + columns(* exclude (a)) from t;
select a, b from t except by name select a, b from t;
