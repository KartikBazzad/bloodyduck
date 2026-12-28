create table t(a bigint, b bigint);
insert into t values (1,10),(2,20),(2,5),(4,null),(null,7),(null,8);
-- end setup
-- check
select sum(b) over (order by a rows between -1 preceding and current row) from t;
-- check
select sum(b) over (order by a rows between current row and 1 preceding) from t;
-- check
select sum(b) over (order by a rows 1 following) from t;
-- check
select sum(b) over (order by a rows between unbounded following and current row) from t;
-- check
select sum(b) over (order by a rows between unbounded preceding and unbounded preceding) from t;
-- check
select sum(b) over (order by a rows between 1 following and 1 preceding) from t;
-- check
select sum(b) over (order by a rows between null preceding and current row) from t;
-- check
select sum(b) over (order by a rows a preceding) from t;
-- check
select sum(b) over (order by a range between -1 preceding and current row) from t;
-- check
select sum(b) over (order by a range between null preceding and current row) from t;
-- check
select sum(b) over (range between 1 preceding and current row) from t;
-- check
select sum(b) over (order by a, b range between 1 preceding and current row) from t;
-- check
select sum(b) over (order by 'x' || a range 1 preceding) from t;
-- check
select sum(b) over (order by b = 1 range 1 preceding) from t;
-- check
select sum(b) over (order by a groups between -1 preceding and current row) from t;
-- check
select count(*) over (order by a range interval 1 day preceding) from t;
-- check
select ntile(0) over () from t;
-- check
select nth_value(b) over () from t;
-- check
select first_value(b, 2) over () from t;
-- check
select lag(b, 1, 'x') over (order by a) from t;
-- check
select lag(b, 1, b, 2) over (order by a) from t;
-- check
select sum(b) over nope from t;
-- check
select sum(row_number() over ()) over () from t;
-- check
select nosuch(b) over () from t;
-- check
select sum(b) over (w partition by b) from t window w as (partition by a);
-- check
select sum(b) over (w order by b) from t window w as (order by a);
-- check
select sum(b) over (w) from t window w as (order by a rows 1 preceding);
-- check
select a from t window w as (order by a), W as (order by b);
-- check
select a, b from t qualify b > 5;
-- check
select a from t where row_number() over () = 1;
-- check
select a, count(*) from t group by a having row_number() over () = 1;
-- check
select sum(b) over w from (select a, b, sum(b) over w from t) q window w as (order by a);
