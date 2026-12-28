create table t (x double, y double, b varchar, d decimal(5,1)); insert into t values (1, 2, 'a', 1.5);
-- end setup
-- check
select corr(x) from t;
-- check
select corr(b, 1) from t;
-- check
select regr_slope(x, y, 1) from t;
-- check
select skewness(b) from t;
-- check
select bit_and(d) from t;
-- check
select bit_or(b) from t;
-- check
select bit_xor(true) from t;
-- check
select mad(b) from t;
-- check
select covar_pop(x, y) + x from t;
-- check
select corr(sum(x), y) from t;
