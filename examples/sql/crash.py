"""Kill during a transaction, its log append, or compaction and check recovery."""
import json
from pathlib import Path
import random
import subprocess
import tempfile
import time
from test import build


def exercise(sql, folder):
    rng = random.Random(2718)
    db = Path(folder) / "kill.db"
    subprocess.run([sql, db, "create table ledger(id integer primary key, v integer);"
                    "create table mirror(id integer primary key, v integer);"
                    "create table payload(id integer primary key, s text)"], check=True)
    acknowledged = set()
    recovered = set()
    growing = 0
    for round_no in range(100):
        p = subprocess.Popen([sql, db], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             text=True, bufsize=1)

        def send(stmt):
            p.stdin.write(stmt + "\n")
            p.stdin.flush()

        def stage(i):
            send(f"begin;insert into ledger values ({i},{2*i});"
                 f"insert into mirror values ({i},{-i});delete from payload;"
                 f"insert into payload values ({i},'{'x'*350000}')")
        try:
            send(".json")
            for j in range(2):
                i = round_no * 3 + j
                stage(i)
                send(f"commit;select {i}")
                assert json.loads(p.stdout.readline()) == [[i]]
                acknowledged.add(i)
                recovered.add(i)
            i = round_no * 3 + 2
            stage(i)
            send(f"select {i}")
            assert json.loads(p.stdout.readline()) == [[i]]
            size = db.stat().st_size
            send(f"commit;select {i}")
            if round_no % 3 == 0:
                time.sleep(rng.uniform(0, .001))
            else:
                deadline = time.monotonic() + .05
                while time.monotonic() < deadline:
                    if db.stat().st_size > size:
                        growing += 1
                        break
        finally:
            p.kill()
            p.wait()
        # Include acknowledgments already buffered in the pipe at SIGKILL.
        for line in p.stdout:
            assert json.loads(line) == [[i]]
            acknowledged.add(i)
        p.stdin.close()
        p.stdout.close()
        data = subprocess.run([sql, db], input=".json\nselect * from ledger order by id; "
                              "select * from mirror order by id; select id,length(s) from payload\n",
                              text=True, capture_output=True, check=True)
        ledger, mirror, payload = map(json.loads, data.stdout.splitlines())
        ids = {k for k, v in ledger}
        assert acknowledged <= ids and recovered <= ids <= recovered | {i}
        assert ledger == [[k, 2*k] for k in sorted(ids)]
        assert mirror == [[k, -k] for k in sorted(ids)]
        assert payload == [[max(ids), 350000]]
        recovered = ids
    print(f"100 SIGKILLs ({growing} triggered by log growth), {len(acknowledged)} acknowledged, "
          f"{len(recovered)} recovered, no lost acknowledgments or partial transactions")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=".") as folder:
        exercise(build(folder), folder)
