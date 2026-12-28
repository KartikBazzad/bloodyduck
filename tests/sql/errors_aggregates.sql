create table g as select range id, case when range % 11 = 4 then null else range % 5 end p, case when range % 7 = 2 then null else range * 31 % 23 end k, case when range % 5 = 3 then null when range = 41 then 'nan'::double else (range * 17 % 40) / 4.0 end::double f,
  case when range % 9 <> 1 then ((range * 77 % 400) / 8.0)::decimal(9,3) end m, date '2024-01-31' + (range * 11 % 90)::int d, cast('2024-01-31 10:00:' || (10 + range * 7 % 50) || '.25' as timestamp) t, case when range % 6 <> 5 then 'name' || (range * 7 % 13) end s, range % 3 = 0 o from range(90);
create table e as select * from g where id > 1000;
create table big as select range i, (range * 7919) % 30011 g, (range * 104729) % 7 h, ((range * 31) % 977) / 4.0 f, 'k' || (range % 1009) s from range(300000);
-- end setup
-- check
select string_agg(x, x) from (values ('a')) t(x);
-- check
select string_agg() from g;
-- check
select string_agg(*) from g;
-- check
select string_agg(s, ',', 'b') from g;
-- check
select string_agg(distinct s, ',' order by id) from g;
-- check
select string_agg(s, ',') within group (order by s) from g;
-- check
select median() from g;
-- check
select median(k, 0.5) from g;
-- check
select median(*) from g;
-- check
select quantile_cont(k, 1.5) from g;
-- check
select quantile_cont(k, -1.01) from g;
-- check
select quantile_cont(k, null) from g;
-- check
select quantile_cont(k) from g;
-- check
select quantile_cont(k, k) from g;
-- check
select quantile_cont(s, 0.5) from g;
-- check
select quantile_cont(o, 0.5) from g;
-- check
select percentile_cont(0.5) from g;
-- check
select percentile_cont(0.5) within group (order by s) from g;
-- check
select percentile_cont(0.5) within group (order by k, m) from g;
-- check
select arg_min(k) from g;
-- check
select arg_max() from g;
-- check
select bool_and(k) from g;
-- check
select bool_or(s) from g;
-- check
select every(o) from g;
-- check
select product(s) from g;
-- check
select product(o) from g;
-- check
select mode() from g;
-- check
select median(sum(k)) from g;
-- check
select string_agg(s, ',' order by sum(k)) from g;
-- check
select median(k) from g where median(k) > 1;
-- check
select abs(k order by k) from g;
-- check
select abs(distinct k) from g;
-- check
select abs(k) filter (where o) from g;
-- check
select string_agg(s, ',' order by id) from g group by nothing;
-- check
select first(k) filter (where o) over () from g;
-- check
select string_agg(s, ',' order by nope) from g;
-- check
select sum(k) filter (where k) over (order by s;
