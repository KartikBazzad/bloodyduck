create table l (k int, a decimal(38,2), b decimal(30,5), c decimal(38,0), d decimal(12,3), t varchar);
insert into l values
  (1, 123456789012345678901234567890123456.78, 1234567890123456789012345.12345, 99999999999999999999999999999999999999, 1.5, 'x'),
  (2, -123456789012345678901234567890123456.78, -0.00001, -99999999999999999999999999999999999999, -1.5, 'x'),
  (3, 0.01, 0, 9223372036854775807, 100, 'y'), (4, null, null, 9223372036854775808, null, 'y'),
  (5, 92233720368547758.07, 92233720368547.75807, -9223372036854775808, 0.125, null),
  (6, 92233720368547758.08, 92233720368547.75808, -9223372036854775809, 0.125, 'z'), (7, -92233720368547758.08, -92233720368547.75809, 18446744073709551616, 7, 'z');
create table many as select range i, ((range * 7919 % 10007 - 5000)::decimal(9,0) * 1234567890123456789012.5)::decimal(38,1) m, (range % 50)::decimal(38,0) * 10000000000000000000000 g, (range % 13)::decimal(20,2) s from range(30000);
-- end setup
-- check
from l order by k;
select k, a + b, a - 1, b * 2, -a, -c, c + 0.5::decimal(2,1) from l where k not in (1, 2) order by k;
select k, a / 7, b / 3, a::double, c::double from l order by k;
select k, a % 7, c % 1000, b % 0.3 from l order by k;
select k, abs(a), sign(b), round(a, 1), round(b, 2), floor(b), ceil(b), trunc(b), round(a, -5) from l where k > 2 order by k;
select k, a::decimal(38,1), b::decimal(30,2), b::decimal(38,8), d::decimal(38,30), c::varchar, a::varchar || '!' from l order by k;
select k, '123456789012345678901234567890.123456'::decimal(38,5), 1e25::double::decimal(38,3), '-1e30'::decimal(38,2), 9223372036854775807::decimal(38,10) from l where k = 1;
select c::bigint, d::decimal(38,3) = d from l where k in (3, 5) order by k;
select try_cast(c as bigint), try_cast(a as decimal(20,2)), try_cast(a::varchar as decimal(18,2)), try_cast('1' || '00000000000000000000' as decimal(38,20)) from l order by k;
select k from l where a > 92233720368547758.07 order by k;
select k from l where c in (9223372036854775808, 18446744073709551616, 5) order by k;
select k from l where c between -9223372036854775809 and 9223372036854775807 order by k;
select k from l where c > 100000000000000000000 or c < -100000000000000000000 order by k;
select k, coalesce(a, c), greatest(a, b), least(a, b, 5), nullif(a, 0.01), case when k % 2 = 0 then a else b end from l order by k;
select k, a = b, a < b, a is distinct from b, a in (b, 0.010001::decimal(30,6)) from l where k > 2 order by k;
select t, sum(a), sum(b), sum(d), min(a), max(b), min(c), max(c), count(distinct a), avg(d) from l where k > 2 group by t order by t nulls last;
select sum(a), avg(b), min(a), max(a), arg_max(k, a), arg_min(a, c), median(a), first(c order by k), last(a order by k) from l;
select quantile_disc(c, 0.5), quantile_cont(b, 0.25), stddev(b::double), sum(distinct a) from l;
select a, k from l order by a desc nulls last;
select c, k from l order by c limit 3;
select k, sum(a) over (order by k), max(c) over (order by k rows 1 preceding), lag(a) over (order by k), rank() over (order by c), first_value(b) over (partition by t order by k), avg(d) over (order by k) from l order by k;
select x.k, y.k from l x join l y on x.a = y.a and x.c = y.c order by 1;
select x.k, y.k from l x left join l y on x.a = -y.a order by 1, 2;
select x.k, count(*) from l x join l y on x.a < y.b and x.k > 2 group by x.k order by 1;
select k from l where a in (select -a from l) order by k;
select a from l intersect select -a from l order by 1;
select a from l union select b from l order by 1 nulls first;
select [a, b, null] v, {'c': c, 'l': [c]} s, list_sum([a, 1]), list_max([b, a]), list_sort([c, 0, -c]) from l where k > 4 order by k;
select list(a order by k), max({'a': a, 'k': k}), list_contains(list(c), 18446744073709551616) from l;
select k, to_json(a), to_json([c]), a::varchar::json::varchar from l order by k;
select count(*), sum(m), min(m), max(m), count(distinct m), count(distinct g) from many;
select g, count(*), sum(m), max(m), min(i) from many group by g order by g;
select s, sum(g), avg(s) from many group by s having sum(g) > 500000000000000000000000000 order by s;
select i, m from many order by m, i limit 5 offset 12000;
select count(*) from many x join many y on x.m = y.m and x.i < 500;
select count(*) from many where m > 100000000000000000000.5 and g < 30000000000000000000000;
select i, sum(m) over (partition by s order by i), min(m) over (partition by s order by i rows between 5 preceding and current row) from many where i < 200 order by i;
select 12345678901234567890.123456789 d, 0.0000000000000000000000000000000000001 e;
with recursive f(n, x) as (select 1, 1::decimal(38,0) union all select n + 1, (x * (n + 1)::decimal(3,0))::decimal(38,0) from f where n < 33) select n, x from f order by n;
