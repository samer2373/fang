# Starts the app with empty data and works in it like a page would: what it must refuse, thousands of changes compared with a
# model of the shop written in Python, and the plug pulled in between.
import http.client, json, os, random, signal, subprocess, sys, tempfile, csv, io
here = os.path.dirname(os.path.abspath(__file__)); fang = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else "fang"
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1; steps = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
r = random.Random(seed); tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
exe = os.path.join(tmp.name, "stock.exe"); subprocess.run([fang, "build", os.path.join(here, "main.fang"), "-o", exe], check=True, stderr=subprocess.DEVNULL)
app = conn = port = None
def start():
    global app, conn, port
    app = subprocess.Popen([exe, "--port", "0"], cwd=tmp.name, stdout=subprocess.PIPE, text=True)
    port = int(app.stdout.readline().strip().rsplit(":", 1)[1]); conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
def stop():
    conn.close(); app.kill(); app.wait(); app.stdout.close()
def call(path, body=None, **h):
    text = None if body is None else body if isinstance(body, str) else json.dumps(body)
    head = {"Content-Type": "application/json"} if text is not None else {}
    head.update({k.replace("_", "-"): v for k, v in h.items()})
    conn.request("GET" if text is None else "POST", path, None if text is None else text.encode(), head)
    a = conn.getresponse(); return a.status, a.read().decode("utf-8-sig"), a
def ok(path, body=None):
    code, text, _ = call(path, body); assert code == 200, (path, body, code, text); return json.loads(text)
def no(code, why, path, body=None, **h):
    c, text, _ = call(path, body, **h); assert c == code and why in text, (path, body, c, text)
def check():
    x = subprocess.run([exe, "--check"], cwd=tmp.name, capture_output=True, text=True); assert x.returncode == 0 and "everything adds up" in x.stdout, x
