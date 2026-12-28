-- Statistics aggregates.
create table t (g bigint, x double, y double, i bigint, b varchar); insert into t values (1,1,2,12,'a'),(1,2,4.5,10,'b'),(1,3,5,9,'a'),(1,4,null,7,null),(2,5,5,null,'z'),(2,null,3,-1,'z'),(1,9,1,3,'c'),(3,null,null,null,null),(4,2,2,2,'q'),(4,2,3,2,'q'),(4,2,4,2,'q'),(4,2,4,2,'q'),(5,1,7,1,'x'),(5,3,8,-9,'y');
create table n as select range as id, range % 13 as g, (range * 7919) % 1009 as v, (range * 104729) % 997 / 3.0::double as w, ((range * 31) % 1000)::decimal(9,2) / 4 as d from range(100000);
-- end setup
-- check
select g, corr(y, x), covar_pop(y, x), covar_samp(y, x) from t group by g order by g;
-- check
select g, regr_avgx(y, x), regr_avgy(y, x), regr_count(y, x), regr_sxx(y, x), regr_sxy(y, x), regr_syy(y, x) from t group by g order by g;
-- check
select g, regr_intercept(y, x), regr_r2(y, x), regr_slope(y, x) from t group by g order by g;
-- check
select g, skewness(x), kurtosis(x), kurtosis_pop(x), sem(x) from t group by g order by g;
-- check
select g, bit_and(i), bit_or(i), bit_xor(i), bit_xor(distinct i) from t group by g order by g;
-- check
select g, entropy(b), entropy(i), mad(x), mad(i), mad(distinct i), approx_count_distinct(b), approx_count_distinct(x) from t group by g order by g;
-- check
select g, fsum(x), kahan_sum(x), sumkahan(x), favg(x), geomean(i + 20) from t group by g order by g;
-- check
select corr(y, x), covar_samp(y, x), regr_r2(y, x), skewness(y), kurtosis(y), sem(y), bit_xor(i), entropy(b), mad(y) from t;
-- check
select corr(y, x), covar_pop(y, x), skewness(x), bit_or(i), entropy(b), mad(x), approx_count_distinct(b), regr_count(y, x) from t where x > 100;
-- check
select g, corr(w, v), covar_samp(w, v), regr_slope(w, v), regr_intercept(w, v), regr_r2(w, v), regr_syy(w, v) from n group by g order by g;
-- check
select corr(w, v), covar_pop(d, v), regr_slope(w, d), skewness(w), kurtosis(w), skewness(d), mad(v), mad(w), mad(d), entropy(v), entropy(g), bit_xor(v), bit_or(v), bit_and(v + 1024) from n;
-- check
select g, skewness(w), kurtosis(v), kurtosis_pop(d), entropy(v), mad(w), mad(d), sem(v) from n group by g order by g;
-- check
select abs(approx_count_distinct(id) - 100000) < 8000 as near_all, abs(approx_count_distinct(v) - 1009) < 80 as near_v, approx_count_distinct(g) from n;
-- check
select g, regr_count(y, x) filter (where x > 1), corr(y, x) filter (where i > 5), sem(x) filter (where x > 1), bit_or(i) filter (where i > 9), covar_pop(y, x) filter (where b <> 'a'), entropy(b) filter (where x < 4), mad(x) filter (where x > 1) from t group by g order by g;
-- check
select id, corr(w, v) over (order by id rows between 5 preceding and current row) from n where id < 60 order by id;
-- check
select id, covar_pop(w, v) over (partition by g order by id), regr_slope(w, v) over (partition by g order by id rows between 40 preceding and 3 following) from n where id < 2000 and v % 7 <> 1 order by id;
-- check
select sum(c), count(c) from (select covar_pop(w, v) over (order by id rows between 1000 preceding and 500 preceding) as c from n);
-- check
select id, bit_and(v) over (order by id rows between 2 preceding and current row), bit_or(v) over (order by id rows between 2 preceding and 1 following), bit_xor(v) over (order by id) from n where id < 100 order by id;
-- check
select g, i, bit_or(i) over (partition by g order by i desc rows between 1 following and 3 following) from t order by g, i;
-- check
select x, skewness(x) over (order by x), sem(x) over (order by x), regr_count(y, x) over (order by x) from t where x is not null order by x;
-- check
select g from t group by g having corr(y, x) < 0 order by g;
-- check
select g, corr(y, x) * 2 + 1 as c from t group by g order by c, g;
-- check
select typeof(a), typeof(b), typeof(c), typeof(d), typeof(e) from (select bit_and(i) as a, corr(y, x) as b, entropy(b) as c, mad(i) as d, approx_count_distinct(b) as e from t);
-- check
select corr(1, 1), corr(null, null), regr_slope(1, 1), covar_samp(1, 1), skewness(1), kurtosis(1), entropy(null), sem(1), sem(null), bit_and(null), approx_count_distinct(null), mad(null);
