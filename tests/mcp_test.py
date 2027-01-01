#!/usr/bin/env python3
"""std/mcp: messages of old and new clients, schemas, tools that print, fail and crash. usage: mcp_test.py FANG [--dev]"""
import json, os, subprocess, sys, tempfile
fang = os.path.abspath(sys.argv[1]); here = os.path.dirname(os.path.abspath(__file__)); t = tempfile.mkdtemp(prefix="fang-mcp-"); bad = []; n = 0
exe = f"{t}/mcp" + (".exe" if os.name == "nt" else "")
def ok(name, x, got=""):
    global n; n += 1
    if not x: bad.append(f"{name}: {str(got)[:600]}")
def build(*flags): subprocess.run([fang, "build", *sys.argv[2:], *flags, f"{here}/mcp.fang", "-o", exe], check=True, capture_output=True)
def talk(*msgs, tail="\n"):
    text = "\n".join(m if isinstance(m, str) else json.dumps(m) for m in msgs) + tail
    r = subprocess.run([exe], input=text, capture_output=True, text=True, encoding="utf-8", timeout=60)
    return [json.loads(l) for l in r.stdout.splitlines()], r
def req(i, method, **params): return {"jsonrpc": "2.0", "id": i, "method": method, "params": params}
def call(i, tool, **a): return req(i, "tools/call", name=tool, arguments=a)
M = "io.modelcontextprotocol/"; meta = {M + "protocolVersion": "2026-07-28", M + "clientCapabilities": {}}
build()
a, r = talk(req(0, "initialize", protocolVersion="2025-06-18", capabilities={}), {"jsonrpc": "2.0", "method": "notifications/initialized"}, req("x", "tools/list"), req(2, "ping"),
            req(3, "initialize", protocolVersion="1999-01-01"), req(4, "server/discover", _meta=meta), req(5, "tools/list", _meta={**meta, M + "protocolVersion": "1900-01-01"}),
            req(6, "tools/list", _meta={M + "protocolVersion": "2026-07-28"}), req(7, "no/such"), call(8, "nobody"), "nonsense", '{"jsonrpc":"2.0","id":[1],"method":"ping"}', '{"jsonrpc":"2.0","id":9,"result":{}}', "", req(10, "ping"), tail="")
ok("number of answers", [x["id"] for x in a] == [0, "x", 2, 3, 4, 5, 6, 7, 8, None, None, 10], a)
ok("old version", a[0]["result"]["protocolVersion"] == "2025-06-18" and a[0]["result"]["serverInfo"] == {"name": "test", "version": "1.0"}, a[0])
ok("unknown old version", a[3]["result"]["protocolVersion"] == "2025-11-25", a[3]); ok("ping", a[2]["result"] == {}, a[2])
d = a[4]["result"]; ok("discover", d["resultType"] == "complete" and "2026-07-28" in d["supportedVersions"] and d["cacheScope"] == "public" and d["ttlMs"] > 0 and d["_meta"][M + "serverInfo"]["name"] == "test", d)
ok("unknown new version", a[5]["error"]["code"] == -32022 and a[5]["error"]["data"]["requested"] == "1900-01-01" and "2026-07-28" in a[5]["error"]["data"]["supported"], a[5])
ok("codes", [x["error"]["code"] for x in (a[6], a[7], a[8], a[9], a[10])] == [-32602, -32601, -32602, -32700, -32600], a[6:11]); ok("end", r.returncode == 0 and r.stderr == "", r)
tools = a[1]["result"]["tools"]; s = tools[0]["inputSchema"]; p = s["properties"]
ok("hints", tools[0]["annotations"] == {"readOnlyHint": True, "openWorldHint": False} and "annotations" not in tools[1], tools[0])
ok("required", s["type"] == "object" and s["required"] == ["text", "tags"], s.get("required"))
ok("about", p["text"] == {"description": 'what to "look" for {really} \\ here', "type": "string"}, p["text"])
ok("numbers", p["limit"] == {"type": "integer", "minimum": 0, "maximum": 255, "default": 20} and p["small"] == {"type": "integer", "minimum": -32768, "maximum": 32767, "default": -3}, p)
ok("enum", p["kind"]["default"] == "Text" and p["kind"]["anyOf"][0] == {"type": "string", "enum": ["Text", "Code"]} and p["kind"]["anyOf"][1]["required"] == ["Size"] and p["kind"]["anyOf"][2]["properties"]["Range"]["minItems"] == 2, p["kind"])
ok("nested", p["tags"] == {"type": "array", "items": {"type": "string"}} and p["by"]["additionalProperties"] == {"type": "number"} and p["tree"]["properties"]["kids"] == {"type": "array", "items": {"type": "object"}} and p["extra"] == {"description": "anything"}, p)
ok("places", p["at"]["default"] == [1, 2.5] and p["four"]["maxItems"] == 4 and p["four"]["default"] == [False] * 4 and p["deep"] == {"type": "boolean"}, p["at"])
ok("no arguments", tools[1]["inputSchema"] == {"type": "object", "properties": {}, "additionalProperties": False}, tools[1])
try:
    import jsonschema; jsonschema.Draft202012Validator.check_schema(s); jsonschema.validate({"text": "a", "tags": ["b"], "kind": {"Range": [1, 2]}, "at": [3, 4.5]}, s)
