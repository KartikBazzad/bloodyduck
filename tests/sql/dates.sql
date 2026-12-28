create table v as select range id, case when range % 7 = 3 then null else (range * 37 % 41) - 20 end n, case when range % 9 = 4 then null when range = 50 then 'nan'::double when range = 51 then 'inf'::double when range = 52 then '-inf'::double else ((range * 29 % 83) - 41) / 8.0 end::double f,
  case when range % 8 = 5 then null else (((range * 53 % 97) - 48) / 16.0)::decimal(9,4) end m, case when range % 6 = 1 then null when range % 13 = 0 then '' else repeat(chr((97 + range % 5)::int), (range % 4)::int) || ' é-' || range || '-' || (range * 7 % 11) end s, case when range % 5 = 2 then null else (range % 9) - 4 end k,
  case when range % 10 = 6 then null else date '1967-11-29' + (range * 397)::int end d, case when range % 11 = 7 then null else make_timestamp(-262862750000 + (range * 7919 % 1000) * 3600000000 + range * 61000000) end t, range % 2 = 0 o from range(80);
create table none as select * from v where id < 0;
insert into v select 100 + range, case range when 0 then 9223372036854775807 when 1 then -9223372036854775807 else 0 end, case range when 0 then 1.7e308 when 1 then 5e-324 else -0.0::double end, 0, case range when 0 then ',' else '💡 ß' end, null, case range when 0 then date '0001-01-01' else date '9999-12-31' end, case range when 0 then timestamp '0001-01-01 00:00:00' else timestamp '9999-12-31 23:59:59.999999' end, null from range(3);
-- end setup
-- check
select id, dayname(d), monthname(d), last_day(d), last_day(t), dayname(t), monthname(t) from v order by id;
-- check
select id, decade(d), century(d), millennium(d), yearweek(d), isoyear(d), era(d), julian(d), week(d), isodow(d), dayofyear(d) from v order by id;
-- check
select id, epoch(d), epoch(t), epoch_ms(t), epoch_us(t), epoch_ms(d), epoch_us(d), julian(t) from v order by id;
-- check
select id, epoch_ns(case when id < 100 then t end), nanosecond(case when id < 100 then t end) from v order by id;
-- check
select id, date_trunc('decade', d), date_trunc('century', d), date_trunc('millennium', d), date_trunc('isoyear', d), date_trunc('yearweek', d), date_trunc('quarter', d) from v order by id;
-- check
select id, date_trunc('decade', t), date_trunc('isoyear', t), date_trunc('week', t), date_trunc('hour', t), date_trunc('second', t), date_trunc('milliseconds', t), date_trunc('day', t) from v order by id;
-- check
select id, date_diff('week', d, t), date_diff('month', d, t), date_diff('decade', d, t), date_diff('hour', d, t), date_diff('isoyear', d, t), date_diff('quarter', t, d), date_diff('day', t, d) from v where id < 100 order by id;
-- check
select id, date_sub('week', d, t), date_sub('month', d, t), date_sub('decade', d, t), date_sub('hour', d, t), date_sub('isoyear', d, t), date_sub('quarter', t, d), date_sub('day', t, d), date_sub('year', t, d) from v where id < 100 order by id;
-- check
select id, strftime(d, '%d/%m/%y %a %A %b %B %j %U %W %w %u %V %G'), strftime(d, '%-d %-m %-j %Y %H'), strftime('%x', d) from v order by id;
-- check
select id, strftime(t, '%d/%m/%Y %H:%M:%S.%f %p'), strftime(t, '%I:%M %p %-I %-H %-M %-S'), strftime(t, '%g %% %X') from v order by id;
-- check
select id, strptime(strftime(t, '%d/%m/%Y %H:%M:%S.%f'), '%d/%m/%Y %H:%M:%S.%f'), strptime(strftime(d, '%Y-%j'), '%Y-%j'), try_strptime(s, '%Y'), strptime(strftime(t, '%b %-d %Y %I %p'), '%b %d %Y %I %p') from v order by id;
-- check
select id, make_date(1990 + k, 1 + abs(k), 1 + abs(n)) from v where abs(n) < 28 order by id;
-- check
select id, make_timestamp(1990 + k, 1 + abs(k), 1 + abs(k), abs(n), abs(n), abs(n) + 0.5) from v where abs(n) < 24 order by id;
-- check
select id, make_date(n::int), make_timestamp(n * 1000001), epoch_ms(n * 86399999) from v where id < 100 order by id;
-- check
select id, time_bucket(interval 1 week, d), time_bucket(interval 10 day, d), time_bucket(interval 5 month, d), time_bucket(interval 10 year, d) from v where id < 100 order by id;
-- check
select id, time_bucket(interval 1 week, t), time_bucket(interval 7 minute, t), time_bucket(interval 2 month, t), time_bucket(interval 36 hour, t), time_bucket(interval 1 second, t) from v where id < 100 order by id;
-- check
select date_trunc('year', d) y, count(*), max(dayname(d)) from v group by y order by y;
-- check
select dayname(d), last_day(t), strftime(d, '%Y'), strptime(s, '%Y'), date_diff('week', d, t), date_sub('month', d, t), time_bucket(interval 1 day, t), epoch(t), make_date(n, 1, 1) from none;
-- check
select dayname(null::date), last_day(null::date), date_diff('week', null, date '2020-01-01'), date_sub('month', date '2020-01-01', null), strptime(null, '%Y'), make_date(2020, null, 1), epoch(null::timestamp), date_trunc('year', null::date);
-- check
select id from v where dayname(d) = 'Monday' and monthname(d) = 'March' order by id;
-- check
select dayname(date '2024-02-29'), monthname(date '2024-02-29'), last_day(date '2024-02-10'), last_day(timestamp '2023-12-10 10:00:00');
-- check
select date_sub('month', date '2024-01-31', date '2024-02-29'), datesub('day', timestamp '2024-01-31 10:00:00', timestamp '2024-02-01 09:00:00'), date_diff('month', date '2024-01-31', date '2024-02-29');
-- check
select date_sub('month', date '2024-02-29', date '2024-01-31'), date_sub('year', date '2020-02-29', date '2024-02-28'), date_sub('quarter', date '2020-02-29', date '2024-02-29'), date_sub('week', date '2020-02-29', date '2024-02-28'), date_sub('hour', timestamp '2020-01-01 00:59:00', timestamp '2020-01-01 02:00:00');
-- check
select date_sub('month', timestamp '2024-01-31 12:00:00', timestamp '2024-02-29 11:00:00'), date_sub('month', timestamp '2024-01-31 12:00:00', timestamp '2024-02-29 13:00:00'), date_sub('month', timestamp '2024-03-31 12:00:00', timestamp '2024-02-29 13:00:00');
-- check
select date_sub('month', date '2024-02-29', date '2024-03-31'), date_sub('month', date '2024-03-31', date '2024-02-29'), date_sub('month', date '2024-03-30', date '2024-02-29'), date_sub('month', date '2024-03-29', date '2024-02-29'), date_sub('month', date '2024-03-28', date '2024-02-29');
-- check
select date_sub('decade', date '2000-01-01', date '2024-03-31'), date_sub('century', date '1900-01-01', date '2024-03-31'), date_sub('millennium', date '1000-01-01', date '2024-03-31'), date_sub('isoyear', date '2020-01-01', date '2024-03-31'), date_sub('dow', date '2020-01-01', date '2024-03-31'), date_sub('epoch', date '2020-01-01', date '2020-01-02');
-- check
select date_diff('decade', date '1999-01-01', date '2024-03-31'), date_diff('century', date '1999-01-01', date '2024-03-31'), date_diff('millennium', date '1999-01-01', date '2024-03-31'), date_diff('isoyear', date '2020-01-01', date '2024-03-31'), date_diff('dow', date '2020-01-01', date '2024-03-31'), date_diff('epoch', date '2020-01-01', date '2020-01-02');
-- check
select date_diff('century', date '2000-01-01', date '2001-01-01'), date_diff('decade', date '-0005-01-01', date '0005-01-01');
-- check
select date_add(date '2024-01-31', interval 1 month), date_add(timestamp '2024-01-31 10:00:00', interval 1 day);
-- check
select make_date(2024, 2, 29), make_timestamp(2024, 2, 29, 13, 5, 9.25), make_date(19782), make_timestamp(1709211909250000);
-- check
select make_date(null, 1, 1), make_timestamp(2024, 1, 1, 0, 0, null);
-- check
select make_timestamp(2024, 2, 29, 24, 0, 0);
-- check
select make_timestamp(2024, 2, 29, 23, 59, 60);
-- check
select make_timestamp(2024, 2, 29, 23, 59, 59.9999999);
-- check
select epoch(timestamp '2024-02-29 13:05:09.25'), epoch(date '2024-02-29'), epoch_ms(timestamp '2024-02-29 13:05:09.25'), epoch_us(date '2024-02-29'), epoch_ns(timestamp '2024-02-29 13:05:09.25'), epoch_ms(timestamp '1960-02-29 13:05:09.2519');
-- check
select date_part('epoch', timestamp '2024-02-29 13:05:09.25'), extract(epoch from date '2024-02-29'), date_part('milliseconds', timestamp '2024-02-29 13:05:09.25');
-- check
select decade(date '2024-02-29'), century(date '2024-02-29'), century(date '2000-02-29'), millennium(date '2024-02-29'), millennium(date '2000-01-01'), yearweek(date '2024-02-29'), isoyear(date '2021-01-01'), era(date '2024-02-29'), julian(date '2024-02-29'), julian(timestamp '2024-02-29 12:00:00');
-- check
select decade(date '-0005-02-28'), century(date '-0005-02-28'), millennium(date '-0005-02-28'), yearweek(date '-0005-02-28'), era(date '-0005-02-28');
-- check
select dayofmonth(date '2024-02-29'), dayofweek(date '2024-02-29'), dayofyear(date '2024-02-29'), isodow(date '2024-03-03'), weekday(date '2024-03-03'), week(date '2024-02-29'), weekofyear(date '2024-02-29'), quarter(date '2024-02-29');
-- check
select millisecond(timestamp '2024-02-29 13:05:09.25'), microsecond(timestamp '2024-02-29 13:05:09.25'), nanosecond(timestamp '2024-02-29 13:05:09.25'), minute(timestamp '2024-02-29 13:05:09.25'), second(timestamp '2024-02-29 13:05:09.25'), hour(date '2024-02-29');
-- check
select date_trunc('decade', date '2024-02-29'), date_trunc('century', date '2024-02-29'), date_trunc('millennium', date '2024-02-29'), date_trunc('isoyear', date '2021-01-01'), date_trunc('yearweek', date '2021-01-01'), date_trunc('week', timestamp '2024-02-29 10:00:00'), date_trunc('hour', date '2024-02-29');
-- check
select date_trunc('epoch', timestamp '2024-02-29 13:05:09.25'), date_trunc('dow', timestamp '2024-02-29 13:05:09.25'), date_trunc('ms', timestamp '2024-02-29 13:05:09.2512'), date_trunc('doy', timestamp '2024-02-29 13:05:09.25');
-- check
select date_trunc('julian', timestamp '2024-02-29 13:05:09.25');
-- check
select time_bucket(interval 1 week, date '2024-02-29'), time_bucket(interval 2 month, date '2024-02-29'), time_bucket(interval 15 minute, timestamp '2024-02-29 13:05:09'), time_bucket(interval 5 day, timestamp '2024-02-29 13:05:09'), time_bucket(interval 1 year, date '1969-02-28');
-- check
select time_bucket(interval 1 week, timestamp '1969-02-28 10:00:00'), time_bucket(interval 5 month, date '1969-02-28'), time_bucket(interval 5 minute, date '2024-02-29');
-- check
select strftime('%Y-%m', date '2024-02-29'), strftime(date '2024-02-29', '%-I %-M %-S %-y %-j %z|%Z|');
-- check
select strftime(date '-0044-03-15', '%Y %G %x %c %y'), strftime(date '12024-03-15', '%Y %y'), strftime(date '0044-03-15', '%Y %-y');
-- check
select strptime('29/02/2024 13:05', '%d/%m/%Y %H:%M'), strptime('2024-02-29', '%Y-%m-%d'), strptime('Feb 29 24 1:05:09 PM', '%b %d %y %I:%M:%S %p');
-- check
select strptime('Thursday, 29 February 2024', '%A, %d %B %Y'), strptime('2024-060', '%Y-%j'), strptime('2024-02-29 13:05:09.123456', '%Y-%m-%d %H:%M:%S.%f'), strptime('2024-02-29 13:05:09.12', '%Y-%m-%d %H:%M:%S.%f'), strptime('2024-02-29 13:05:09.123', '%Y-%m-%d %H:%M:%S.%g');
-- check
select try_strptime('x', '%Y'), try_strptime('2024', '%Y'), try_strptime('2023-02-29', '%Y-%m-%d');
-- check
select strptime('68', '%y'), strptime('69', '%y'), strptime('10', '%H'), strptime(' 2024 ', '%Y');
-- check
select strptime('2024-2-9', '%Y-%m-%d'), strptime('2024-02-29', '%x');
-- check
select date_part('month', date '2024-02-29'), datepart('month', date '2024-02-29'), datetrunc('month', date '2024-02-29'), datediff('day', date '2024-02-29', date '2024-03-01'), datesub('day', date '2024-02-29', date '2024-03-01');
-- check
select isfinite(date '2024-02-29'), greatest(date '2024-02-29', date '2024-03-01');
-- check
select date '2024-02-29' + 1, date '2024-02-29' - date '2024-01-01', timestamp '2024-02-29 10:00:00' + interval '1' day;
-- check
select date_diff('week', date '2020-01-01', date '2021-01-05'), date_diff('yearweek', date '2020-01-01', date '2020-01-06'), date_diff('yearweek', date '2020-01-05', date '2020-01-06'), date_diff('yearweek', date '2020-01-03', date '2020-01-10'), date_diff('week', date '2020-01-05', date '2020-01-06');
-- check
select date_diff('yearweek', date '2020-01-06', date '2020-01-05'), date_diff('week', date '2020-01-06', date '2020-01-05');
-- check
select date_sub('isoyear', date '2020-01-01', date '2017-12-22'), date_sub('isoyear', date '2020-01-01', date '2018-12-26'), date_sub('isoyear', date '2020-01-01', date '2018-12-31'), date_sub('isoyear', date '2020-01-01', date '2019-01-01'), date_sub('isoyear', date '2020-01-01', date '2019-01-02'), date_sub('isoyear', date '2020-01-01', date '2019-01-03'), date_sub('isoyear', date '2020-01-01', date '2020-12-29'), date_sub('isoyear', date '2020-01-01', date '2020-12-30'), date_sub('isoyear', date '2020-01-01', date '2020-12-31'), date_sub('isoyear', date '2020-01-01', date '2021-01-01'), date_sub('isoyear', date '2020-01-01', date '2021-01-05'), date_sub('isoyear', date '2020-01-01', date '2021-01-06'), date_sub('isoyear', date '2020-01-01', date '2021-12-28'), date_sub('isoyear', date '2020-01-01', date '2021-12-29'), date_sub('isoyear', date '2020-01-01', date '2021-12-30'), date_sub('isoyear', date '2020-01-01', date '2021-12-31'), date_sub('isoyear', date '2020-01-01', date '2022-01-01'), date_sub('isoyear', date '2020-01-01', date '2022-01-02');
-- check
select date_sub('isoyear', date '2021-01-04', date '2018-12-26'), date_sub('isoyear', date '2021-01-04', date '2019-12-30'), date_sub('isoyear', date '2021-01-04', date '2020-01-04'), date_sub('isoyear', date '2021-01-04', date '2020-01-05'), date_sub('isoyear', date '2021-01-04', date '2020-01-06'), date_sub('isoyear', date '2021-01-04', date '2020-01-07'), date_sub('isoyear', date '2021-01-04', date '2022-01-02'), date_sub('isoyear', date '2021-01-04', date '2022-01-03'), date_sub('isoyear', date '2021-01-04', date '2022-01-04'), date_sub('isoyear', date '2021-01-04', date '2022-01-05'), date_sub('isoyear', date '2021-01-04', date '2022-01-09'), date_sub('isoyear', date '2021-01-04', date '2022-01-10'), date_sub('isoyear', date '2021-01-04', date '2023-01-01'), date_sub('isoyear', date '2021-01-04', date '2023-01-02'), date_sub('isoyear', date '2021-01-04', date '2023-01-03'), date_sub('isoyear', date '2021-01-04', date '2023-01-04'), date_sub('isoyear', date '2021-01-04', date '2023-01-05'), date_sub('isoyear', date '2021-01-04', date '2023-01-06');
-- check
select date_sub('yearweek', date '2020-01-01', date '2017-12-22'), date_sub('yearweek', date '2020-01-01', date '2018-12-26'), date_sub('yearweek', date '2020-01-01', date '2018-12-31'), date_sub('yearweek', date '2020-01-01', date '2019-01-01'), date_sub('yearweek', date '2020-01-01', date '2019-01-02'), date_sub('yearweek', date '2020-01-01', date '2019-01-03'), date_sub('yearweek', date '2020-01-01', date '2020-12-29'), date_sub('yearweek', date '2020-01-01', date '2020-12-30'), date_sub('yearweek', date '2020-01-01', date '2020-12-31'), date_sub('yearweek', date '2020-01-01', date '2021-01-01'), date_sub('yearweek', date '2020-01-01', date '2021-01-05'), date_sub('yearweek', date '2020-01-01', date '2021-01-06'), date_sub('yearweek', date '2020-01-01', date '2021-12-28'), date_sub('yearweek', date '2020-01-01', date '2021-12-29'), date_sub('yearweek', date '2020-01-01', date '2021-12-30'), date_sub('yearweek', date '2020-01-01', date '2021-12-31'), date_sub('yearweek', date '2020-01-01', date '2022-01-01'), date_sub('yearweek', date '2020-01-01', date '2022-01-02');
-- check
select date_sub('yearweek', date '2021-01-04', date '2018-12-26'), date_sub('yearweek', date '2021-01-04', date '2019-12-30'), date_sub('yearweek', date '2021-01-04', date '2020-01-04'), date_sub('yearweek', date '2021-01-04', date '2020-01-05'), date_sub('yearweek', date '2021-01-04', date '2020-01-06'), date_sub('yearweek', date '2021-01-04', date '2020-01-07'), date_sub('yearweek', date '2021-01-04', date '2022-01-02'), date_sub('yearweek', date '2021-01-04', date '2022-01-03'), date_sub('yearweek', date '2021-01-04', date '2022-01-04'), date_sub('yearweek', date '2021-01-04', date '2022-01-05'), date_sub('yearweek', date '2021-01-04', date '2022-01-09'), date_sub('yearweek', date '2021-01-04', date '2022-01-10'), date_sub('yearweek', date '2021-01-04', date '2023-01-01'), date_sub('yearweek', date '2021-01-04', date '2023-01-02'), date_sub('yearweek', date '2021-01-04', date '2023-01-03'), date_sub('yearweek', date '2021-01-04', date '2023-01-04'), date_sub('yearweek', date '2021-01-04', date '2023-01-05'), date_sub('yearweek', date '2021-01-04', date '2023-01-06');
-- check
select make_timestamp(2024, 2, 29, 0, 0, 1.0000005), make_timestamp(2024, 2, 29, 0, 0, 1.0000015), make_timestamp(2024, 2, 29, 0, 0, 59.9999995), make_timestamp(2024, 2, 29, 0, 0, 1.0000025), make_timestamp(2024, 2, 29, 0, 0, 7.1234565);
-- check
select date_diff('week', date '2020-01-03', date '2020-01-09'), date_diff('week', date '2020-01-03', date '2020-01-10'), date_diff('week', date '2020-01-03', date '2020-01-13'), date_diff('week', date '2020-01-03', date '2020-01-17'), date_diff('week', date '2020-01-10', date '2020-01-04'), date_diff('week', date '2020-01-10', date '2020-01-03'), date_diff('week', date '2020-01-13', date '2020-01-03');
-- check
select date_diff('week', timestamp '2020-01-03 12:00:00', timestamp '2020-01-10 11:00:00'), date_diff('week', timestamp '2020-01-03 12:00:00', timestamp '2020-01-10 12:00:00'), date_diff('week', timestamp '2020-01-05 12:00:00', timestamp '2020-01-06 12:00:00'), date_diff('week', timestamp '2020-01-05 23:00:00', timestamp '2020-01-12 01:00:00');
-- check
select date_diff('week', date '1969-12-20', date '1970-01-01'), date_diff('week', date '1969-12-29', date '1970-01-04'), date_diff('week', date '1969-12-31', date '1970-01-06'), date_diff('week', date '1969-12-31', date '1970-01-07'), date_diff('week', date '1970-01-01', date '1969-12-26'), date_diff('week', date '1970-01-01', date '1969-12-25');
-- check
select date '0001-01-01' - 1, date '0001-01-01' - 366, date '0001-01-01' - 367, date '0001-01-01' - 500000, date '12024-01-05' + 1, date_trunc('decade', date '0001-01-01'), (date '0001-01-01' - 1)::varchar, last_day(date '0001-01-01' - 1);
-- check
select date '0044-03-15 (BC)', timestamp '0044-03-15 (BC) 10:00:00', date '-0044-03-15', date '-0005-01-01', timestamp '-0005-01-01 10:00:00', date '0000-01-01', date '-0001-01-01';
-- check
select decade(date '0044-03-15 (BC)'), century(date '0044-03-15 (BC)'), millennium(date '0044-03-15 (BC)'), yearweek(date '0044-03-15 (BC)'), isoyear(date '0044-03-15 (BC)'), era(date '0044-03-15 (BC)'), era(date '0001-01-01'), year(date '0044-03-15 (BC)'), julian(date '0044-03-15 (BC)'), dayname(date '0044-03-15 (BC)');
-- check
select date '0044-03-15 (bc)';
-- check
select strftime(date '0044-03-15 (BC)', '%Y %G %y %x'), date_diff('decade', date '0005-01-01 (BC)', date '0005-01-01'), date_diff('century', date '0005-01-01 (BC)', date '0005-01-01');
-- check
select date_sub('isoyear', date '2020-01-01', date '2020-12-30'), date_sub('isoyear', date '2020-01-01', date '2020-12-29'), date_sub('isoyear', date '2020-01-01', date '2021-01-05'), date_sub('yearweek', date '2020-01-01', date '2021-01-05'), date_sub('julian', date '2020-01-01', date '2021-01-05'), date_sub('doy', date '2020-01-01', date '2021-01-05');
-- check
select date_diff('julian', date '2020-01-01', date '2021-01-05'), date_diff('yearweek', date '2020-01-01', date '2021-01-05');
-- check
select date_diff('decade', date '1960-01-01', date '2021-01-05'), date_diff('century', date '1899-12-31', date '1900-01-01');
-- check
select strftime(date '2024-02-29', '%h');
-- check
select strftime(date '2024-02-29', null::varchar);
-- check
select strftime(timestamp '2024-02-29 01:02:03.004005', '%-I:%-M:%-S %-H'), strftime(date '2024-02-29', 'x%%y%%%Y');
-- check
select strptime('24', '%Y');
-- check
select strptime('2024 1', '%Y %m');
-- check
select strptime('202401', '%Y%m');
-- check
select strptime('2024-1-5 12:00 AM', '%Y-%m-%d %I:%M %p'), strptime('2024-1-5 12:00 PM', '%Y-%m-%d %I:%M %p'), strptime('2024-1-5 3:00 pm', '%Y-%m-%d %I:%M %p');
-- check
select strptime('366 2023', '%j %Y');
-- check
select strptime('366 2024', '%j %Y'), strptime('  5  jan  2024', '%d %b %Y');
-- check
select strptime('5jan2024', '%d%b%Y'), strptime('Foo 2024', 'Foo %Y');
-- check
select strptime('Fri 5 Jan 2024', '%a %d %b %Y'), strptime('Mon 5 Jan 2024', '%a %d %b %Y');
-- check
select strptime('100%', '%f%%');
-- check
select strptime('2024-02-29 13:05:09', '%c'), strptime('13:05:09', '%X');
-- check
select strptime('2024 5', '%Y %-j');
-- check
select x, strptime(x, '%Y') from (values ('2024'),(null)) t(x);
-- check
select last_day(date '1900-02-01'), last_day(date '2000-02-01');
-- check
select epoch_ms(date '2024-01-01'), epoch_us(timestamp '1969-12-31 23:59:59.999999'), epoch_ms(timestamp '1969-12-31 23:59:59.999999');
-- check
select epoch_ms(-1);
-- check
select make_timestamp(2024, 2, 29, 0, 0, 1.0000005), make_timestamp(2024, 2, 29, 0, 0, 1.0000015);
-- check
select time_bucket(interval 1 day, null::date), time_bucket(interval '36 hours', timestamp '2024-02-29 13:05:09');
-- check
select time_bucket(interval 36 hour, date '2024-02-29'), time_bucket(interval 10 year, timestamp '2024-02-29 13:05:09'), time_bucket(interval 1 quarter, date '2024-02-29');
-- check
select date_add(null::date, interval 1 day), date_add(date '2024-01-01', interval 5 hour);
-- check
select date_add(date '2024-01-01', 5);
