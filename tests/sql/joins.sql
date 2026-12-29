create table a(k int, j int, x int); insert into a values (1,1,1),(2,2,2),(2,3,3),(null,2,4),(5,null,5),(null,null,6);
create table b(y int, j int, k int); insert into b values (10,2,2),(20,3,2),(30,null,1),(40,1,null),(50,9,9);
create table c(k double, w varchar); insert into c values (2,'two'),(9,'nine'),(1.5,'half'),(null,'none');
create table s(n varchar, x int); insert into s values ('a',1),('b',2),(null,3),('',4);
create table t(n varchar, y int); insert into t values ('b',1),('c',2),(null,3),('',4);
create table e as select * from b where y > 1000;
create table big as select range k, range % 7 v from range(5000);
create table wide as select range * 3 k, range % 5 w from range(5000);
create table gaps as select case when range % 7 = 0 then null else range % 250 end i from range(5000);
-- end setup
-- check
select * from a full join b using (k);
-- check
select * from a full join b using (k, j);
-- check
select b.*, a.*, k from a full join b using (k);
-- check
select k, a.k, b.k, x, y from a full join b using (k) order by x, y;
-- check
select * from a natural full join b;
-- check
select * from a full join b on a.k = b.k;
-- check
select * from a full join c using (k);
-- check
select * from s full join t using (n);
-- check
select n, upper(n), x + y from s full join t using (n) where n >= '';
-- check
select * from a full join e using (k);
-- check
select * from e full join a using (k);
-- check
select k, count(*), sum(x), sum(y) from a full join b using (k) group by k order by k;
-- check
select * from a full join b using (k) full join c using (k);
-- check
select * from a full join b using (k) where k = 2;
-- check
select * from a full join b using (k) where a.k is null;
-- check
select sum(k), count(k), count(*), sum(v), sum(w), count(big.k), count(wide.k) from big full join wide using (k);
-- check
select sum(k), sum(v), sum(w) from big full join wide using (k) where k % 2 = 0 and k > 100;
-- check
select * from a right join b using (k);
-- check
select * from a right join b using (k, j);
-- check
select b.*, a.*, k from a right join b using (k);
-- check
select k, a.k, b.k, x, y from a right join b using (k) order by x, y;
-- check
select * from a natural right join b;
-- check
select * from a right join b on a.k = b.k;
-- check
select * from a right join c using (k);
-- check
select * from s right join t using (n);
-- check
select n, upper(n), x + y from s right join t using (n) where n >= '';
-- check
select * from a right join e using (k);
-- check
select * from e right join a using (k);
-- check
select k, count(*), sum(x), sum(y) from a right join b using (k) group by k order by k;
-- check
select * from a right join b using (k) right join c using (k);
-- check
select * from a right join b using (k) where k = 2;
-- check
select * from a right join b using (k) where a.k is null;
-- check
select sum(k), count(k), count(*), sum(v), sum(w), count(big.k), count(wide.k) from big right join wide using (k);
-- check
select sum(k), sum(v), sum(w) from big right join wide using (k) where k % 2 = 0 and k > 100;
-- check
select * from a left join b using (k);
-- check
select * from a left join b using (k, j);
-- check
select b.*, a.*, k from a left join b using (k);
-- check
select k, a.k, b.k, x, y from a left join b using (k) order by x, y;
-- check
select * from a natural left join b;
-- check
select * from a left join b on a.k = b.k;
-- check
select * from a left join c using (k);
-- check
select * from s left join t using (n);
-- check
select n, upper(n), x + y from s left join t using (n) where n >= '';
-- check
select * from a left join e using (k);
-- check
select * from e left join a using (k);
-- check
select k, count(*), sum(x), sum(y) from a left join b using (k) group by k order by k;
-- check
select * from a left join b using (k) left join c using (k);
-- check
select * from a left join b using (k) where k = 2;
-- check
select * from a left join b using (k) where a.k is null;
-- check
select sum(k), count(k), count(*), sum(v), sum(w), count(big.k), count(wide.k) from big left join wide using (k);
-- check
select sum(k), sum(v), sum(w) from big left join wide using (k) where k % 2 = 0 and k > 100;
-- check
select * from a inner join b using (k);
-- check
select * from a inner join b using (k, j);
-- check
select b.*, a.*, k from a inner join b using (k);
-- check
select k, a.k, b.k, x, y from a inner join b using (k) order by x, y;
-- check
select * from a natural inner join b;
-- check
select * from a inner join b on a.k = b.k;
-- check
select * from a inner join c using (k);
-- check
select * from s inner join t using (n);
-- check
select n, upper(n), x + y from s inner join t using (n) where n >= '';
-- check
select * from a inner join e using (k);
-- check
select * from e inner join a using (k);
-- check
select k, count(*), sum(x), sum(y) from a inner join b using (k) group by k order by k;
-- check
select * from a inner join b using (k) inner join c using (k);
-- check
select * from a inner join b using (k) where k = 2;
-- check
select * from a inner join b using (k) where a.k is null;
-- check
select sum(k), count(k), count(*), sum(v), sum(w), count(big.k), count(wide.k) from big inner join wide using (k);
-- check
select sum(k), sum(v), sum(w) from big inner join wide using (k) where k % 2 = 0 and k > 100;
-- check
select * from a full outer join b using (k);
-- check
select * from a full outer join b using (k, j);
-- check
select b.*, a.*, k from a full outer join b using (k);
-- check
select k, a.k, b.k, x, y from a full outer join b using (k) order by x, y;
-- check
select * from a natural full outer join b;
-- check
select * from a full outer join b on a.k = b.k;
-- check
select * from a full outer join c using (k);
-- check
select * from s full outer join t using (n);
-- check
select n, upper(n), x + y from s full outer join t using (n) where n >= '';
-- check
select * from a full outer join e using (k);
-- check
select * from e full outer join a using (k);
-- check
select k, count(*), sum(x), sum(y) from a full outer join b using (k) group by k order by k;
-- check
select * from a full outer join b using (k) full outer join c using (k);
-- check
select * from a full outer join b using (k) where k = 2;
-- check
select * from a full outer join b using (k) where a.k is null;
-- check
select sum(k), count(k), count(*), sum(v), sum(w), count(big.k), count(wide.k) from big full outer join wide using (k);
-- check
select sum(k), sum(v), sum(w) from big full outer join wide using (k) where k % 2 = 0 and k > 100;
-- check
select * from a right outer join b using (k);
-- check
select * from a right outer join b using (k, j);
-- check
select b.*, a.*, k from a right outer join b using (k);
-- check
select k, a.k, b.k, x, y from a right outer join b using (k) order by x, y;
-- check
select * from a natural right outer join b;
-- check
select * from a right outer join b on a.k = b.k;
-- check
select * from a right outer join c using (k);
-- check
select * from s right outer join t using (n);
-- check
select n, upper(n), x + y from s right outer join t using (n) where n >= '';
-- check
select * from a right outer join e using (k);
-- check
select * from e right outer join a using (k);
-- check
select k, count(*), sum(x), sum(y) from a right outer join b using (k) group by k order by k;
-- check
select * from a right outer join b using (k) right outer join c using (k);
-- check
select * from a right outer join b using (k) where k = 2;
-- check
select * from a right outer join b using (k) where a.k is null;
-- check
select sum(k), count(k), count(*), sum(v), sum(w), count(big.k), count(wide.k) from big right outer join wide using (k);
-- check
select sum(k), sum(v), sum(w) from big right outer join wide using (k) where k % 2 = 0 and k > 100;
-- check
select * from a full join b using (k) join c using (k);
-- check
select * from c left join (a full join b using (k)) using (k);
-- check
select * from a natural join b natural join c;
-- check
select * from (select k, x from a) p full join (select k, y from b) q using (k) order by k, x, y;
-- check
select k from a full join b using (k) union all select k from a right join b using (k);
-- check
select distinct k from a full join b using (k);
-- check
select * from a full join b using (k), s where s.x = k;
-- check
select * from a full join b using (k) where k in (select k from c);
-- check
select k, row_number() over (order by k, x, y) from a full join b using (k);
-- check
select * from a semi join b using (k);
-- check
select * from a natural semi join c;
-- check
select * from a natural anti join c;
-- check
select k as key, * from a full join b using (k);
-- check
select count(*) from gaps where i not in (select i from gaps where i is null) and i in (select y from b);
-- check
select count(*) from gaps where i not in (select i from gaps where i is null or i > 100) and i in (select y from b);
-- check
select count(*) from gaps where i not in (select i from gaps where i > 100) and i in (select y from b);
-- check
select count(*) from gaps where i not in (select i from gaps) and i in (select y from b);
create table one as select 1 x; select * from (one);
create table one as select 1 x; select * from ((one));
create table one as select 1 x; select * from (one cross join one b);
create table one as select 1 x; select * from ((one cross join one b));
create table one as select 1 x; select * from ((one cross join one b) join one c on one.x = c.x);
create table one as select 1 x; select * from (((one cross join one b)) join one c on one.x = c.x);
create table one as select 1 x; select * from (((select 1 y)));
create table one as select 1 x; select * from (((select 1 y) union select 2)) order by 1;
create table one as select 1 x; select * from (((select 1 y) t cross join one));
create table one as select 1 x; select * from ((((select 1 y) union select (2)+1) union all select 7)) order by 1;
create table one as select 1 x; select * from ((select 1 y) order by y);
create table one as select 1 x; select * from ((select 1 y) t join one on t.y = one.x);
create table one as select 1 x; select t.y, one.x from ((select 1 y) as t left join (one) on t.y = one.x), ((values (5)) v(z) cross join one b);
create table one as select 1 x; select * from ((one left join one b on one.x = b.x) left join (one c join one d on c.x = d.x) on b.x = d.x);
create table one as select 1 x; select * from ((values (1), (2)) limit 1);
create table one as select 1 x; select * from ((one));
