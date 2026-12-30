-- check
set timezone = 'Mars/Base'; select 1;
set timezone = '../etc/passwd'; select 1;
set timezone = ''; select 1;
select timestamptz 'yesterday';
select timestamptz '2024-13-01';
select timestamptz '2024-01-01 10:00 Mars/Base';
select timestamp '2024-01-01' at time zone 'Mars';
select date '2024-01-01' + timestamptz '2024-01-01';
select timestamptz '2024-01-01'::int;
select timestamptz '2024-01-01' + 1;
select timestamptz '2024-01-01' * 2;
select sum(timestamptz '2024-01-01');
select time '10:00' at time zone 5;
select current_setting('colour');
