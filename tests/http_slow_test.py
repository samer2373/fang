#!/usr/bin/env python3
"""Slow and awkward uploads to a server built with Fang: right answers, flat memory, little work.
usage: http_slow_test.py FANG --dev|--release"""
import socket,subprocess,sys,time,os,random,tempfile
f=sys.argv[1]; d=tempfile.mkdtemp(prefix="fang-slow-")
open(d+"/echo.fang","w").write('''use "std/http"
use "std/crypto"
fn main() {
    let srv = must(listen(0))
    print("port {srv.port()}")
    flush()
    while true { scratch {
        let r = srv.next()
        r.text("{r.body.len} {hex(sha256(r.body))}")
    } }
}
''')
subprocess.run([f,"build",sys.argv[2],d+"/echo.fang","-o",d+"/echo"],check=True)
p=subprocess.Popen([d+"/echo"],stdout=subprocess.PIPE,text=True); port=int(p.stdout.readline().split()[1])
import hashlib
def cpu(): a=open(f"/proc/{p.pid}/stat").read().split(); return (int(a[13])+int(a[14]))/100
def rss(): return int([l for l in open(f"/proc/{p.pid}/status") if l.startswith("VmRSS")][0].split()[1])
def con(): s=socket.create_connection(("127.0.0.1",port)); s.settimeout(20); s.setsockopt(6,1,1); return s
def answer(s):
    b=b""
    while b"\r\n\r\n" not in b:
        x=s.recv(65536)
        if not x: return b
        b+=x
    h,b=b.split(b"\r\n\r\n",1); n=int(h.lower().split(b"content-length: ")[1].split(b"\r\n")[0])
    while len(b)<n: b+=s.recv(65536)
    return h.split(b"\r\n")[0]+b" "+b
def want(body): return b"HTTP/1.1 200 OK "+f"{len(body)} {hashlib.sha256(body).hexdigest()}".encode()
body=os.urandom(3000000); H=b"POST / HTTP/1.1\r\nHost: x\r\n"; r=random.Random(1); bad=0
def chunked(b,size):
    o=b""; i=0; parts=[]
    while i<len(b): n=size(); c=b[i:i+n]; parts.append(b"%x\r\n"%len(c)+c+b"\r\n"); i+=n
    return b"".join(parts)+b"0\r\n"+r.choice([b"\r\n",b"A: b\r\nC: d\r\n\r\n"])
for name,msg in [("length",H+b"Content-Length: 3000000\r\n\r\n"+body),("chunked",H+b"Transfer-Encoding: chunked\r\n\r\n"+chunked(body,lambda:r.randint(1,3000)))]:
    t,m=cpu(),rss(); s=con(); i=0; w=time.time()
    while i<len(msg): n=r.randint(1,2500); s.sendall(msg[i:i+n]); i+=n; time.sleep(0.0002)
    a=answer(s); ok=a==want(body) and rss()<40000 and cpu()-t<2; bad+=not ok
    print(name,"in small pieces:",ok,f"cpu {cpu()-t:.2f}s of {time.time()-w:.1f}s, memory {m} -> {rss()} KB")
# byte by byte, everything, several messages in a row
for k in range(60):
    msgs=[]; bodies=[]
    for j in range(3):
        b=os.urandom(r.randint(0,60)); bodies.append(b)
        msgs.append(r.choice([b"",b"\r\n"])+(H+b"Content-Length: %d\r\n\r\n"%len(b)+b if r.random()<.5 else H+b"Transfer-Encoding: chunked\r\n\r\n"+chunked(b,lambda:r.randint(1,20))))
    s=con(); m=b"".join(msgs); i=0
    while i<len(m): n=r.choice([1,1,2,5,40]); s.sendall(m[i:i+n]); i+=n; time.sleep(0.0001)
    got=b""; w=b"".join(want(b)[len(b"HTTP/1.1 200 OK "):] for b in bodies)
    s.settimeout(5)
    try:
        while got.count(b"HTTP/1.1 200")<3 or not got.endswith(w[-64:]): got+=s.recv(65536)
    except Exception as e: print("lost",k,e,got[-200:]); bad+=1
    for b in bodies:
        if want(b)[len(b"HTTP/1.1 200 OK "):] not in got: bad+=1; print("wrong",k)
# a body that is nearly all chunk headers must be refused, not waited for at full speed
s=con(); s.sendall(H+b"Transfer-Encoding: chunked\r\n\r\n"); t=cpu()
s.settimeout(5)
try:
    for i in range(400): s.sendall(b"1;"+b"x"*900+b"\r\na\r\n"*1); 
    for i in range(20): s.sendall((b"1;"+b"x"*1000+b"\r\na\r\n")*1000)
    a=answer(s); print("overhead:",a[:40]); bad+=b" 413 " not in a
except OSError as e: print("overhead: closed",e); bad+=1
# a refused upload: the reason must arrive although the client is still sending
s=con(); s.sendall(H+b"Content-Length: 20000000\r\n\r\n")
for i in range(200): s.sendall(b"x"*65536)
s.shutdown(socket.SHUT_WR); a=answer(s); print("too large:",a[:40]); bad+=b" 413 " not in a
print("many headers:",end=" "); s=con(); s.sendall(H+b"a: b\r\n"*9000+b"\r\n"); a=answer(s); print(a[:40]); bad+=b" 431 " not in a
t=cpu(); time.sleep(1); bad+=cpu()-t>.3; print(f"idle cpu {cpu()-t:.2f}s; memory {rss()} KB; wrong {bad}"); p.kill(); sys.exit(bad>0)
