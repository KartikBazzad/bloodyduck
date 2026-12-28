create table t (a bigint, b varchar, y bigint, x bigint); insert into t values (1,'p',2000,10),(1,'q',2001,20);
-- end setup
-- check
select a, grouping(b) from t group by a;
select grouping(a) from t;
select a, b from t group by rollup(a);
pivot t on nope using sum(x);
pivot t on y using nope(x);
unpivot t on a, b;
unpivot (select 1 as id, 2 as a, 3 as b) on (a, b), id;
pivot t;
unpivot t;
