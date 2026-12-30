create table v as select range id, case when range % 7 = 3 then null else (range * 37 % 41) - 20 end n, case when range % 9 = 4 then null when range = 50 then 'nan'::double when range = 51 then 'inf'::double when range = 52 then '-inf'::double else ((range * 29 % 83) - 41) / 8.0 end::double f,
  case when range % 8 = 5 then null else (((range * 53 % 97) - 48) / 16.0)::decimal(9,4) end m, case when range % 6 = 1 then null when range % 13 = 0 then '' else repeat(chr((97 + range % 5)::int), (range % 4)::int) || ' é-' || range || '-' || (range * 7 % 11) end s, case when range % 5 = 2 then null else (range % 9) - 4 end k,
  case when range % 10 = 6 then null else date '1967-11-29' + (range * 397)::int end d, case when range % 11 = 7 then null else make_timestamp(-262862750000 + (range * 7919 % 1000) * 3600000000 + range * 61000000) end t, range % 2 = 0 o from range(80);
create table none as select * from v where id < 0;
insert into v select 100 + range, case range when 0 then 9223372036854775807 when 1 then -9223372036854775807 else 0 end, case range when 0 then 1.7e308 when 1 then 5e-324 else -0.0::double end, 0, case range when 0 then ',' else '💡 ß' end, null, case range when 0 then date '0001-01-01' else date '9999-12-31' end, case range when 0 then timestamp '0001-01-01 00:00:00' else timestamp '9999-12-31 23:59:59.999999' end, null from range(3);
-- end setup
-- check
select id, sin(f), cos(f), tan(f), atan(f), sinh(k), cosh(k), tanh(f), asinh(f) from v where isfinite(f) order by id;
-- check
select id, asin(n / 25.0), acos(n / 25.0), atanh(n / 25.0), acosh(abs(n) + 1), atan2(f, k), atan2(n, m), cbrt(f), cbrt(n) from v where id < 100 order by id;
-- check
select id, degrees(f), radians(n), even(f), even(m), trunc(f), trunc(m), trunc(n), trunc(m, 2), trunc(f, 1), trunc(n, -1) from v where id < 100 order by id;
-- check
select id, trunc(f, k::int), trunc(m, 3) from v where id < 100 order by id;
-- check
select id, gamma(abs(k) + 0.5), lgamma(abs(n) + 1), factorial(abs(k)::int), exp(k) from v where id < 100 order by id;
-- check
select id, fmod(f, k), fmod(n, k), fmod(m, 0.3), fdiv(f, k), fdiv(n, k), mod(n, 5), divide(n, -3), n // 7 from v where id < 100 order by id;
-- check
select id, isnan(f), isinf(f), isfinite(f), signbit(f), nextafter(f, 0), nextafter(f, f + 1), nextafter(m, 10) from v order by id;
-- check
select id, bit_count(n), xor(n, k), n & k, n | k, ~n, n >> abs(k), abs(k) << 3, n & 255 | k from v order by id;
-- check
select id, gcd(n, k), lcm(n, k), gcd(id, 12), lcm(id, 12) from v where id < 100 order by id;
-- check
select id, k ^ 2, k ** 3, f ** 2, abs(m) ^ 0.5, 2 ^ k, -k ^ 2, k ** 2 * 3 from v where id < 100 order by id;
-- check
select id, log(2, abs(n) + 1), log(abs(n) + 1), log(abs(k) + 2, 10), log2(abs(k) + 1), ln(abs(k) + 1) from v where id < 100 order by id;
-- check
select sum(sin(f)), max(degrees(n)), min(even(m)), count(bit_count(n)), max(typeof(f)) from v where id < 50;
-- check
select sin(f), even(m), trunc(m, 1), gcd(n, k), n & k, n << 1, factorial(n::int), log(n), pi(), f ^ 2 from none;
-- check
select count(sin(f)), sum(trunc(m, 1)), max(gcd(n, k)) from none;
-- check
select k % 3 p, sum(n & 7), sum(trunc(m, 1)) from v where id < 100 group by p order by p;
-- check
select id from v where n & 3 = 2 and trunc(f) > 0 order by id;
-- check
select id, add(n, k), subtract(n, k), multiply(n, k), if(n > k, n, k), if(n > 0, s, 'none'), if(o, f, m) from v where id < 100 order by id;
-- check
select sin(null), trunc(null), gcd(null, 1), null & 1, ~null, null ^ 2, factorial(null), atan2(null, 1), log(null, 2), isnan(null), if(null, null, 1);
-- check
select sin(1), cos(1), tan(1), asin(0.5), acos(0.5), atan(1), atan2(1,2), cot(1), sinh(1), cosh(1), tanh(1), asinh(1), acosh(2), atanh(0.5);
-- check
select asin(2);
-- check
select acosh(0.5);
-- check
select atanh(1), atanh(-1);
-- check
select atanh(2);
-- check
select cot(0);
-- check
select sin('inf'::double);
-- check
select pi(), degrees(pi()), radians(180), cbrt(27), cbrt(-8), exp(1);
-- check
select gamma(5), gamma(0.5), lgamma(10), lgamma(-0.5), gamma(-1.5), factorial(5), factorial(0), factorial(20);
-- check
select gamma(0);
-- check
select gamma(-1);
-- check
select lgamma(0);
-- check
select trunc(1.7), trunc(-1.7), trunc(1.7::double), trunc(5), trunc(-0.5::double);
-- check
select trunc(1.777, 2), trunc(1777.7::double, -2), trunc(-1.777::double, 2);
-- check
select even(1.2), even(-1.2), even(2), even(3), even(3.0::double), even(0.1);
-- check
select gcd(12, 18), lcm(4, 6), gcd(0,5), lcm(0,5), gcd(-12, 18), lcm(-4,6), gcd(0,0), greatest_common_divisor(4,6), least_common_multiple(4,6);
-- check
select fmod(7.5, 2), fmod(-7.5, 2), fdiv(7,2), fdiv(-7,2), fmod(7,0), fdiv(7,0);
-- check
select divide(7,2), divide(-7,2), mod(7,-2), mod(-7,2), add(1,2), subtract(1,2), multiply(2,3);
-- check
select log(100), log(2, 8), log(10, 1000), log(2,0);
-- check
select log(0);
-- check
select log(1, 5);
-- check
select log(-2, 5);
-- check
select isnan('nan'::double), isnan(1.0), isinf('inf'::double), isinf('-inf'::double), isfinite(1.0), isfinite('nan'::double), isnan(null);
-- check
select isfinite(date '2020-01-01'), isinf(timestamp '2020-01-01');
-- check
select xor(5,3), 5 & 3, 5 | 3, ~5, 1 << 3, 16 >> 2, 2 ^ 3, 2 ** 3, 2 ** -1;
-- check
select 8 >> -1, 8 >> 64, -8 >> 1;
-- check
select 2 + 3 ** 2, -2 ** 2, 2 ** 3 ** 2, 2 * 3 ^ 2, 1 + 2 & 3, 1 | 2 + 4, 5 & 3 = 1;
-- check
select 1 << 2 + 1, 7 & 3 << 1, 7 | 8 & 12, ~1 + 1, 2 ^ 3 * 2, 1 = 1 & 1, 10 - 2 >> 1;
-- check
select ln(0);
-- check
select ln(-1);
-- check
select sqrt(-1);
-- check
select greatest(1,2,null), least('a','b'), pi()::decimal(10,4);
-- check
select 5.5 ^ 2, 2::decimal ** 2, 4 ** 0.5, (-8) ** 0.5, 0 ** 0, 0 ** -1;
-- check
select trunc(1.777::decimal(10,3), 2), trunc(17.777::decimal(10,3), -1), trunc(-17.777::decimal(10,3), 5), trunc(177, -1), trunc(1.5::decimal(3,1)), trunc(null);
-- check
select trunc(x, y) from (values (1.777::double, 2)) t(x,y);
-- check
select isnan(1), isinf(1::bigint), isfinite(1);
-- check
select even(null), even(-0.0::double), even(1e300);
-- check
select gcd(-9223372036854775808, 2);
-- check
select 4611686018427387903::bigint << 1, 1::bigint << 62, 0::bigint << 70, 5::bigint << 0;
-- check
select '5' & 1, 5 & '1';
-- check
select signbit(-(0.0::double)), signbit(0.0::double * -1), -0.0::double, -(0::double);
-- check
select x = x as a, x <> x as b, x > 5 as c, x < 5 as d, x >= 'inf'::double as e, x <= x as f, 'nan'::double > x as g, 'nan'::double = x as h, 'nan'::double < x as i from (select 'nan'::double x union all select 2 union all select 7) order by all;
-- check
create table f (x double); insert into f values ('nan'), ('1'), ('2'); select count(*) from f a join f b on a.x > b.x where a.x <> 1 and b.x between 1 and 5;
