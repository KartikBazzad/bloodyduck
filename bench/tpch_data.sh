#!/usr/bin/env bash
# Generates TPC-H data with DuckDB and loads it into both databases.
# Usage: bench/tpch_data.sh [SCALE]
set -e
cd "$(dirname "$0")/.."
sf="${1:-1}"
dir="data/tpch"
mkdir -p "$dir" bench/tpch
rm -f "$dir"/*.csv "$dir/tpch.duckdb" "$dir/tpch.bdb"
tables="region nation supplier customer part partsupp orders lineitem"
{
  echo "install tpch; load tpch; call dbgen(sf=$sf);"
  for t in $tables; do echo "copy $t to '$dir/$t.csv';"; done
} | duckdb -no-agent >/dev/null
# Whole numbers are BIGINT in both, the one integer type BloodyDuck has.
schema() {
cat <<'S'
create table region (r_regionkey bigint, r_name varchar, r_comment varchar);
create table nation (n_nationkey bigint, n_name varchar, n_regionkey bigint, n_comment varchar);
create table supplier (s_suppkey bigint, s_name varchar, s_address varchar, s_nationkey bigint, s_phone varchar, s_acctbal decimal(15,2), s_comment varchar);
create table customer (c_custkey bigint, c_name varchar, c_address varchar, c_nationkey bigint, c_phone varchar, c_acctbal decimal(15,2), c_mktsegment varchar, c_comment varchar);
create table part (p_partkey bigint, p_name varchar, p_mfgr varchar, p_brand varchar, p_type varchar, p_size bigint, p_container varchar, p_retailprice decimal(15,2), p_comment varchar);
create table partsupp (ps_partkey bigint, ps_suppkey bigint, ps_availqty bigint, ps_supplycost decimal(15,2), ps_comment varchar);
create table orders (o_orderkey bigint, o_custkey bigint, o_orderstatus varchar, o_totalprice decimal(15,2), o_orderdate date, o_orderpriority varchar, o_clerk varchar, o_shippriority bigint, o_comment varchar);
create table lineitem (l_orderkey bigint, l_partkey bigint, l_suppkey bigint, l_linenumber bigint, l_quantity decimal(15,2), l_extendedprice decimal(15,2), l_discount decimal(15,2), l_tax decimal(15,2), l_returnflag varchar, l_linestatus varchar, l_shipdate date, l_commitdate date, l_receiptdate date, l_shipinstruct varchar, l_shipmode varchar, l_comment varchar);
S
for t in $tables; do echo "copy $t from '$dir/$t.csv';"; done
}
echo "loading BloodyDuck"; schema | { time "${BLOODYDUCK:-./bin/bloodyduck}" "$dir/tpch.bdb"; }
echo "loading DuckDB"; schema | { time duckdb -no-agent "$dir/tpch.duckdb" >/dev/null; }
ls -l "$dir"/tpch.*