start()
try:
    # only this computer and only this page
    c, page, a = call("/"); assert c == 200 and "<title>Stock" in page and "script-src 'self'" in a.headers["Content-Security-Policy"]
    no(403, "on this computer", "/api/all", Host="evil.example")
    no(403, "on this computer", "/api/all", Host=f"evil.example:{port}")
    no(415, "application/json", "/api/orders", "customer=x", Content_Type="text/plain")
    for path in ("/api/nothing", "/api/orders/0/send", "/api/orders/-1/send", "/api/orders/1/2/3", "/api/orders/x/send", "/../main.fang"): no(404, "", path, {})
    no(400, "", "/api/orders", '{"customer":')
    assert ok("/api/all")["first"]
    no(409, "name of the shop", "/api/settings", {"shop": "  ", "currency": "EUR"}); no(409, "capital letters", "/api/settings", {"shop": "A", "currency": "eur"})
    ok("/api/settings", {"shop": "Käthe’s <Shop>", "currency": "EUR"})
    good = {"name": "Tube", "sku": "T-1", "price": "5.90", "cost": "", "low": "3", "stock": "10"}
    for change, why in (({"name": ""}, "name is missing"), ({"name": "x" * 121}, "too long"), ({"price": "x"}, "not an amount"), ({"price": "-1"}, "not an amount"), ({"stock": "1.5"}, "whole number"), ({"stock": "1000001"}, "whole number"), ({"name": "a\nb"}, "cannot be shown")): no(409, why, "/api/products", {**good, **change})
    ok("/api/products", good); no(409, "belongs to Tube", "/api/products", {**good, "sku": "t-1"})
    no(409, "at least one", "/api/orders", {"customer": "A", "note": "", "paid": False, "lines": []})
    no(404, "no such product", "/api/orders", {"customer": "A", "note": "", "paid": False, "lines": [{"product": 7, "qty": "1", "price": ""}]})
    # the model: product -> [stock, held, price], order -> [state, lines, paid]
    shop = {1: [10, 0, 590]}; orders = {}
    for i in range(2, 8):
        n = r.randrange(40); price = r.randrange(1, 9999); shop[i] = [n, 0, price]
        assert ok("/api/products", {"name": f"Thing {i}", "sku": f"X{i}", "price": f"{price / 100:.2f}", "cost": "1", "low": "5", "stock": str(n)})["id"] == i
    did = refused = 0
    for step in range(steps):
        kind = r.randrange(10)
        if kind < 3:
            lines = [(r.choice(list(shop)), r.randrange(1, 7)) for _ in range(r.randrange(1, 5))]; need = {}
            for p, q in lines: need[p] = need.get(p, 0) + q
            want = all(shop[p][0] - shop[p][1] >= q for p, q in need.items())
            code, text, _ = call("/api/orders", {"customer": f"Customer {step}", "note": "", "paid": step % 3 == 0, "lines": [{"product": p, "qty": str(q), "price": ""} for p, q in lines]})
            assert (code == 200) == want, (step, lines, shop, code, text)
            if want:
                o = json.loads(text); orders[o["id"]] = ["Open", lines, step % 3 == 0]; assert o["sum"] == sum(shop[p][2] * q for p, q in lines)
                for p, q in need.items(): shop[p][1] += q
        elif kind < 7:
            i = r.choice([*list(orders)[-12:], 999999]); act, to, frm = r.choice((("send", "Sent", "Open"), ("send", "Sent", "Open"), ("cancel", "Cancelled", "Open"), ("return", "Returned", "Sent")))
            have = orders.get(i); need = {}
            for p, q in have[1] if have else []: need[p] = need.get(p, 0) + q
            want = have and have[0] == frm and (to != "Sent" or all(shop[p][0] >= q for p, q in need.items()))
            code, text, _ = call(f"/api/orders/{i}/{act}", {}); assert (code == 200) == bool(want), (step, i, act, have, code, text)
            if want:
                have[0] = to
                for p, q in need.items():
                    if frm == "Open": shop[p][1] -= q
                    shop[p][0] += {"Sent": -q, "Returned": q}.get(to, 0)
        elif kind < 9:
            p = r.choice(list(shop)); k = r.choice(("Add", "Remove", "Count")); n = r.randrange(0, 30); now = shop[p][0]
            new = {"Add": now + n, "Remove": now - n, "Count": n}[k]; want = new >= 0 and (n > 0 or k == "Count")
            code, text, _ = call(f"/api/products/{p}/stock", {"kind": k, "amount": str(n), "note": ""}); assert (code == 200) == want, (step, k, n, now, code, text)
            if want: shop[p][0] = new
        else:
            i = r.choice([*list(orders)[-12:], 999999]); v = r.random() < .5; code, *_ = call(f"/api/orders/{i}/paid", {"paid": v}); want = i in orders; assert (code == 200) == want
            if want: orders[i][2] = v
        if want: did += 1
        else: refused += 1
        if step % 500 == 499:
            stop(); check(); start()                      # killed, not asked to stop
            a = ok("/api/all"); assert {p["id"]: [p["stock"], p["held"], p["price"]] for p in a["products"]} == shop
            assert [o["id"] for o in a["open"]] == [i for i, o in orders.items() if o[0] == "Open"]
            assert [o["id"] for o in a["unpaid"]] == [i for i, o in orders.items() if o[0] in ("Open", "Sent") and not o[2]]
    # pages of a long list, the search, and the tables
    seen = []; before = 0
    while True:
        a = ok(f"/api/orders?show=sent&before={before}"); seen += [o["id"] for o in a["rows"]]
        if not a["more"]: break
        before = seen[-1]
    assert seen == sorted((i for i, o in orders.items() if o[0] == "Sent"), reverse=True)
    some = next(iter(orders)); assert [o["id"] for o in ok(f"/api/orders?find=%23{some}")["rows"]] == [some]
    table = list(csv.reader(io.StringIO(call("/orders.csv")[1]))); assert len(table) == 1 + sum(len(o[1]) for o in orders.values())
    assert sum(round(float(t[9]) * 100) for t in table[1:]) == sum(shop[p][2] * q for o in orders.values() for p, q in o[1])
    table = list(csv.reader(io.StringIO(call("/history.csv")[1]))); assert sum(int(t[2]) for t in table[1:]) == sum(s[0] for s in shop.values())
    products = call("/products.csv")[1]; assert ok("/api/import", {"text": products}) == {"added": 0, "changed": len(shop)} and call("/products.csv")[1] == products
    no(409, "line 3", "/api/import", {"text": "name,price\nNew,1\nNew 2,x\n"}); assert len(ok("/api/all")["products"]) == len(shop)
    # invoices: the next number each time, never twice, and a credit note when the goods come back
    live = next(i for i, o in orders.items() if o[0] in ("Open", "Sent")); no(409, "address of the shop", f"/api/orders/{live}/invoice", {"address": ""})
    ok("/api/settings", {"shop": "Käthe’s <Shop>", "currency": "EUR", "address": "Quay 1\nHarbour", "tax": "19", "tax_name": "MwSt."})
    made = 0
    for i, o in list(orders.items()):
        code, text, _ = call(f"/api/orders/{i}/invoice", {"address": "Hill 2"}); assert (code == 200) == (o[0] in ("Open", "Sent")), (i, o, text)
        if code != 200: continue
        made += 1; x = json.loads(text); total = sum(shop_price * q for shop_price, q in ((shop[p][2], q) for p, q in o[1])); assert x["id"] == made and x["sum"] == total and x["tax"] == int(total * 1900 / 11900 + .5), x
        no(409, "already", f"/api/orders/{i}/invoice", {"address": ""})
        if made % 3 == 0:
            y = ok(f"/api/orders/{i}/{'cancel' if o[0] == 'Open' else 'return'}", {}); made += 1; assert y["credit"] == made; z = ok(f"/api/invoice?id={made}"); assert z["sum"] == -total and z["credits"] == x["id"]
        if made % 40 < 2: stop(); check(); start()
    table = list(csv.reader(io.StringIO(call("/invoices.csv")[1]))); assert [int(l[0]) for l in table[1:]] == list(range(1, made + 1))
    # people: nobody has to log in until the first one is added, who has to be an owner
    no(409, "has to be an owner", "/api/people", {"name": "Bo", "password": "12345678", "owner": False}); no(409, "8 to 200", "/api/people", {"name": "Bo", "password": "1234567", "owner": True})
    cookie = lambda a: a.headers["Set-Cookie"].split(";")[0]
    c, text, a = call("/api/people", {"name": "Ann", "password": "ann's secret", "owner": True}); assert c == 200 and "HttpOnly" in a.headers["Set-Cookie"], text
    ann = cookie(a); assert call("/")[0] == 200
    for path in ("/api/all", "/api/orders", "/api/invoices", "/orders.csv", "/invoices.csv"): no(401, "log in", path)
    for bad in ("stock=", "stock=x", "stock=" + "0" * 64, ann[:-1], "stock=%00"): no(401, "log in", "/api/all", Cookie=bad)
    no(401, "log in", "/api/people", {"name": "Eve", "password": "12345678", "owner": True}); no(401, "log in", "/api/settings", {"shop": "Eve", "currency": "EUR"})
    c, text, a = call("/api/people", {"name": "bo:b", "password": "bo's secret", "owner": False}, Cookie=ann); assert c == 200 and not a.headers["Set-Cookie"], text
    no(401, "wrong name", "/api/login", {"name": "ann", "password": "bo's secret"}); no(401, "wrong name", "/api/login", {"name": "nobody", "password": "none"}); no(401, "wrong name", "/api/login", {"name": "", "password": ""})
    c, text, a = call("/api/login", {"name": " Bo:B ", "password": "bo's secret"}); assert c == 200, text
    bo = cookie(a); d = json.loads(call("/api/all", Cookie=bo)[1]); assert d["me"] == {"name": "bo:b", "owner": False} and d["people"] == []
    for path, body in (("/api/settings", {"shop": "Bo", "currency": "EUR"}), ("/api/products", good), ("/api/products/1", good), ("/api/products/1/archive", {"archived": True}), ("/api/import", {"text": "name,price\nA,1\n"}), ("/api/people", {"name": "bo:b", "password": "12345678", "owner": True}), ("/api/people-remove", {"name": "Ann"})): no(403, "only an owner", path, body, Cookie=bo)
    assert json.loads(call("/api/products/1/stock", {"kind": "Count", "amount": "50", "note": ""}, Cookie=bo)[1])["stock"] == 50 and json.loads(call("/api/moves", Cookie=bo)[1])["rows"][0]["by"] == "bo:b"
    y = json.loads(call("/api/orders", {"customer": "Z", "note": "", "paid": False, "lines": [{"product": 1, "qty": "1", "price": ""}]}, Cookie=bo)[1]); assert y["by"] == "bo:b"
    assert call("/api/logout", {}, Cookie=bo)[0] == 200; no(401, "log in", "/api/all", Cookie=bo)
    # (side by side: one after the other they can take longer than the ten seconds on a busy computer)
    from concurrent.futures import ThreadPoolExecutor
    def guess(_):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=60); c.request("POST", "/api/login", json.dumps({"name": "Ann", "password": "guess"}), {"Content-Type": "application/json"})
        code = c.getresponse().status; c.close(); return code
    with ThreadPoolExecutor(8) as ex: codes = list(ex.map(guess, range(40)))
    assert 429 in codes, codes
    import time; time.sleep(11)
    bo = cookie(call("/api/login", {"name": "bo:b", "password": "bo's secret"})[2]); assert call("/api/all", Cookie=bo)[0] == 200
    assert call("/api/people", {"name": "bo:b", "password": "another one", "owner": False}, Cookie=ann)[0] == 200; no(401, "log in", "/api/all", Cookie=bo)      # a new password ends what was open
    no(409, "stay an owner", "/api/people-remove", {"name": "Ann"}, Cookie=ann); no(409, "stay an owner", "/api/people", {"name": "ann", "password": "12345678", "owner": False}, Cookie=ann)
    stop(); check(); start(); assert call("/api/all", Cookie=ann)[0] == 200                       # logins survive a restart
    raw = b"".join(open(os.path.join(tmp.name, "data", f), "rb").read() for f in os.listdir(os.path.join(tmp.name, "data"))); assert b"secret" not in raw and ann.split("=")[1].encode() not in raw
    stop(); x = subprocess.run([exe, "--forget-people"], cwd=tmp.name, capture_output=True, text=True); assert x.returncode == 0, x
    start(); assert ok("/api/all")["me"]["owner"] and not ok("/api/all")["guarded"]
    stop(); check()
    assert did > steps / 3 and refused > steps / 20
    print(f"all fine: {did} changes, {refused} refused, {len(orders)} orders")
finally:
    if app and app.poll() is None: app.kill(); app.wait()
