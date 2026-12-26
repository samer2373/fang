"""Interleaved in-memory and durable timings, with the same pipe and JSON protocol."""
import json
import select
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
from test import build


def worker():
    db = sqlite3.connect(sys.argv[2], isolation_level=None, cached_statements=0)
    if sys.argv[2] != ":memory:":
        assert db.execute("pragma journal_mode=wal").fetchone()[0] == "wal"
        db.execute("pragma synchronous=full")
        assert db.execute("pragma synchronous").fetchone()[0] == 2
    for line in sys.stdin:
        if line.startswith("."):
            continue
        for statement in line.strip().split(";"):
            cursor = db.execute(statement)
            if cursor.description:
                print(json.dumps(cursor.fetchall(), separators=(",", ":")), flush=True)


def benchmark(sql, n, durable):
    values = ",".join(f"({i},{i%50},{i%113})" for i in range(n))
    setup = "create table t(id integer primary key,g integer,v integer);select 1"
    tasks = {
        "bulk insert": [f"insert into t values {values};select 1"],
        "200 point reads": [f"select v from t where id={i*997%n}" for i in range(200)],
        "20 ranges": [f"select sum(v) from t where id between {i*100} and {i*100+199}" for i in range(20)],
        "20 ordered limits": [f"select id,v from t where id between {i} and {n-i-1} order by id desc limit 10" for i in range(20)],
        "self join": ["select sum(a.v+b.v) from t a join t b on a.id=b.id"],
        "foreign key join": ["select sum(a.v+b.v) from t a join t b on a.g=b.id"],
        "group by": ["select g,count(*),sum(v) from t group by g order by g"],
    }
    if durable:
        tasks = {"20 synced inserts": [f"insert into t values({n+i},0,1);select 1" for i in range(20)]}
        setup = setup.replace(";select 1", f";insert into t values {values};select 1")
    samples = {name: [[], []] for name in tasks}

    for trial in range(8):
        paths = [str(sql.parent / f"{n}-{trial}-{side}.db") if durable else ":memory:" for side in range(2)]
        commands = [[sql, paths[0]], [sys.executable, __file__, "--worker", paths[1]]]
        procs = [subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
                 for cmd in commands]
        try:
            def request(proc, statement):
                proc.stdin.write(statement + "\n")
                proc.stdin.flush()
                assert select.select([proc.stdout], [], [], 5)[0], statement[:100]
                line = proc.stdout.readline()
                assert line, statement[:100]
                return line

            for proc in procs:
                assert json.loads(request(proc, ".json\n"+setup)) == [[1]]
            for name, statements in tasks.items():
                outputs = []
                for side in [trial % 2, 1-trial % 2]:
                    start = time.perf_counter_ns()
                    results = [request(procs[side], stmt) for stmt in statements]
                    elapsed = (time.perf_counter_ns()-start)/1e6
                    if trial:
                        samples[name][side].append(elapsed)
                    outputs.append([json.loads(x) for x in results])
                assert outputs[0] == outputs[1], name
            if durable:
                for proc in procs:
                    assert json.loads(request(proc, "select count(*) from t")) == [[n+20]]
        finally:
            for proc in procs:
                proc.stdin.close()
                proc.stdout.close()
                assert proc.wait() == 0
    print(n, "rows", "sync" if durable else "memory", "SQLite", sqlite3.sqlite_version, "median ms, 7 rounds after warmup, Fang / SQLite")
    for name, pair in samples.items():
        print(name, *(round(statistics.median(x), 3) for x in pair))


if __name__ == "__main__":
    if sys.argv[1] == "--worker":
        worker()
    else:
        # Use the working filesystem for durable runs, not a tmpfs /tmp.
        with tempfile.TemporaryDirectory(dir=".") as folder:
            sql = build(folder).resolve()
            for n in (3000, 100000):
                benchmark(sql, n, False)
                benchmark(sql, n, True)
