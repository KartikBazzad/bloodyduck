create table x(a bigint);
-- end setup
-- check
with recursive t(n) as (select n from t) select * from t;
-- check
with recursive t(n) as (select 1 intersect select n from t) select * from t;
-- check
with recursive t(n) as (select n from t union all select 1) select * from t;
-- check
with t(n) as (select 1 union all select n + 1 from t where n < 3) select * from t;
-- check
with recursive t(n) as (select 1 union all select n + 1 from t where n < 3 order by 1 limit 2) select * from t;
-- check
with recursive t(n) as (select 1 union all select 2, 3 from t) select * from t;
-- check
with recursive t(n) as (select 1 union all select 'x' from t where n = 1) select * from t;
-- check
with recursive t(n) as (select 1 union all select n + 1 from t where n < 3 union all select 10 from t where n = 1) select * from t;
-- check
with recursive t(n) as (select 1::bigint union all select n * 9000000 from t) select * from t;
