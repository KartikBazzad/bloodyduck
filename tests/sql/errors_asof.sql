create table p (sym text, t bigint); create table q (sym text, t bigint, id bigint);
-- end setup
-- check
select * from q asof join p on q.sym = p.sym;
-- check
select * from q asof join p on q.t >= p.t and q.id >= p.t;
-- check
select * from q asof join p on q.t >= p.t + q.id;
-- check
select * from q asof join p on q.t >= 5;
-- check
select * from q asof join p;
-- check
select * from q asof join p using (nope);
-- check
select * from q natural asof join p;