except ImportError: pass
def text(x): return x["result"]["content"][0]["text"], x["result"]["isError"]
a, r = talk(call(1, "search", text="x", tags=["q"], limit=1, kind={"Range": [1, 2]}), call(2, "search", text="x", tags=[], limit=0), call(3, "search", tags=[]), call(4, "search", text="ä\n\"", tags=[], limit=300), call(5, "loud"))
ok("answer", text(a[0]) == ("x 2 Range(1, 2) [q]", False), a[0]); ok("error of a tool", text(a[1]) == ("limit is 0", True), a[1])
ok("missing argument", "missing field `text`" in text(a[2])[0] and text(a[2])[1], a[2]); ok("too large", "does not fit in u8" in text(a[3])[0], a[3])
ok("prints", text(a[4]) == ("1", False) and "looking for x\n" in r.stderr and "line 19999\n" in r.stderr, r.stderr[-200:])
# crashes; what was read already but not answered must not get lost
crash = call("c", "search", text="x", tags=[], limit=7); many = [call(i, "search", text="y" * 50, tags=[], limit=1) for i in range(300)]
again = os.name != "nt"
a, r = talk(crash, *many, crash, call("d", "deep"), req("z", "ping"))
ok("crash is answered", a[0]["id"] == "c" and a[0]["result"]["isError"] and "out of bounds" in r.stderr, a[0])
if again: ok("goes on", [x["id"] for x in a] == ["c", *range(300), "c", "d", "z"] and a[-2]["result"]["isError"] and r.returncode == 0, ([x["id"] for x in a][-5:], r.returncode, r.stderr[-300:]))
build("--allow", "none", "--env", "none"); a, r = talk(call(1, "search", text="x", tags=[], limit=1), crash, req(2, "ping"))
ok("locked", text(a[0])[0].startswith("x 2") and a[1]["result"]["isError"] and (len(a) == 2 and r.returncode == 101 or not sys.platform.startswith("linux")), (a, r.returncode, r.stderr[-300:]))
r = subprocess.run([fang, "new", "--mcp", f"{t}/made"], capture_output=True, text=True); r2 = subprocess.run([fang, "test", "main.fang"], cwd=f"{t}/made", capture_output=True, text=True)
ok("fang new --mcp", r.returncode == 0 and "3 passed" in r2.stdout, r2.stdout + r2.stderr)
print(f"mcp: {n - len(bad)} passed, {len(bad)} failed"); [print("  " + b) for b in bad]; sys.exit(1 if bad else 0)
