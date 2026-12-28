create table v as select range id, case when range % 7 = 3 then null else (range * 37 % 41) - 20 end n, case when range % 9 = 4 then null when range = 50 then 'nan'::double when range = 51 then 'inf'::double when range = 52 then '-inf'::double else ((range * 29 % 83) - 41) / 8.0 end::double f,
  case when range % 8 = 5 then null else (((range * 53 % 97) - 48) / 16.0)::decimal(9,4) end m, case when range % 6 = 1 then null when range % 13 = 0 then '' else repeat(chr((97 + range % 5)::int), (range % 4)::int) || ' é-' || range || '-' || (range * 7 % 11) end s, case when range % 5 = 2 then null else (range % 9) - 4 end k,
  case when range % 10 = 6 then null else date '1967-11-29' + (range * 397)::int end d, case when range % 11 = 7 then null else make_timestamp(-262862750000 + (range * 7919 % 1000) * 3600000000 + range * 61000000) end t, range % 2 = 0 o from range(80);
create table none as select * from v where id < 0;
insert into v select 100 + range, case range when 0 then 9223372036854775807 when 1 then -9223372036854775807 else 0 end, case range when 0 then 1.7e308 when 1 then 5e-324 else -0.0::double end, 0, case range when 0 then ',' else '💡 ß' end, null, case range when 0 then date '0001-01-01' else date '9999-12-31' end, case range when 0 then timestamp '0001-01-01 00:00:00' else timestamp '9999-12-31 23:59:59.999999' end, null from range(3);
-- end setup
-- check
select id, split_part(s, '-', 1), split_part(s, '-', 2), split_part(s, '-', -1), split_part(s, '-', k), split_part(s, '', k) from v order by id;
-- check
select id, lpad(s, 12, '*é'), rpad(s, 12, '*é'), lpad(s, abs(k)::int, 'x'), rpad(s, abs(k)::int, 'x'), left(s, k), right(s, k), repeat(s, k), reverse(s) from v order by id;
-- check
select id, substr(s, k), substr(s, 2, k), substr(s, k, 3), substr(s, -3, k), substring(s for 2) from v order by id;
-- check
select id, translate(s, 'abé-', 'xyz'), replace(s, 'é', 'ee'), replace(s, '-', ''), replace(s, s, 'all'), replace(s, '', 'x') from v order by id;
-- check
select id, trim(s, 'abcde '), ltrim(s, 'ab'), rtrim(s, '0123456789'), trim(both '-' from '-' || s || '--'), trim(leading 'a' from s), trim(s, left(s, 1)) from v order by id;
-- check
select id, ascii(s), unicode(s), ord(s), strlen(s), length(s), bit_length(s), hex(s), bin(s) from v order by id;
-- check
select id, chr((97 + abs(k))::int), chr((id + 200)::int), concat_ws('-', s, n, o, d), concat_ws(s, 'a', k, 'b'), concat(s, k, n), s || k from v order by id;
-- check
select id, md5(s), sha1(s), sha256(s), md5(repeat(s, 9)) from v order by id;
-- check
select id, hex(n), bin(k), to_base(abs(k), 2), to_base(id, 36, 4), to_base(id, (2 + abs(k))::int) from v order by id;
-- check
select id, levenshtein(s, 'a é-10-1'), levenshtein(s, reverse(s)), jaccard(coalesce(s, 'none') || 'é-', 'aé') from v order by id;
-- check
select id, starts_with(s, 'a'), s ^@ 'bb', prefix(s, left(s, 2)), suffix(s, right(s, 2)), ends_with(s, '1'), strpos(s, '-'), instr(s, 'é'), position('-' in s), contains(s, '1-') from v order by id;
-- check
select left(s, 1) p, count(*), max(split_part(s, '-', 2)), string_agg(right(s, 1), '' order by id) from v group by p order by p;
-- check
select split_part(s, '-', 1), lpad(s, 3, 'x'), md5(s), concat_ws(',', s, k), chr(n::int), trim(s, 'a'), levenshtein(s, s) from none;
-- check
select count(*), max(reverse(s)), min(concat_ws(',', s, k)) from none;
-- check
select id from v where split_part(s, '-', 3) = '3' and starts_with(s, 'a') order by id;
-- check
select split_part('a--b', '--', 2), split_part('aXXbXXc', 'XX', 3), split_part('é|ü|ß', '|', -2), split_part('abc', 'abcd', 1), split_part('abc', 'abc', 2);
-- check
select lpad(null, 3, 'x'), lpad('a', null, 'x'), lpad('a', 3, null), translate(null, 'a', 'b'), split_part('a', null, 1), concat_ws(null, 'a'), md5(null), left('a', null), repeat(null, 2), trim(null, 'a');
-- check
select typeof(n), typeof(f), typeof(m), typeof(s), typeof(d), typeof(t), typeof(o) from v where id = 100;
-- check
select chr(65), chr(8364), chr(129414), ascii('A'), ascii(''), ascii('é'), unicode('é'), unicode(''), ord('a'), ord('');
-- check
select chr(0);
-- check
select concat_ws(',', 'a', null, 'b'), concat_ws(',', null, null), concat_ws(null, 'a'), concat_ws('-', 1, 2.5, true), concat_ws(',', 'a');
-- check
select concat('a', null, 1), concat(null), concat('a');
-- check
select trim('xxhixx', 'x'), ltrim('xxhixx', 'x'), rtrim('xxhixx','x'), trim('xyhiyx', 'xy'), trim('hi', ''), trim('éhé', 'é');
-- check
select trim(both 'x' from 'xhix'), trim(leading 'x' from 'xhix'), trim(trailing 'x' from 'xhix'), trim(both from ' hi '), trim(from ' hi '), trim('x' from 'xhix'), trim(leading from '  a ');
-- check
select translate('hello', 'el', 'ip'), translate('hello', 'l', ''), translate('hello', 'lo', 'x'), translate('12345', '143', 'ax'), translate('aabb','aa','xy'), translate('é1','é','e');
-- check
select position('b' in 'abc'), strpos('abc','c'), instr('abc','d'), position('é' in 'aé'), position('' in 'abc'), instr('aéb','b');
-- check
select jaccard('duck','luck'), jaccard('a','b'), jaccard('aa','a');
-- check
select strlen('é'), length('é'), bit_length('é'), character_length('é'), char_length('é'), len('abc');
-- check
select hex('duck'), hex(255), to_hex(255), bin(5), to_binary(5), hex(-1), bin(0), hex(0), hex('é'), bin(-1);
-- check
select bin('a'), to_base(255, 16), to_base(5, 2, 8), to_base(35, 36);
-- check
select split_part('a-b-c', '-', 2), split_part('a-b-c', '-', -1), split_part('a-b-c', '-', 0), split_part('a-b-c', '-', 9), split_part('abc','',1), split_part('abc','',2), split_part('abc','',-1), split_part('a-b-c', '-', -4), split_part('', '-', 1);
-- check
select 'abc' ^@ 'ab', starts_with('abc','b'), prefix('abc','ab'), suffix('abc','bc'), ends_with('abc','bc'), contains('abc','b');
-- check
select md5('a'), md5(''), md5('duckdb is a nice database engine and this text is longer than one block of md5 input!');
-- check
select sha256('a'), sha1('a');
-- check
select repeat('ab', 3), repeat('ab', 0), repeat('ab', -1), reverse('héllo'), left('héllo', 2), right('héllo', 2), left('hello', -2), right('hello', -2), left('abc', 0), right('abc', 10);
-- check
select lpad('hi', 5, 'xy'), rpad('hi', 5, 'xy'), lpad('hello', 3, 'x'), lpad('é', 3, 'ñ'), lpad('hi', -1, 'x');
-- check
select replace('aaa', 'a', 'b'), replace('abc', '', 'x'), replace('abc', 'b', '');
-- check
select typeof(1::bigint), typeof('a'), typeof(1.5), typeof(null), typeof(1::double), typeof(date '2020-01-01'), typeof(true), typeof(timestamp '2020-01-01');
-- check
select lcase('AB'), ucase('ab'), substring('hello', -3, 2), substring('hello', 2), substr('hello', 0, 2), substr('hello', 2, -1), substring('hello' for 2);
-- check
select left(null, 1), concat_ws('x', 'a', 'b', null, ''), lpad(null, 3, 'x'), split_part(null, 'a', 1), translate('a', null, 'b');
-- check
select concat_ws(',', x, y) from (values ('a', null), (null, 1), (null, null)) t(x, y);
-- check
select concat_ws(x, 'p', 'q') from (values ('a'), (null)) t(x);
-- check
select levenshtein(null, 'a'), hex(null::varchar), bin(null::int), md5(null), chr(null), ascii(null);
-- check
select to_base(123456789, 7), to_base(5, 2, 0), to_base(0, 2), to_base(0, 2, 4);
-- check
select if(1 > 0, 1, 2.5), if('a' = 'b', 'x', null), if(null, 1, 2), if(0, 1, 2);
-- check
select substr('hello', 2, -1), substr('hello', 5, -2), substr('hello', -1, -2), substr('hello',1,-3), substr('hello', 0, -2), substr('héllo', 4, -2), substr('hello', 9, -3), substr('hello', 9, -5), substr('hello', -9, -3), substr('hello', -9, 6), substr('hello', -2, -9);
