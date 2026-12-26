"""Deterministic differential and shell tests. Run with ./fang as argument."""
import json
import math
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import tempfile


def build(folder):
    sql = Path(folder) / "sql"
    subprocess.run([sys.argv[1], "build", "--release", str(Path(__file__).with_name("main.fang")),
                    "-o", sql], check=True)
    return sql


def same(a, b):
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        return a is not None and b is not None and math.isclose(a, b, abs_tol=1e-10)
    return a == b


def differential(sql):
    rng = random.Random(9173)
    choose = rng.choice
    ref = sqlite3.connect(":memory:", isolation_level=None)
    lines = [".json"]
    expected = []
    cases = []
    rows = 0

    def run(stmt):
        cursor = ref.execute(stmt)
        lines.append(stmt)
        if cursor.description:
            cases.append((trial, stmt))
            expected.append([list(r) for r in cursor])

    def val(options):
        x = choose(options)
        return "NULL" if x is None else str(x)

    for trial in range(1000):
        for table in ("a", "b"):
            columns = ["id integer primary key", "x integer", "y real", "s text", "ok boolean"]
            rng.shuffle(columns)
            columns += [f"z{k} {choose(['text','integer','boolean','real'])}" for k in range(rng.randrange(5))]
            run(f"create table {table} ({','.join(columns)})")
            values = []
            for i in range(rng.randrange(1, 18)):
                x = val([None, None, -1, 0, 1, 2, 3, 4, 5])
                y = val([None, rng.randrange(-40, 50) / 4])
                s = val([None, "''", "'B'", "'aa'", "'aBc'", "'d''Art'", "'a,b'"])
                ok = val([None, 0, 1])
                values.append(f"({i},{x},{y},{s},{ok})")
            rows += len(values)
            run(f"insert into {table}(id,x,y,s,ok) values " + ",".join(values))
        run("create index ax on a(x)")
        n = rng.randrange(6)
        m = rng.randrange(n, 9)
        predicates = [f"x {choose(['=', '<>', '<', '>=', '<=', '>'])} {n}",
                      f"x between {n} and {m}", f"x in (null,{n},{m})",
                      "s like " + choose(["'a%'", "'_%b%'", "'%a_'", "'__'"]),
                      "y is null", "ok", "not ok", "s is not null", "x not in (3,4)"]
        def pred():
            return f"({choose(predicates)}) {choose(['and','or'])} ({choose(predicates)})"
        funcs = ["abs(x)", "length(s)", "upper(s)", "coalesce(x,7)", "nullif(x,1)",
                 "lower(s)||'!'", "substr(s,2,2)", "round(y,1)", "x+y*2", "x/2", "x%2",
                 f"case when {pred()} then s else 'x' end", f"not ({pred()})"]
        run(f"select id,{','.join(rng.sample(funcs, 4))} from a where {pred()} order by id")
        run(f"select id,x from a where {choose(predicates[:2])} order by x desc,id")
        run(f"select distinct x,s from a order by x,s limit {m} offset {n}")
        run(f"select x,count(*),count(distinct s),sum(distinct y),avg(y),min(s),max(id) "
            f"from a group by x having count(*)>{n%3} order by x")
        run(f"select count(x),sum(x),min(y),max(s),avg(distinct x) from a where {pred()}")
        join = choose(["inner", "left"])
        k = choose(["x", "id", "s", "ok"])
        run(f"select a.id,b.id,b.s from a {join} join b on b.{k}=a.{k} order by 1,2")
        run(f"select a.x,count(b.id) as hits from a left join b on a.x=b.x group by a.x order by hits desc,a.x")
        run(f"select id from a where x in (select x from b where {pred()}) order by id")
        run("select id from a where y>(select avg(y) from b) order by id")
        run("begin")
        run(f"update a set x=x+1,y=x where {pred()}")
        run(f"delete from a where {pred()}")
        run(f"select id,x,y,s,ok from a where x between {n} and {m} order by id")
        run("rollback" if trial % 2 == 0 else "commit")
        run("select id,x,y,s,ok from a order by id desc limit 8 offset 1")
        run(f"select id from a where id between {n} and {m} order by id desc limit 3")
        run("select a.id,(select count(*) from b where b.x=a.x) from a order by a.id")
        run("select id from a where exists (select 1 from b where b.id=a.x) order by id")
        run("select id from a where x not in (select x from b where b.id<a.id) order by id")
        run("drop table a")
        run("drop table b")

    proc = subprocess.run([sql, ":memory:"], input="\n".join(lines)+"\n", capture_output=True,
                          text=True, timeout=45)
    got = proc.stdout.splitlines()
    for i, line in enumerate(got):
        actual = json.loads(line)
        assert same(actual, expected[i]), (cases[i], actual, expected[i], proc.stderr[:400])
    assert proc.returncode == 0 and not proc.stderr and len(got) == len(expected), (
        len(got), len(expected), proc.stderr[:500])
    print(f"{len(got)} SELECTs matched SQLite {sqlite3.sqlite_version}, 2000 generated tables, {rows} inserted rows")


