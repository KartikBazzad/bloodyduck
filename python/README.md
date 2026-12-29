# BloodyDuck for Python

[BloodyDuck](https://kartikbazzad.github.io/bloodyduck/) is an analytical SQL database that runs inside your program, like
DuckDB. It is young, so keep your original data.

```python
import datetime
import bloodyduck, pandas

con = bloodyduck.connect("birds.db")    # or connect(), for a database in memory
con.execute("create table if not exists seen (species varchar, n int, day date)")
con.execute("insert into seen values (?, ?, ?)", ["teal", 4, datetime.date(2026, 1, 2)])

for species, total in con.execute("select species, sum(n) from seen where day > $since group by all", {"since": datetime.date(2026, 1, 1)}):
    print(species, total)

con.execute("from 'more.parquet'").df()       # a pandas DataFrame
con.execute("from 'more.json'").arrow()       # a pyarrow Table

df = pandas.DataFrame({"species": ["teal"], "lake": ["north"]})
con.execute("select * from seen join df using (species)")    # a query reads your DataFrames by their names
```

It needs Python 3.9 or newer, and no other packages. The [guide](https://github.com/KartikBazzad/bloodyduck/blob/main/docs/PYTHON.md)
has the rest.
