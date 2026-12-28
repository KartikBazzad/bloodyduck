create table a as select range id, case when range % 7 = 0 then null else range % 250 end i from range(5000);
create table b as select case when range % 7 = 0 then null else range % 250 end i, range % 3 g from range(5000);
create table c as select range * 5 + 5 j, range k from range(40);
-- end setup
-- check
select count(*) from a where i not in (select i from b where i is null) and i in (select j from c);
-- check
select count(*) from a where i in (select j from c) and i not in (select i from b where i is null);
-- check
select count(*) from a where i not in (select i from b) and i in (select j from c);
-- check
select count(*) from a where i not in (select i from b where i > 100) and i in (select j from c);
-- check
select count(*) from a where i not in (select i from b where i > 100 or i is null) and i in (select j from c);
-- check
select count(*) from a where i not in (select i from b where i < 0) and i in (select j from c);
-- check
select count(*), sum(k) from a join c on a.i = c.j where a.i not in (select i from b where i is null);
-- check
select count(*), sum(k) from a join c on a.i = c.j where a.i not in (select i from b where i = 249);
-- check
select count(*), sum(k) from a join c on a.i = c.j where a.i not in (select i from b where i = 249 or i is null);
-- check
select count(*) from a where not exists (select 1 from b where b.i = a.i and b.i is null) and i in (select j from c);
-- check
select count(*) from a where not exists (select 1 from b where b.i = a.i and b.i > 100) and i in (select j from c);
-- check
select count(*) from (select id, i from a where i not in (select i from b where i is null)) x where i in (select j from c where k < 9);
-- check
select count(*) from a where i not in (select i from b where i = 3) and i in (select j from c) and i is not null;
