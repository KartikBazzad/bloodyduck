create table p (sym text, t bigint, px bigint);
insert into p values ('a', 1, 10), ('a', 5, 50), ('b', 3, 30), (null, 2, 99), ('a', null, 7), ('d', 1, 1);
create table q (sym text, t bigint, id bigint, px bigint);
insert into q values ('a', 0, 1, 1), ('a', 1, 2, 2), ('a', 4, 3, 3), ('a', 9, 4, 4), ('b', 2, 5, 5), ('b', 3, 6, 6), ('c', 5, 7, 7), (null, 5, 8, 8), ('a', null, 9, 9);
create table trades as select range id, 's' || (range * 7919 % 101) s, range * 7919 % 101 k, timestamp '2024-01-01' + interval (range * 6151 % 86400) second tm, range % 97 amount from range(30000);
create table prices as select 's' || (range * 7907 % 113) s, range * 7907 % 113 k, timestamp '2024-01-01' + interval (range * 3 + range % 2) second tm, range * 31 % 1000 / 10.0 price from range(28000);
-- end setup
-- check
select id, p.* from q asof join p on q.sym = p.sym and q.t >= p.t order by id;
-- check
select id, p.* from q asof left join p on q.sym = p.sym and q.t >= p.t order by id;
-- check
select id, p.* from q asof left join p on q.sym = p.sym and q.t > p.t order by id;
-- check
select id, p.* from q asof left join p on q.sym = p.sym and p.t >= q.t order by id;
-- check
select id, p.* from q asof left join p on q.sym = p.sym and q.t < p.t order by id;
-- check
select id, p.* from q asof left join p on p.t <= q.t and p.sym = q.sym order by id;
-- check
select * from q asof join p using (sym, t) order by id;
-- check
select * from q asof left join p using (t) order by id;
-- check
select * from q asof full join p using (sym, t) order by all;
-- check
select * from q asof right join p using (sym, t) order by all;
-- check
select id, p.t from q asof join p on q.t >= p.t order by id;
-- check
select id, p.t from q asof join p on q.sym = p.sym and q.t >= p.t and p.px > 10 order by id;
-- check
select id, p.t from q asof left join p on q.sym = p.sym and q.t >= p.t and p.px > 10 order by id;
-- check
select id, p.t from q asof left join p on q.sym = p.sym and q.t >= p.t and q.id > 2 order by id;
-- check
select id, p.t from q asof join p on q.sym = p.sym and q.t + 1 >= p.t * 2 order by id;
-- check
select id, p.t from q asof join p on q.sym <> p.sym and q.t >= p.t order by id;
-- check
select id, p.t from q asof left join p on q.t >= p.t and (p.px + q.id) % 2 = 0 order by id;
-- check
select id, p.t from q asof join p on q.sym = p.sym and q.t >= p.t join p z on z.t = p.t order by id;
-- check
select id, p.t, p.px from q asof right join p on q.sym = p.sym and q.t >= p.t order by id, p.t;
-- check
select id, p.t, p.px from q asof full join p on q.sym = p.sym and q.t >= p.t order by id, p.t;
-- check
select id, x.px from (select 1 id, date '2024-01-05' t) y asof join (select timestamp '2024-01-04 10:00' t, 5 px) x on y.t >= x.t;
-- check
select id, x.px from (select 1 id, 'nan'::double t union all select 2, 3.5) y asof join (select 3.25::double t, 5 px) x on y.t >= x.t order by id;
-- check
select id, x.sym from q asof join p x on q.sym >= x.sym order by id;
-- check
select count(*) from q asof left join p on q.sym = p.sym and q.t >= p.t where p.px > 20;
-- check
select id from q asof left join p on q.sym = p.sym and q.t >= p.t where q.id > 3 order by id;
-- check
select id, p.px from q asof left join (select * from p where false) p on q.sym = p.sym and q.t >= p.t order by id;
-- check
select id, p.px from (select * from q where false) q asof full join p on q.sym = p.sym and q.t >= p.t order by p.px;
-- check
select t.s, count(*), round(sum(amount * price), 3), min(p.tm) from trades t asof join prices p on t.s = p.s and t.tm >= p.tm group by t.s order by t.s;
-- check
select count(*), count(price), round(sum(price), 3) from trades t asof left join prices p on t.k = p.k and t.tm >= p.tm;
-- check
select count(*), count(price), round(sum(price), 3) from trades t asof left join prices p on t.k = p.k and t.tm < p.tm;
-- check
select count(*), count(price), round(sum(price), 3) from trades t asof left join prices p on t.tm >= p.tm;
-- check
select count(*), count(price), round(sum(price), 3) from trades t asof left join prices p on t.k = p.k and t.tm >= p.tm and (t.amount + floor(p.price)) % 7 = 0;
-- check
select count(*), count(t.id), round(sum(price), 3) from trades t asof right join prices p on t.k = p.k and t.tm >= p.tm;
-- check
select id, price from trades asof join prices using (s, tm) order by id limit 20;
-- check
select id, (select count(*) from q x asof join p on x.sym = p.sym and x.t >= p.t where x.id > q.id) n from q order by id;
