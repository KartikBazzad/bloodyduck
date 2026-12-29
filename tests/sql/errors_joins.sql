create table a(k int, j int, x int); insert into a values (1,1,1),(2,2,2),(2,3,3),(null,2,4),(5,null,5),(null,null,6);
create table b(y int, j int, k int); insert into b values (10,2,2),(20,3,2),(30,null,1),(40,1,null),(50,9,9);
create table c(k double, w varchar); insert into c values (2,'two'),(9,'nine'),(1.5,'half'),(null,'none');
create table s(n varchar, x int); insert into s values ('a',1),('b',2),(null,3),('',4);
create table t(n varchar, y int); insert into t values ('b',1),('c',2),(null,3),('',4);
create table e as select * from b where y > 1000;
create table big as select range k, range % 7 v from range(5000);
create table wide as select range * 3 k, range % 5 w from range(5000);
-- end setup
-- check
select * from a full join b using (nope);
-- check
select * from a full join b using (x);
-- check
select * from a full join s using (k);
-- check
select * from a natural join s natural join (select 1 zz) z;
-- check
select * from s natural full join c;
-- check
select * from a natural cross join b;
-- check
select * from a join b on a.k = b.k natural join c;
-- check
select j from a full join b using (k);
-- check
select * from a full join (select 'x' k) q using (k);
-- check
select * from a natural join b on a.k = b.k;
-- check
select q.k from a full join b using (k);
select * from ((a);
select * from ();
select * from (((;
