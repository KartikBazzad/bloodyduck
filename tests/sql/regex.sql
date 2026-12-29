create table t (i bigint, s varchar, p varchar, w varchar);
insert into t values (1,'mallard 12','l+','<\0>'),(2,'Anas crecca','(\w)(\w)','\2\1'),(3,null,'a','b'),(4,'été 🦆🦆','.','-'),(5,'',null,'x'),(6,'a.b.c','\.','\\'),(7,'x=1;y=22','(\w)=(\d+)',null),(8,E'one\ntwo','^\w+$','!');
-- end setup
-- check
select i, regexp_matches(s, p), regexp_full_match(s, p), regexp_extract(s, p), regexp_extract(s, p, 1), regexp_replace(s, p, w), regexp_replace(s, p, w, 'g') from t order by i;
select i, s ~ 'a', s !~ 'a', s ~* 'A', s !~* 'A', s ~~ '%a%', s !~~ '%a%', s ~~* '%A%', s !~~* '%A%' from t order by i;
select i, s similar to '\w+ \d+', s not similar to '.*' from t order by i;
select 'a' || 'b' ~ 'ab', not 'ab' ~ 'c', 'ab' ~ 'a' = true, 'ab' similar to 'a' || 'b', 'x' ~ 'x' and 'y' ~ 'y', ~1, 5 & ~1, 'ab' ~ '^' || 'a';
select i, regexp_replace(s, '(\w+)[ =](\w+)', '\2 \1'), regexp_replace(s, '\s', '', 'g'), regexp_replace(s, 'A', '_', 'gi') from t order by i;
select regexp_extract('HELLO', 'l+', 'i'), regexp_extract('HELLO', '(l)(l)', 2, 'i'), regexp_extract('abc', 'x', 0, 'k'), regexp_extract('abc', '(b)', 5), regexp_extract('abc', '(b)', null), regexp_matches('a.c', '.', 'l'), regexp_matches('abc', '.', 'l');
select regexp_matches(E'a\nb', 'a.b'), regexp_matches(E'a\nb', 'a.b', 's'), regexp_matches(E'a\nb', '^b'), regexp_matches(E'a\nb', '(?m)^b$'), regexp_matches(E'a\nb', 'a$', 'm');
select regexp_escape('a.b*c (d) é_1');
select 'x' ~ null, null ~ 'x', regexp_replace('a', 'a', null), regexp_extract(null, 'a'), 'a' similar to null;
select regexp_replace('aaa', 'a*?', 'x', 'g'), regexp_replace('baac', 'a*', 'x', 'g'), regexp_replace('héé', '', '-', 'g'), regexp_replace('a b', '\b', '|', 'g');
select regexp_matches(s, 'l') as m, count(*) from t group by 1 order by 1;
select count(*) from t where s ~ '[a-c]' and i > 1;
select i from t where s similar to '.*(🦆|\d)+' order by i;
select regexp_extract(s, '^\w+') as k, count(*) from (select s from t, range(3000) order by s) group by 1 order by 1;
select columns('^[is]$') from t order by all;
select columns('(.)') as 'col_\1' from t order by 1;
select max(columns('i|s')) from t;
select columns('[ip]') as x from t order by 1;
select * like 's%' from t order by all;
select * not similar to '[sp]' from t order by all;
select * exclude (i) ilike 'S' from t order by all;
select * ~ 'p|w' from t order by all;
select $$it's$$, $q$a $$ b$q$, E'tab\there', E'\x41\102\'q''', e'\\';
