create table v as select range id, case when range % 7 = 3 then null else (range * 37 % 41) - 20 end n, case when range % 9 = 4 then null when range = 50 then 'nan'::double when range = 51 then 'inf'::double when range = 52 then '-inf'::double else ((range * 29 % 83) - 41) / 8.0 end::double f,
  case when range % 8 = 5 then null else (((range * 53 % 97) - 48) / 16.0)::decimal(9,4) end m, case when range % 6 = 1 then null when range % 13 = 0 then '' else repeat(chr((97 + range % 5)::int), (range % 4)::int) || ' é-' || range || '-' || (range * 7 % 11) end s, case when range % 5 = 2 then null else (range % 9) - 4 end k,
  case when range % 10 = 6 then null else date '1967-11-29' + (range * 397)::int end d, case when range % 11 = 7 then null else make_timestamp(-262862750000 + (range * 7919 % 1000) * 3600000000 + range * 61000000) end t, range % 2 = 0 o from range(80);
create table none as select * from v where id < 0;
insert into v select 100 + range, case range when 0 then 9223372036854775807 when 1 then -9223372036854775807 else 0 end, case range when 0 then 1.7e308 when 1 then 5e-324 else -0.0::double end, 0, case range when 0 then ',' else '💡 ß' end, null, case range when 0 then date '0001-01-01' else date '9999-12-31' end, case range when 0 then timestamp '0001-01-01 00:00:00' else timestamp '9999-12-31 23:59:59.999999' end, null from range(3);
-- end setup
-- check
select cos('nan'::double), sin(null), sin(1.5::decimal(3,1)), sin(true);
-- check
select factorial(-1);
-- check
select gcd(1.5, 3);
-- check
select lcm(9223372036854775807, 2);
-- check
select 1 << 63;
-- check
select 1 << 64;
-- check
select 1 << -1;
-- check
select -1 << 1;
-- check
select 5.5 & 1;
-- check
select trunc(x, y) from (values (1.777::decimal(10,3), 2)) t(x,y);
-- check
select bit_count(1.5);
-- check
select lcm(-9223372036854775808, 1);
-- check
select 4611686018427387904::bigint << 1;
-- check
select 0::bigint << -1;
-- check
select true & true;
-- check
select xor(true, false);
-- check
select 'a' & 1;
-- check
select chr(-1);
-- check
select chr(1114112);
-- check
select chr(55296);
-- check
select concat_ws(',');
-- check
select hamming('ab','abc');
-- check
select hamming('','');
-- check
select jaccard('','a');
-- check
select octet_length('é'::blob);
-- check
select to_base(-1, 2);
-- check
select to_base(5, 1);
-- check
select ifnull(null, 2), nvl(null, 2), if(true, 1, 2), if(null, 1, 2), if(false, 'a', 'b'), nullif(1,1);
-- check
select nvl(null, 'x'), if(1, 2, 3);
-- check
select lpad('hi', 5, '');
-- check
select chr(65.5);
-- check
select md5(5);
-- check
select strlen(5);
-- check
select length(5);
-- check
select upper(5);
-- check
select to_base(5, 2, -1);
-- check
select to_base(5, 2, 65);
-- check
select hex(1.5);
-- check
select hex(true);
-- check
select if(true, 1);
-- check
select if(true, 1, 'b' || 'c');
-- check
select date_add('month', 1, date '2024-01-31');
-- check
select make_date(2023, 2, 29);
-- check
select make_date(2023, 13, 1);
-- check
select make_timestamp(2024, 2, 29, 23, 60, 0);
-- check
select make_timestamp(2024, 2, 29, 23, 59, -1);
-- check
select date_trunc('era', timestamp '2024-02-29 13:05:09.25');
-- check
select time_bucket(interval 0 day, date '2024-02-29');
-- check
select time_bucket(interval -1 day, date '2024-02-29');
-- check
select strftime(date '2024-02-29', '%q');
-- check
select strftime(date '2024-02-29', '%');
-- check
select strftime(date '2024-02-29', '%-a');
-- check
select strftime(date '2024-02-29', ''), strftime(date '2024-02-29', 'plain'), strftime(null::date, '%Y'), strftime(date '2024-02-29', null);
-- check
select strftime(x, '%Y'||y) from (values (date '2024-02-29','a')) t(x,y);
-- check
select strptime('x', '%Y');
-- check
select strptime('2023-02-29', '%Y-%m-%d');
-- check
select strptime('2024-02-29 extra', '%Y-%m-%d');
-- check
select strptime('2024-02-29', '%q');
-- check
select strptime('2024-2-9 1:2:3', '%-Y');
-- check
select strptime('2024-2-9 1:2:3', '%Y-%-m-%-d %-H:%-M:%-S'), strptime('1709211909', '%s');
-- check
select date '0044-03-15(BC)';
-- check
select date '0044-03-15 (BC';
-- check
select date_sub('era', date '2020-01-01', date '2021-01-05');
-- check
select date_diff('era', date '2020-01-01', date '2021-01-05');
-- check
select strftime(date '2024-02-29', '%D');
-- check
select strftime(date '2024-02-29', '%-V');
-- check
select strftime(date '2024-02-29', '%-Y');
-- check
select strftime(date '2024-02-29', '%-f');
-- check
select strptime('20245', '%Y');
-- check
select strptime('2024 1', '%Y%m');
-- check
select strptime('2024-1-5 13:00 PM', '%Y-%m-%d %I:%M %p');
-- check
select strptime('2024-1-5 0:00 PM', '%Y-%m-%d %I:%M %p');
-- check
select strptime('24:00', '%H:%M');
-- check
select strptime('23:60', '%H:%M');
-- check
select strptime('23:59:60', '%H:%M:%S');
-- check
select strptime('13 2024', '%m %Y');
-- check
select strptime('32 2024', '%d %Y');
-- check
select strptime('367 2024', '%j %Y');
-- check
select strptime('foo 2024', 'Foo %Y');
-- check
select strptime('5 janu 2024', '%d %b %Y');
-- check
select strptime('5.1234567', '%S.%f');
-- check
select strptime('5.', '%S.%f');
-- check
select strptime('', '%Y'), strptime(null, '%Y'), strptime('2024', null);
-- check
select strptime('2024', '');
-- check
select strptime('', '%Y');
-- check
select strptime('0 5', '%w %d'), strptime('8 5', '%u %d');
-- check
select strptime('-5', '%Y');
-- check
select strptime('2024-02-29 13', '%Y-%m-%d');
-- check
select strptime('2024-02-29   ', '%Y-%m-%d'), strptime('2024-02-29', '%Y-%m-%d ');
-- check
select strptime('2024- 02-29', '%Y-%m-%d');
-- check
select strptime('00', '%d');
-- check
select strptime('1 2 3', '%d %m %y'), strptime('1 2 003', '%d %m %y');
-- check
select isnan(date '2020-01-01');
-- check
select make_timestamp(1.5);
-- check
select make_timestamp(2024, 2, 30, 0, 0, 0);
-- check
select make_timestamp(2024, 2, 29, 25, 0, 0);
-- check
select make_timestamp(2024, 2, 29, 24, 1, 0);
-- check
select make_timestamp(2024, 2, 29, 23, 59, 60.5);
-- check
select gcd(f, 1) from v;
-- check
select n << 1 from v;
-- check
select 1 << n from v;
-- check
select lcm(n, id) from v;
-- check
select make_date(n, 1, 1), make_date(2020, n, 1) from v;
-- check
select strptime(s, '%Y') from v;
-- check
select to_base(n, 2) from v;
-- check
select chr(n::int) from v;
-- check
select sin(s) from v;
-- check
select sin(d) from v;
-- check
select s & 1 from v;
-- check
select strftime(s, 5) from v;
-- check
select lpad(s, 3) from v;
-- check
select split_part(s, '-') from v;
-- check
select date_diff('nothing', d, t) from v;
-- check
select date_trunc('nothing', d) from v;
-- check
select time_bucket(interval 0 day, d) from v;
-- check
select hamming(s, 'a') from v;
-- check
select jaccard(s, 'a') from v;
-- check
select factorial(k::int) from v;
-- check
select ~f from v;
-- check
select f | 1 from v;
-- check
select md5() from v;
-- check
select concat_ws() from v;
-- check
select pi(1) from v;
-- check
select typeof() from v;
-- check
select trunc(n, 1, 2) from v;
-- check
select atan2(1) from v;
-- check
select if(o, 1) from v;
-- check
select if(o) from v;
-- check
select no_such_function(n) from v;
