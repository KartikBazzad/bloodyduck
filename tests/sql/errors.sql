create table t (a bigint, b varchar not null);
insert into t values (1, 'x');
-- end setup
-- check
select nope from t; -- fails
select * from nope; -- fails
select a, b, count(*) from t group by a; -- fails
select sum(b) from t; -- fails
insert into t values (1); -- fails
insert into t values (2, null); -- fails
select 9223372036854775807 + a from t; -- fails
select 9223372036854775807 * 2 from t; -- fails
select cast('abc' as bigint); -- fails
select cast('2024-02-30' as date); -- fails
select a from t where; -- fails
selec 1; -- fails
select 'unclosed; -- fails
create table t (a bigint); -- fails
select a from t t1 join t t2 on t1.a = t2.a; -- fails
select a from t where sum(a) > 1; -- fails
drop table nope; -- fails
select (select a from t union all select 2); -- fails
select nofunc(1); -- fails
select a + b from t where b > 1; -- fails
