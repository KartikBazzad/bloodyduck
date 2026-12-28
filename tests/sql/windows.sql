create table t(a bigint, b bigint);
insert into t values (1,10),(2,20),(2,5),(4,null),(null,7),(null,8);
create table g as select range id, range % 4 p, case when range % 7 = 2 then null else range * 31 % 23 end k, case when range % 5 = 3 then null else (range * 17 % 40) / 4.0 end::double f,
  ((range * 77 % 400) - 200)::decimal(9,2) / 8 e, ((range * 77 % 400) / 8.0)::decimal(9,3) m, date '2024-01-31' + (range * 11 % 90)::int d, 'name' || (range * 7 % 13) s, range % 3 = 0 o from range(60);
create table e as select * from t where a > 100;
-- end setup
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k, id rows between 2 preceding and current row) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first, id rows between 2 preceding and current row) order by id;
-- check
select id, first_value(k) over w, last_value(s) over w, nth_value(f, 2) over w, nth_value(id, p) over w, first(m) over w, last(d) over w, any_value(k) over w from g window w as (partition by p order by k, id rows between 2 preceding and current row) order by id;
-- check
select id, sum(f) over w, max(s) over w, min(id) over w from g window w as (order by id rows between 2 preceding and current row) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k, id rows between 1 preceding and 1 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first, id rows between 1 preceding and 1 following) order by id;
-- check
select id, first_value(k) over w, last_value(s) over w, nth_value(f, 2) over w, nth_value(id, p) over w, first(m) over w, last(d) over w, any_value(k) over w from g window w as (partition by p order by k, id rows between 1 preceding and 1 following) order by id;
-- check
select id, sum(f) over w, max(s) over w, min(id) over w from g window w as (order by id rows between 1 preceding and 1 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k, id rows between 3 preceding and 2 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first, id rows between 3 preceding and 2 preceding) order by id;
-- check
select id, first_value(k) over w, last_value(s) over w, nth_value(f, 2) over w, nth_value(id, p) over w, first(m) over w, last(d) over w, any_value(k) over w from g window w as (partition by p order by k, id rows between 3 preceding and 2 preceding) order by id;
-- check
select id, sum(f) over w, max(s) over w, min(id) over w from g window w as (order by id rows between 3 preceding and 2 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k, id rows between 2 following and 4 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first, id rows between 2 following and 4 following) order by id;
-- check
select id, first_value(k) over w, last_value(s) over w, nth_value(f, 2) over w, nth_value(id, p) over w, first(m) over w, last(d) over w, any_value(k) over w from g window w as (partition by p order by k, id rows between 2 following and 4 following) order by id;
-- check
select id, sum(f) over w, max(s) over w, min(id) over w from g window w as (order by id rows between 2 following and 4 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k, id rows between current row and unbounded following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first, id rows between current row and unbounded following) order by id;
-- check
select id, first_value(k) over w, last_value(s) over w, nth_value(f, 2) over w, nth_value(id, p) over w, first(m) over w, last(d) over w, any_value(k) over w from g window w as (partition by p order by k, id rows between current row and unbounded following) order by id;
-- check
select id, sum(f) over w, max(s) over w, min(id) over w from g window w as (order by id rows between current row and unbounded following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k, id rows 2 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first, id rows 2 preceding) order by id;
-- check
select id, first_value(k) over w, last_value(s) over w, nth_value(f, 2) over w, nth_value(id, p) over w, first(m) over w, last(d) over w, any_value(k) over w from g window w as (partition by p order by k, id rows 2 preceding) order by id;
-- check
select id, sum(f) over w, max(s) over w, min(id) over w from g window w as (order by id rows 2 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k, id rows between unbounded preceding and 1 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first, id rows between unbounded preceding and 1 preceding) order by id;
-- check
select id, first_value(k) over w, last_value(s) over w, nth_value(f, 2) over w, nth_value(id, p) over w, first(m) over w, last(d) over w, any_value(k) over w from g window w as (partition by p order by k, id rows between unbounded preceding and 1 preceding) order by id;
-- check
select id, sum(f) over w, max(s) over w, min(id) over w from g window w as (order by id rows between unbounded preceding and 1 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k, id rows between unbounded preceding and unbounded following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first, id rows between unbounded preceding and unbounded following) order by id;
-- check
select id, first_value(k) over w, last_value(s) over w, nth_value(f, 2) over w, nth_value(id, p) over w, first(m) over w, last(d) over w, any_value(k) over w from g window w as (partition by p order by k, id rows between unbounded preceding and unbounded following) order by id;
-- check
select id, sum(f) over w, max(s) over w, min(id) over w from g window w as (order by id rows between unbounded preceding and unbounded following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k, id rows between 100 preceding and 100 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first, id rows between 100 preceding and 100 following) order by id;
-- check
select id, first_value(k) over w, last_value(s) over w, nth_value(f, 2) over w, nth_value(id, p) over w, first(m) over w, last(d) over w, any_value(k) over w from g window w as (partition by p order by k, id rows between 100 preceding and 100 following) order by id;
-- check
select id, sum(f) over w, max(s) over w, min(id) over w from g window w as (order by id rows between 100 preceding and 100 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k, id rows between 2 following and 1 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first, id rows between 2 following and 1 following) order by id;
-- check
select id, first_value(k) over w, last_value(s) over w, nth_value(f, 2) over w, nth_value(id, p) over w, first(m) over w, last(d) over w, any_value(k) over w from g window w as (partition by p order by k, id rows between 2 following and 1 following) order by id;
-- check
select id, sum(f) over w, max(s) over w, min(id) over w from g window w as (order by id rows between 2 following and 1 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k, id rows between 1 preceding and 2 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first, id rows between 1 preceding and 2 preceding) order by id;
-- check
select id, first_value(k) over w, last_value(s) over w, nth_value(f, 2) over w, nth_value(id, p) over w, first(m) over w, last(d) over w, any_value(k) over w from g window w as (partition by p order by k, id rows between 1 preceding and 2 preceding) order by id;
-- check
select id, sum(f) over w, max(s) over w, min(id) over w from g window w as (order by id rows between 1 preceding and 2 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k groups between 1 preceding and current row) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first groups between 1 preceding and current row) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k groups 2 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first groups 2 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k groups between 1 following and 2 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first groups between 1 following and 2 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k groups between 2 preceding and 1 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first groups between 2 preceding and 1 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k groups between current row and 1 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first groups between current row and 1 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k groups between 9 preceding and 9 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first groups between 9 preceding and 9 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k range between 2 preceding and current row) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first range between 2 preceding and current row) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k range between 1 preceding and 3 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first range between 1 preceding and 3 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k range between 5 preceding and 2 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first range between 5 preceding and 2 preceding) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k range between 2 following and unbounded following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first range between 2 following and unbounded following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k range between unbounded preceding and 1 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first range between unbounded preceding and 1 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k range between current row and current row) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first range between current row and current row) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k range between unbounded preceding and current row) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first range between unbounded preceding and current row) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k range between current row and unbounded following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first range between current row and unbounded following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k, id rows between p preceding and p following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first, id rows between p preceding and p following) order by id;
-- check
select id, first_value(k) over w, last_value(s) over w, nth_value(f, 2) over w, nth_value(id, p) over w, first(m) over w, last(d) over w, any_value(k) over w from g window w as (partition by p order by k, id rows between p preceding and p following) order by id;
-- check
select id, sum(f) over w, max(s) over w, min(id) over w from g window w as (order by id rows between p preceding and p following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k, id rows between 1.5 preceding and current row) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first, id rows between 1.5 preceding and current row) order by id;
-- check
select id, first_value(k) over w, last_value(s) over w, nth_value(f, 2) over w, nth_value(id, p) over w, first(m) over w, last(d) over w, any_value(k) over w from g window w as (partition by p order by k, id rows between 1.5 preceding and current row) order by id;
-- check
select id, sum(f) over w, max(s) over w, min(id) over w from g window w as (order by id rows between 1.5 preceding and current row) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k range between p preceding and p + 1 following) order by id;
-- check
select id, count(*) over w, count(k) over w, sum(k) over w, sum(m) over w, avg(f) over w, avg(k) over w, avg(m) over w, min(f) over w, max(k) over w, min(s) over w, max(m) over w, max(d) over w, stddev(f) over w, var_pop(k) over w from g window w as (partition by p order by k desc nulls first range between p preceding and p + 1 following) order by id;
-- check
select id, percent_rank() over (partition by p order by k), cume_dist() over (partition by p order by k), ntile(4) over (partition by p order by id), ntile(100) over (order by id), ntile(7) over (order by id), ntile(p + 1) over (partition by p order by id) from g order by id;
-- check
select cume_dist() over (), percent_rank() over (), rank() over (), dense_rank() over () from g limit 3;
-- check
select a, ntile(null) over (order by b) from t order by a, b;
-- check
select id, lag(k, 1, 0) over (partition by p order by id), lead(k, 2, -1) over (partition by p order by id), lag(f, 1, 7) over (order by id), lead(s, 3, 'none') over (order by id), lag(k, p) over (order by id), lead(k, p, id) over (order by id), lag(k, null, 5) over (order by id), lag(k, -2) over (order by id), lag(m, 1, 0) over (order by id), lag(k, 1, 1.5) over (order by id), lag(k, 0) over (order by id) from g order by id;
-- check
select id, count(*) over (order by m range between 0.25 preceding and 0.255 following), sum(m) over (order by m range between 1 preceding and 0.5 following), count(*) over (order by f range between 0.5 preceding and 1 following), count(*) over (order by f desc range between 0.5 preceding and 1 following) from g order by id;
-- check
select id, count(*) over (order by d range between 3 preceding and current row), count(*) over (order by d range between interval 3 day preceding and interval 1 day following), count(*) over (order by d range between interval 1 month preceding and current row), count(*) over (order by d desc range between interval 1 week preceding and current row), sum(k) over (partition by o order by d::timestamp range between interval 36 hour preceding and interval 1 hour following) from g order by id;
-- check
select a, sum(b) over (order by a, b range between current row and unbounded following), sum(b) over (groups between 1 preceding and current row), count(*) over (range between current row and unbounded following) from t order by a, b;
-- check
select a, count(*) over (order by a nulls first range between 1 following and unbounded following), count(*) over (order by a range between unbounded preceding and 1 preceding) from t order by a, b;
-- check
select x, count(*) over (order by x range between 1 preceding and 1 following), sum(x) over (order by x rows between 1 preceding and 1 following), max(x) over (order by x rows 1 preceding), count(*) over (order by x desc range 1 preceding) from (values ('nan'::double),(1.0),('inf'::double),(null),('-inf'::double),(1.5)) v(x) order by x;
-- check
select a, sum(b) filter (where a > 1) over (order by a, b rows 1 preceding) from t order by a, b;
-- check
select a, sum(b) over w c, count(*) over (w rows 1 preceding) d, count(*) over (w) e from t window w as (order by a, b) order by a, b;
-- check
select a, sum(b) over v c, row_number() over V from t window w as (partition by a), v as (w order by b) order by a, b;
-- check
select a, b from t qualify row_number() over (partition by a order by b) = 1 order by a;
-- check
select a, row_number() over (partition by a order by b) r from t where b > 5 qualify r = 1 order by a;
-- check
select a, a * 2 as z from t qualify row_number() over (order by z desc nulls last) = 1;
-- check
select a, sum(b) x from t group by a qualify row_number() over (order by sum(b) desc nulls last) <= 2 order by a;
-- check
select a, row_number() over w r from t window w as (order by a, b) qualify r > 2 and a is null order by r desc limit 2;
-- check
select distinct a from t qualify count(*) over (partition by a) = 2 order by a;
-- check
select p, count(*) from (select * from g qualify k > avg(k) over (partition by p)) q group by p order by p;
-- check
with q as (select * from g qualify rank() over (partition by p order by f desc nulls last, id) <= 2) select x.p, x.id, y.id from q x join q y on x.p = y.p order by 1, 2, 3;
-- check
select * from (select id, p, sum(k) over (partition by p order by id rows 3 preceding) s from g) q where p = 2 order by id;
-- check
select * from (select id, p, sum(k) over (partition by p order by id rows 3 preceding) s, count(*) over (partition by o) n from g) q where p = 2 and id > 20 order by id;
-- check
select id, sum(k) over (partition by p, o order by id rows 1 preceding) x, sum(k) over (partition by o, p order by id, k) y, max(s) over (partition by p) z, count(*) over (order by s, id desc) w, first_value(id) over (partition by s order by f nulls first, id) v from g order by id;
-- check
select id, rank() over (order by s, d desc), rank() over (partition by s order by o desc, d), dense_rank() over (order by e, s), row_number() over (order by d desc, s desc, id) from g order by id;
-- check
select sum(b) over (order by a rows 1 preceding), row_number() over () from e;
-- check
select sum(b) over (order by a rows -1 preceding) from e;
-- check
select a from t where a in (select k from g qualify row_number() over (order by k, id) < 9) order by a, b;
-- check
select id, sum(sum(k)) over (order by id rows between 1 preceding and 1 following) from g group by id order by id limit 9;
-- check
select min(o) over (order by id rows 1 preceding), max(o) over (order by id rows 1 preceding), min(d) over (partition by s order by id rows 2 preceding) from g order by id;
-- check
select id, lead(id) over (order by id desc) - lag(id) over (order by id) from g order by 2 nulls first, 1 limit 5;
