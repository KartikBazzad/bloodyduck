create table big as select range k, case when range % 2 = 0 then 9000000000000000000 else -9000000000000000000 end v, 4000000000 + range r from range(70000);
create table d as select range k, 900000000000000000 + range v, (90000000000000 + range)::decimal(18,2) p from range(70000);
-- end setup
-- check
select k % 2, sum(r * r) from big group by 1;
select max(v + v) from big where k = 0;
select max(v * 2) from big;
select max(2 * v) from big;
select max(v - 1000000000000000000) from big;
select k % 2, max(1000000000000000000 - v) from big group by 1;
select sum(v * v) from d;
select k % 4, sum(-9223372036854775807 - r) from big group by 1;
