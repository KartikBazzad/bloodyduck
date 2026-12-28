create table g as select range id, case when range % 11 = 4 then null else range % 5 end p, case when range % 7 = 2 then null else range * 31 % 23 end k, case when range % 5 = 3 then null when range = 41 then 'nan'::double else (range * 17 % 40) / 4.0 end::double f,
  case when range % 9 <> 1 then ((range * 77 % 400) / 8.0)::decimal(9,3) end m, date '2024-01-31' + (range * 11 % 90)::int d, cast('2024-01-31 10:00:' || (10 + range * 7 % 50) || '.25' as timestamp) t, case when range % 6 <> 5 then 'name' || (range * 7 % 13) end s, range % 3 = 0 o from range(90);
create table e as select * from g where id > 1000;
create table big as select range i, (range * 7919) % 30011 g, (range * 104729) % 7 h, ((range * 31) % 977) / 4.0 f, 'k' || (range % 1009) s from range(300000);
-- end setup
-- check
select p, string_agg(s, ',' order by id), string_agg(k, ', ' order by k desc, id), group_concat(m, '' order by m nulls first, id desc), listagg(o order by id), string_agg(d, '|' order by d), string_agg(distinct s, ',' order by s) from g group by p order by p;
-- check
select string_agg(s, ',' order by id), string_agg(k, ', ' order by k desc, id), group_concat(m, '' order by m nulls first, id desc), listagg(o order by id), string_agg(d, '|' order by d), string_agg(distinct s, ',' order by s) from g;
-- check
select string_agg(s, ',' order by id), string_agg(k, ', ' order by k desc, id), group_concat(m, '' order by m nulls first, id desc), listagg(o order by id), string_agg(d, '|' order by d), string_agg(distinct s, ',' order by s) from e;
-- check
select p, string_agg(s, ',' order by id), string_agg(k, ', ' order by k desc, id), group_concat(m, '' order by m nulls first, id desc), listagg(o order by id), string_agg(d, '|' order by d), string_agg(distinct s, ',' order by s) from e group by p;
-- check
select p, string_agg(distinct s, ',' order by s desc), string_agg(s, ',' order by id) filter (where o), string_agg(upper(s), '--' order by length(s), id), median(k), median(f), median(m) from g group by p order by p;
-- check
select string_agg(distinct s, ',' order by s desc), string_agg(s, ',' order by id) filter (where o), string_agg(upper(s), '--' order by length(s), id), median(k), median(f), median(m) from g;
-- check
select string_agg(distinct s, ',' order by s desc), string_agg(s, ',' order by id) filter (where o), string_agg(upper(s), '--' order by length(s), id), median(k), median(f), median(m) from e;
-- check
select p, string_agg(distinct s, ',' order by s desc), string_agg(s, ',' order by id) filter (where o), string_agg(upper(s), '--' order by length(s), id), median(k), median(f), median(m) from e group by p;
-- check
select p, median(d), median(t), median(s), median(o), median(distinct k), quantile_cont(f, 0.3) from g group by p order by p;
-- check
select median(d), median(t), median(s), median(o), median(distinct k), quantile_cont(f, 0.3) from g;
-- check
select median(d), median(t), median(s), median(o), median(distinct k), quantile_cont(f, 0.3) from e;
-- check
select p, median(d), median(t), median(s), median(o), median(distinct k), quantile_cont(f, 0.3) from e group by p;
-- check
select p, quantile_cont(k, 0.77), quantile_cont(m, 0.111), quantile_cont(m, -0.2), quantile_cont(d, 0.9), quantile_cont(t, 0.35), quantile_disc(k, 0.3) from g group by p order by p;
-- check
select quantile_cont(k, 0.77), quantile_cont(m, 0.111), quantile_cont(m, -0.2), quantile_cont(d, 0.9), quantile_cont(t, 0.35), quantile_disc(k, 0.3) from g;
-- check
select quantile_cont(k, 0.77), quantile_cont(m, 0.111), quantile_cont(m, -0.2), quantile_cont(d, 0.9), quantile_cont(t, 0.35), quantile_disc(k, 0.3) from e;
-- check
select p, quantile_cont(k, 0.77), quantile_cont(m, 0.111), quantile_cont(m, -0.2), quantile_cont(d, 0.9), quantile_cont(t, 0.35), quantile_disc(k, 0.3) from e group by p;
-- check
select p, quantile_disc(s, 0.6), quantile_disc(m, -0.4), quantile(f, 0), quantile_disc(f, 1), quantile_disc(d, 0.5), percentile_cont(0.25) within group (order by m) from g group by p order by p;
-- check
select quantile_disc(s, 0.6), quantile_disc(m, -0.4), quantile(f, 0), quantile_disc(f, 1), quantile_disc(d, 0.5), percentile_cont(0.25) within group (order by m) from g;
-- check
select quantile_disc(s, 0.6), quantile_disc(m, -0.4), quantile(f, 0), quantile_disc(f, 1), quantile_disc(d, 0.5), percentile_cont(0.25) within group (order by m) from e;
-- check
select p, quantile_disc(s, 0.6), quantile_disc(m, -0.4), quantile(f, 0), quantile_disc(f, 1), quantile_disc(d, 0.5), percentile_cont(0.25) within group (order by m) from e group by p;
-- check
select p, percentile_disc(0.25) within group (order by s desc), quantile_cont(k, 0.4) filter (where id > 30), mode(k order by k), mode(s order by s desc), mode() within group (order by m), mode(o order by o) filter (where id % 2 = 0) from g group by p order by p;
-- check
select percentile_disc(0.25) within group (order by s desc), quantile_cont(k, 0.4) filter (where id > 30), mode(k order by k), mode(s order by s desc), mode() within group (order by m), mode(o order by o) filter (where id % 2 = 0) from g;
-- check
select percentile_disc(0.25) within group (order by s desc), quantile_cont(k, 0.4) filter (where id > 30), mode(k order by k), mode(s order by s desc), mode() within group (order by m), mode(o order by o) filter (where id % 2 = 0) from e;
-- check
select p, percentile_disc(0.25) within group (order by s desc), quantile_cont(k, 0.4) filter (where id > 30), mode(k order by k), mode(s order by s desc), mode() within group (order by m), mode(o order by o) filter (where id % 2 = 0) from e group by p;
-- check
select p, arg_min(id, k), arg_max(id, k), min_by(s, m), max_by(s, f), arg_max(f, s), argmin(d, d) from g group by p order by p;
-- check
select arg_min(id, k), arg_max(id, k), min_by(s, m), max_by(s, f), arg_max(f, s), argmin(d, d) from g;
-- check
select arg_min(id, k), arg_max(id, k), min_by(s, m), max_by(s, f), arg_max(f, s), argmin(d, d) from e;
-- check
select p, arg_min(id, k), arg_max(id, k), min_by(s, m), max_by(s, f), arg_max(f, s), argmin(d, d) from e group by p;
-- check
select p, argmax(o, t), arg_max(id, k) filter (where o), first(s order by id), last(s order by id), any_value(s order by id), arbitrary(k order by m desc, id) from g group by p order by p;
-- check
select argmax(o, t), arg_max(id, k) filter (where o), first(s order by id), last(s order by id), any_value(s order by id), arbitrary(k order by m desc, id) from g;
-- check
select argmax(o, t), arg_max(id, k) filter (where o), first(s order by id), last(s order by id), any_value(s order by id), arbitrary(k order by m desc, id) from e;
-- check
select p, argmax(o, t), arg_max(id, k) filter (where o), first(s order by id), last(s order by id), any_value(s order by id), arbitrary(k order by m desc, id) from e group by p;
-- check
select p, last(m order by m, id), first(k order by id) filter (where not o), any_value(k order by id desc), bool_and(o), bool_or(o), bool_and(k > 3) from g group by p order by p;
-- check
select last(m order by m, id), first(k order by id) filter (where not o), any_value(k order by id desc), bool_and(o), bool_or(o), bool_and(k > 3) from g;
-- check
select last(m order by m, id), first(k order by id) filter (where not o), any_value(k order by id desc), bool_and(o), bool_or(o), bool_and(k > 3) from e;
-- check
select p, last(m order by m, id), first(k order by id) filter (where not o), any_value(k order by id desc), bool_and(o), bool_or(o), bool_and(k > 3) from e group by p;
-- check
select p, bool_or(k > 20) filter (where o), product(k + 1), product(f / 10), product(m) filter (where id < 20), product(distinct k), count_if(o) from g group by p order by p;
-- check
select bool_or(k > 20) filter (where o), product(k + 1), product(f / 10), product(m) filter (where id < 20), product(distinct k), count_if(o) from g;
-- check
select bool_or(k > 20) filter (where o), product(k + 1), product(f / 10), product(m) filter (where id < 20), product(distinct k), count_if(o) from e;
-- check
select p, bool_or(k > 20) filter (where o), product(k + 1), product(f / 10), product(m) filter (where id < 20), product(distinct k), count_if(o) from e group by p;
-- check
select p, countif(k > 3), count(*) filter (where k > 3), sum(k order by id) from g group by p order by p;
-- check
select countif(k > 3), count(*) filter (where k > 3), sum(k order by id) from g;
-- check
select countif(k > 3), count(*) filter (where k > 3), sum(k order by id) from e;
-- check
select p, countif(k > 3), count(*) filter (where k > 3), sum(k order by id) from e group by p;
-- check
select median(k), quantile_disc(k, 0.5), median(distinct k), quantile_cont(k, 0.9), sum(k), avg(k), string_agg(k order by id) from g group by k % 4 order by 1, 2, 3, 4, 5;
-- check
select p, median(k) x from g group by p having median(k) > 5 order by x desc, p;
-- check
select median(x), string_agg(x, ',' order by x) from (select p, count(*) x from g group by p);
-- check
select g.p, string_agg(h.s, ',' order by h.id) from g left join g h on g.id = h.id + 80 group by g.p order by 1;
-- check
select id, (select string_agg(h.s, ',' order by h.id) from g h where h.p = g.id) from g where id < 9 order by id;
-- check
select first(x), last(x), any_value(x), arbitrary(x) from (values (null), ('b'), ('a'), (null)) t(x);
-- check
select first(x) filter (where x > 1), last(x) filter (where x < 3) from (values (1), (2), (3)) t(x);
-- check
select string_agg('', ',') from range(3);
-- check
select median(x) from (values (9223372036854775807), (-9223372036854775807), (9223372036854775806)) t(x);
-- check
select median(x), quantile_cont(x, 0.1), max(x) from (values ('inf'::double), ('-inf'), (1), ('nan')) t(x);
-- check
select median(x) from (values (99999999999999.9999::decimal(18,4)), (-99999999999999.9999), (1), (2)) t(x);
-- check
select median(x), quantile_disc(x, 0.5) from (values (-0.0::double), (0.0), (0.0)) t(x);
-- check
select product(x) from (values (1e200::double), (1e200)) t(x);
-- check
select string_agg(x, '🦆' order by x) from (values ('é'), ('日本'), ('')) t(x);
-- check
select count(*), sum(a), sum(b), sum(length(c)), sum(d), sum(e), sum(length(w)) from (select g, median(f) a, quantile_disc(i, 0.3) b, string_agg(s, ',') c, arg_max(i, f) d, first(i order by i) e, string_agg(distinct s, '' order by s) w from big group by g);
-- check
select h, median(f), quantile_disc(i, 0.3), quantile_cont(f, 0.77), length(string_agg(s, ',' order by i desc)), arg_min(s, i), last(i order by i), median(distinct f), mode(i // 50000 order by i // 50000) from big group by h order by h;
-- check
select g, string_agg(s, ',' order by i), last(f order by i) from big group by g order by g limit 50;
-- check
select count_if(x) from (values (null::boolean), (null)) t(x);
-- check
select count_if(x), count_if(x) filter (where x), count_if(not x) filter (where x) from (values (null), (false), (true)) t(x);
