CREATE TABLE t (id BIGINT, a DECIMAL(15,2), b DECIMAL(4,3), c DECIMAL(9), d DECIMAL(2,2), n BIGINT, f DOUBLE, s VARCHAR, g VARCHAR);
INSERT INTO t VALUES
  (1, 123.45, 1.250, 7, .25, 3, 0.5, '12.345', 'x'),
  (2, -0.05, -9.999, -12, -.05, -4, 1.25, '-0.005', 'y'),
  (3, 0, 0, 0, 0, 0, 0, '0', 'x'),
  (4, NULL, 5.5, NULL, .99, 10, NULL, NULL, 'y'),
  (5, 9999999999999.99, 9.999, 999999999, -.99, 9000000000, 1e10, '1e3', 'z'),
  (6, 1, NULL, 1, .1, 1, 1, ' 1 ', NULL),
  (7, -123.45, 1.25, 7, .25, NULL, -2.5, '.5', 'z');
CREATE TABLE u (k DECIMAL(10,3), v VARCHAR);
INSERT INTO u VALUES (123.45, 'hit'), (1, 'one'), (0, 'zero'), (7, 'seven'), (-.05, 'small'), (0.001, 'none'), (NULL, 'null');
-- end setup
-- check
SELECT * FROM t ORDER BY id;
SELECT 1.5, .5, 1., 100.00, 0.001, -1.25, 007.50, -0.0;
SELECT 0.1 + 0.2, 0.1 + 0.2 = 0.3, 1.5 - 2.25, 1.5 * 2.25, 1.10 * 1.10, 7.5 % 2, -7.5 % 2, 7.5 % 0.7;
SELECT 7.5 / 2, 7.5 // 2, 1 / 3.0, 7e0 // 2, 7.5e0 // 2.5, -7e0 // 2;
SELECT id, a + b, a - b, a * b, a + n, a * n, n - a, a % b FROM t WHERE id NOT IN (2, 3, 5) AND b <> 0 ORDER BY id;
SELECT id, a + 1, 1 - d, a * (1 - d), a * (1 - d) * (1 + d), -a, -d, 2 * c FROM t ORDER BY id;
SELECT id, a + f, a * f, d / 2, a > f, f = d FROM t WHERE id <> 5 ORDER BY id;
SELECT id, a = 123.45, a = 123.450, a > 0, a >= 1, a < .001, a <> 1, 0 < a, a = n, n < b, c = 7.0, c = 7.5 FROM t ORDER BY id;
SELECT id FROM t WHERE a BETWEEN -0.05 AND 1.0 ORDER BY id;
SELECT id FROM t WHERE a > 123.449 ORDER BY id;
SELECT id FROM t WHERE a < -123.449 ORDER BY id;
SELECT id FROM t WHERE n > 2.5 ORDER BY id;
SELECT id FROM t WHERE n = 3.0 ORDER BY id;
SELECT id FROM t WHERE n >= -4.0 AND n < 1.01 ORDER BY id;
SELECT id FROM t WHERE n < 0.00000000000000001 ORDER BY id;
SELECT id FROM t WHERE a = '123.45' ORDER BY id;
SELECT id FROM t WHERE a = '123.449' ORDER BY id;
SELECT id FROM t WHERE a IN (1, 123.45, -0.05) ORDER BY id;
SELECT id FROM t WHERE a NOT IN (1, 123.45, -0.05) ORDER BY id;
SELECT id FROM t WHERE n IN (3.0, 9.5, 10) ORDER BY id;
SELECT id FROM t WHERE a = b OR b = d OR c > a ORDER BY id;
SELECT id FROM t WHERE a IS DISTINCT FROM 0 ORDER BY id;
SELECT id FROM t WHERE a ORDER BY id;
SELECT NOT 1.5, 1.5 AND true, CASE WHEN 0.0 THEN 1 ELSE 2 END;
SELECT id, a::BIGINT, b::BIGINT, d::BIGINT, a::VARCHAR, d::VARCHAR, a::DOUBLE, b::BOOLEAN, a::DECIMAL(20,4), b::DECIMAL(3,1), b::DECIMAL(4,0), a::DECIMAL(16,1) FROM t ORDER BY id;
SELECT id, s::DECIMAL(10,2), s::DECIMAL(7,3), s::DECIMAL(12), f::DECIMAL(14,1), n::DECIMAL(12,2) FROM t ORDER BY id;
SELECT id, TRY_CAST(a AS DECIMAL(4,1)), TRY_CAST(s AS DECIMAL(3,2)), TRY_CAST(n AS DECIMAL(3,2)), TRY_CAST(f AS DECIMAL(3,2)) FROM t ORDER BY id;
SELECT TRY_CAST('abc' AS DECIMAL(4,1)), TRY_CAST('' AS DECIMAL), TRY_CAST('1.2.3' AS DECIMAL), TRY_CAST('nan'::DOUBLE AS DECIMAL), TRY_CAST('999.95' AS DECIMAL(4,1));
SELECT 1.005::DECIMAL(4,2), 1.004::DECIMAL(4,2), -1.005::DECIMAL(4,2), '1.255'::DECIMAL(5,2), '1.5e2'::DECIMAL(5,1), '1500e-3'::DECIMAL(5,1), true::DECIMAL(3,1), 12::DECIMAL;
SELECT 2.5::BIGINT, 3.5::BIGINT, -2.5::BIGINT, 2.5e0::BIGINT, 0.125e0::DECIMAL(4,2), 0.375e0::DECIMAL(4,2), 2.5e0::DECIMAL(1,0), 1::NUMERIC(5,2), 1::DEC(5);
SELECT id, abs(a), abs(d), floor(a), ceil(a), floor(d), ceil(d), sign(a), round(a), round(b, 1), round(b, 5), round(d, 1), round(a, 0) FROM t ORDER BY id;
SELECT round(155.5, -1), round(155.5, -2), round(155.5, -3), round(-2.5), round(2.5), round(1.2345, 3), round(99.95, 1), round(b, -1) FROM t WHERE id = 1;
SELECT round(sqrt(2.25), 6), round(ln(2.5), 6), round(pow(1.5, 2.0), 6), round(exp(1.0), 6);
SELECT id, coalesce(a, 0), coalesce(a, b, 0), coalesce(c, 1.5), greatest(a, b), least(a, d, 1), nullif(a, 0), nullif(d, .250), coalesce(a, f) FROM t WHERE id <> 5 ORDER BY id;
SELECT id, CASE WHEN a > 1 THEN a ELSE 0 END, CASE WHEN a > 1 THEN b ELSE a END, CASE g WHEN 'x' THEN 1.5 WHEN 'y' THEN 2 END, CASE d WHEN .25 THEN 'quarter' ELSE 'other' END FROM t ORDER BY id;
SELECT sum(a), sum(b), sum(c), sum(d), min(a), max(a), min(d), max(b), count(a), count(DISTINCT b) FROM t;
SELECT avg(a), avg(b), avg(d) FROM t WHERE id <> 5;
SELECT round(stddev(b), 9), round(var_pop(b), 9), round(stddev_pop(d), 9), round(variance(a), 6) FROM t WHERE id <> 5;
SELECT g, sum(a), min(a), max(d), sum(a * (1 - d)), sum(a * (1 - d) * (1 + b)), sum(DISTINCT b), any_value(c) IS NULL FROM t WHERE id <> 5 GROUP BY g ORDER BY g;
SELECT a, count(*) FROM t GROUP BY a ORDER BY a;
SELECT d, b, count(*) FROM t GROUP BY d, b ORDER BY d DESC, b;
SELECT a > 0, sum(d) FROM t GROUP BY a > 0 HAVING sum(d) > 0.1 ORDER BY 2;
SELECT sum(a) FROM t WHERE id > 100;
SELECT sum(a) + 1, sum(a) * 2, sum(b) / count(b), sum(b) - avg(b) FROM t WHERE id < 5;
SELECT DISTINCT b FROM t ORDER BY b;
SELECT id, a FROM t ORDER BY a DESC NULLS LAST, id DESC LIMIT 4;
SELECT id, sum(a) OVER (ORDER BY id), lag(d) OVER (ORDER BY id), max(b) OVER (PARTITION BY g) FROM t WHERE id <> 5 ORDER BY id;
SELECT t.id, u.v FROM t JOIN u ON t.a = u.k ORDER BY id, v;
SELECT t.id, u.v FROM t JOIN u ON t.c = u.k ORDER BY id, v;
SELECT t.id, u.v FROM t JOIN u ON t.n = u.k ORDER BY id, v;
SELECT u.v, t.id FROM u LEFT JOIN t ON t.b = u.k ORDER BY v, id;
SELECT v FROM u WHERE k IN (SELECT a FROM t) ORDER BY v;
SELECT v FROM u WHERE k > (SELECT avg(b) FROM t) ORDER BY v;
SELECT v FROM u WHERE k = (SELECT max(c) FROM t WHERE c < 100) ORDER BY v;
SELECT x FROM (SELECT a AS x FROM t UNION SELECT b FROM t UNION SELECT 5.0) q ORDER BY x;
SELECT x FROM (SELECT d AS x FROM t INTERSECT SELECT b FROM t) q ORDER BY x;
SELECT x FROM (SELECT k AS x FROM u EXCEPT SELECT a FROM t) q ORDER BY x;
SELECT * FROM (VALUES (1.5, 1), (22.25, 2.5), (3, NULL)) v(p, q) ORDER BY p;
SELECT 'a' || 1.50, length((d)::VARCHAR), concat_ok FROM (SELECT .5 AS d, true AS concat_ok) q;
SELECT 1.5 = '1.5', 1.5 = '1.55', '2' > 1.5, 1.5 + NULL, NULL * 2.5;
SELECT 1.5 + '2.25';
SELECT nullif(1, 1.5e0), nullif(2, 2.0), nullif(1.50, '1.5'), nullif('a', 'b'), nullif(NULL, 1), nullif(2.50, 2.5);
SELECT 123456789012345678.9 + 1, 9999999999999999.0 * 9, 9000000000 * 1.5;
SELECT 12345678.12 * 1234567.12, 12345678.123456789 * 1.5, 0.000000001 * 0.000000001;
SELECT DATE '2024-01-31' + 1, 1.5::VARCHAR, 100.0 > 99, 1.0 IS NULL;
CREATE TABLE w AS SELECT id, a * 2 AS twice, 1.25 AS k FROM t; SELECT * FROM w ORDER BY id;
UPDATE t SET a = a + 0.015 WHERE id < 4; SELECT id, a FROM t ORDER BY id;
DELETE FROM t WHERE a > 100.0; SELECT id, a FROM t ORDER BY id;
INSERT INTO u VALUES (1.23456, 'cut'), ('2.5', 'text'), (3, 'whole'), (4.5e0, 'double'); SELECT * FROM u ORDER BY v;