def shell(sql, folder):
    db = Path(folder) / "check.db"
    def call(stmt, ok=True):
        r = subprocess.run([sql, db, stmt], text=True, capture_output=True)
        assert r.returncode == (0 if ok else 1), (stmt, r.stderr)
        return r.stdout if ok else r.stderr

    call("create table t(id integer primary key,x integer unique,s text not null, ok boolean)")
    call("insert into t values " + ",".join(f"({i},{i},'a,b',true)" for i in range(400)))
    call("create index by_s on t(s)")
    assert "INDEX by_s" in call("explain select * from t where s='a,b'")
    assert "HASH LEFT" in call("explain select * from t a left join t b on a.s=b.s")
    assert "IDENTITY" in call("explain select * from t a join t b on a.id=b.id")
    assert "REUSE BUILD" in call("explain select * from t a join t b on a.id=b.x join t c on b.id=c.x")
    assert call("select count(*) from t where s='a,b'").splitlines()[-1].strip() == "400"
    assert "duplicate" in call("insert into t values (401,500,'a',1),(402,0,'b',0)", False)
    call("update t set x=0", False)
    call("update t set ok=3", False)
    call("update t set s=null", False)
    call("select bad from t where false", False)
    call("begin; drop table t; rollback")
    call("begin;delete from t;insert into t values (1,null,'z',0);rollback")
    assert "400" in call("select count(*) from t")
    path = Path(folder) / "out.csv"
    path.write_text(call(".export t"))
    call("begin;delete from t;commit")
    call(f".import t {path}")
    assert path.read_text() == call(".export t")
    assert "by_s" in call(".schema")
    path.write_text('id,x,s,ok\n501,501,"unfinished')
    assert "malformed CSV" in call(f".import t {path}", False)
    assert "INDEX t.id" in call("explain select id from t where s='a,b' and id=300")
    assert "300" in call("select id from t where id=300")
    assert "399" in call("select id from t where id>398")
    print("constraints, plans, DDL/DML rollback, disk reopen and CSV round trip passed")


def persisted_trees(sql, folder):
    # Every batch reopens the DB. Descending range walks across leaf links
    # check that fence changes and predecessor fixes reached the same batch.
    db = Path(folder) / "trees.db"
    ref = sqlite3.connect(":memory:", isolation_level=None)
    rng = random.Random(991)
    ids = list(range(-1500, 1500))
    rng.shuffle(ids)
    lines = ["create table t(id integer primary key,x integer unique,k integer)",
             "create index by_k on t(k)", "insert into t values " +
             ",".join(f"({i},{-i},{i%11})" for i in ids)]
    for batch in range(12):
        if batch:
            lines = ["begin"]
            for i in ids[(batch-1)*250:batch*250]:
                lines.append(f"update t set k=k+10 where x={-i}")
                lines.append(f"delete from t where id={i}")
            lines.append("rollback" if batch == 5 else "commit")
        lines.extend(["select id,x,k from t order by x desc",
                      "select id from t where k=5 order by id",
                      "select x from t where x between -400 and 400 order by x desc limit 130",
                      "select id from t where id > -501 order by id limit 70",
                      "select count(*) from t a join t b on a.id=b.x join t c on b.id=c.x"])
        expected = []
        for line in lines:
            result = ref.execute(line)
            if result.description:
                expected.append([list(r) for r in result])
        run = subprocess.run([sql, db], input=".json\n"+"\n".join(lines)+"\n",
                             text=True, capture_output=True, check=True, timeout=10)
        assert not run.stderr and list(map(json.loads, run.stdout.splitlines())) == expected, (
            batch, run.stderr[:400])
    print("60 additional comparisons after shuffled inserts, deletes, updates, rollback and reopen passed")


def long_session(sql):
    lines = ".json\ncreate table t(x integer primary key);insert into t values(1)\n"
    lines += "select x from t where x=1\n" * 20000
    p = subprocess.run([sql, ":memory:"], input=lines, env=dict(os.environ, FANG_MEMORY="32"),
                       capture_output=True, text=True, check=True)
    assert p.stdout == "[[1]]\n" * 20000 and not p.stderr
    print("20000 consecutive point queries under a 32 MB Fang arena limit passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        exe = build(folder)
        shell(exe, folder)
        differential(exe)
        persisted_trees(exe, folder)
        long_session(exe)
