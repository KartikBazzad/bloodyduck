create table g as select range id, case when range % 11 = 4 then null else range % 5 end p, case when range % 7 = 2 then null else range * 31 % 23 end k, case when range % 5 = 3 then null when range = 41 then 'nan'::double else (range * 17 % 40) / 4.0 end::double f,
  case when range % 9 <> 1 then ((range * 77 % 400) / 8.0)::decimal(9,3) end m, date '2024-01-31' + (range * 11 % 90)::int d, cast('2024-01-31 10:00:' || (10 + range * 7 % 50) || '.25' as timestamp) t, case when range % 6 <> 5 then 'name' || (range * 7 % 13) end s, range % 3 = 0 o from range(90);
create table e as select * from g where id > 1000;
create table big as select range i, (range * 7919) % 30011 g, (range * 104729) % 7 h, ((range * 31) % 977) / 4.0 f, 'k' || (range % 1009) s from range(300000);
-- end setup
-- check
select id, string_agg(s, '-') over w, median(k) over w, median(m) over w, median(d) over w, quantile_cont(f, 0.3) over w, quantile_disc(s, 0.7) over w from g window w as (order by id rows between 5 preceding and 2 following) order by id;
-- check
select id, quantile_cont(m, -0.25) over w, product(f / 5) over w, arg_min(s, k) over w, arg_max(id, m) over w, arg_max(k, s) over w, bool_and(id > 9) over w from g window w as (order by id rows between 5 preceding and 2 following) order by id;
-- check
select id, bool_or(k > 20) over w, count_if(o) over w, median(t) over w, median(o) over w from g window w as (order by id rows between 5 preceding and 2 following) order by id;
-- check
select id, string_agg(s, '-') over w, median(k) over w, median(m) over w, median(d) over w, quantile_cont(f, 0.3) over w, quantile_disc(s, 0.7) over w from g window w as (partition by p order by id) order by id;
-- check
select id, quantile_cont(m, -0.25) over w, product(f / 5) over w, arg_min(s, k) over w, arg_max(id, m) over w, arg_max(k, s) over w, bool_and(id > 9) over w from g window w as (partition by p order by id) order by id;
-- check
select id, bool_or(k > 20) over w, count_if(o) over w, median(t) over w, median(o) over w from g window w as (partition by p order by id) order by id;
-- check
select id, string_agg(s, '-') over w, median(k) over w, median(m) over w, median(d) over w, quantile_cont(f, 0.3) over w, quantile_disc(s, 0.7) over w from g window w as (order by id rows between 3 following and 9 following) order by id;
-- check
select id, quantile_cont(m, -0.25) over w, product(f / 5) over w, arg_min(s, k) over w, arg_max(id, m) over w, arg_max(k, s) over w, bool_and(id > 9) over w from g window w as (order by id rows between 3 following and 9 following) order by id;
-- check
select id, bool_or(k > 20) over w, count_if(o) over w, median(t) over w, median(o) over w from g window w as (order by id rows between 3 following and 9 following) order by id;
-- check
select id, string_agg(s, '-') over w, median(k) over w, median(m) over w, median(d) over w, quantile_cont(f, 0.3) over w, quantile_disc(s, 0.7) over w from g window w as (partition by o order by id rows between current row and unbounded following) order by id;
-- check
select id, quantile_cont(m, -0.25) over w, product(f / 5) over w, arg_min(s, k) over w, arg_max(id, m) over w, arg_max(k, s) over w, bool_and(id > 9) over w from g window w as (partition by o order by id rows between current row and unbounded following) order by id;
-- check
select id, bool_or(k > 20) over w, count_if(o) over w, median(t) over w, median(o) over w from g window w as (partition by o order by id rows between current row and unbounded following) order by id;
-- check
select id, string_agg(s, '-') over w, median(k) over w, median(m) over w, median(d) over w, quantile_cont(f, 0.3) over w, quantile_disc(s, 0.7) over w from g window w as (order by id rows between abs(id - 40) % 20 preceding and id % 7 following) order by id;
-- check
select id, quantile_cont(m, -0.25) over w, product(f / 5) over w, arg_min(s, k) over w, arg_max(id, m) over w, arg_max(k, s) over w, bool_and(id > 9) over w from g window w as (order by id rows between abs(id - 40) % 20 preceding and id % 7 following) order by id;
-- check
select id, bool_or(k > 20) over w, count_if(o) over w, median(t) over w, median(o) over w from g window w as (order by id rows between abs(id - 40) % 20 preceding and id % 7 following) order by id;
-- check
select id, median(k) over w, median(m) over w, median(d) over w, quantile_cont(f, 0.3) over w, quantile_disc(s, 0.7) over w, quantile_cont(m, -0.25) over w from g window w as (partition by p) order by id;
-- check
select id, product(f / 5) over w, arg_min(s, k) over w, arg_max(id, m) over w, arg_max(k, s) over w, bool_and(id > 9) over w, bool_or(k > 20) over w from g window w as (partition by p) order by id;
-- check
select id, count_if(o) over w, median(t) over w, median(o) over w from g window w as (partition by p) order by id;
-- check
select id, mode(p) over (order by id rows between 4 preceding and 4 following) is null from g order by id;
-- check
select x, mode(x) over (order by i) from (values (1, 5), (2, null), (3, 7), (4, 7), (5, 5), (6, 5)) t(i, x) order by i;
-- check
select id, median(k) over (order by k range between 3 preceding and 2 following), string_agg(k, ',') over (order by k, id groups 2 preceding), arg_min(id, f) over (order by k, id) from g order by id;
-- check
select sum(a), sum(b), sum(c), sum(length(d)) from (select median(f) over (partition by h order by i rows 50 preceding) a, quantile_disc(f, 0.9) over (order by i rows between 1000 preceding and 200 following) b, product(1 + f / 10000) over (order by i rows 60 preceding) c, string_agg(s) over (order by i rows 3 preceding) d from big);
-- check
select median(x) over (), string_agg(x) over () from e, (select 1 x);
