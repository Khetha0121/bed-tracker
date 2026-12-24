import os
import psycopg
from psycopg.rows import dict_row

def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)

def query(sql, params=()):
    with connect() as con:
        return con.execute(sql, params).fetchall()

def claims(metric=None):
    return query("""select source, as_of, metric, value, url, verified from claims
                    where %(m)s::text is null or metric = %(m)s order by metric, as_of""", {"m": metric})

def sites(status=None):
    return query("""select name, beds, status, source_url from
                      (select distinct on (key) * from scheme_rows order by key, id desc) s
                    where %(s)s::text is null or status = %(s)s order by name""", {"s": status})

def checks():
    out = [f"{r['name']}: missing bed count or unknown status" for r in query(
        """select name from scheme_rows where beds is null or beds <= 0
           or status not in ('open','under_construction','approved','proposed')""")]
    out += [f"{r['name']}: sources disagree on beds or status" for r in query(
        """select min(name) as name from scheme_rows group by key
           having count(distinct beds) > 1 or count(distinct status) > 1""")]
    n = query("select count(*) as n from claims where not verified")[0]["n"]
    if n:
        out.append(f"{n} figures not yet verified against the original source")
    return out
