#!/usr/bin/env python3
"""pow, exp, logarithms and atan2 against exact arithmetic. usage: fuzz_math.py FANG COUNT [SEED]"""
import random,subprocess,sys,math,struct,tempfile,os
from decimal import Decimal as D,getcontext,Overflow,Underflow
getcontext().prec=45; getcontext().Emax=10**9; getcontext().Emin=-10**9
getcontext().traps[Overflow]=False; getcontext().traps[Underflow]=False
fang=os.path.abspath(sys.argv[1]); n=int(sys.argv[2]); r=random.Random(int(sys.argv[3]) if len(sys.argv)>3 else 1)
t=tempfile.mkdtemp(prefix="fang-math-")
open(t+"/m.fang","w").write('''fn main() {
    for line in read_stdin().lines() {
        let p = line.split(' ')
        let x = p[1].parse_float()!
        let y = p[2].parse_float()!
        print(match p[0] { "pow" => pow(x, y), "exp" => exp(x), "ln" => ln(x), "log2" => log2(x), "log10" => log10(x), else => atan2(x, y) })
    }
}
''')
def f(lo,hi): return math.ldexp(r.uniform(1,2),r.randint(lo,hi))
q=[]
for i in range(n):
    k=r.randrange(10)
    if k==0: q.append(("pow",float(r.randint(2,30)),float(r.randint(-300,300))))
    elif k==1: q.append(("pow",r.uniform(1,2),r.uniform(-1000,1000)))
    elif k==2: q.append(("pow",-r.uniform(.5,20),float(r.randint(-200,200))))
    elif k==3: q.append(("pow",f(-1022,1022),r.choice([.5,1.5,-.5,1/3,r.uniform(-1,1)])))
    elif k==4: q.append(("pow",f(-40,40),f(-6,5)*r.choice([1,-1])))
    elif k==5: q.append(("exp",r.uniform(-745,709),0.0))
    elif k==6: q.append((r.choice(["ln","log2","log10"]),r.choice([f(-1022,1023),r.uniform(.5,2),10.0**r.randint(-300,300),2.0**r.randint(-1000,1000)]),0.0))
    elif k==7: q.append(("pow",1+r.uniform(-1e-9,1e-9),f(20,38)))
    else: q.append(("atan2",f(-30,30)*r.choice([1,-1]),f(-30,30)*r.choice([1,-1])))
sp=[0.0,-0.0,1.0,-1.0,2.0,-2.0,3.0,-3.0,.5,-.5,math.inf,-math.inf,math.nan,1e300,-1e300]
q+=[(o,a,b) for o in ("pow","atan2") for a in sp for b in sp]
def exact(o,x,y):
    if o=="atan2": return math.atan2(x,y)
    if o=="pow":
        try: return math.pow(x,y) if not(x and y and math.isfinite(x) and math.isfinite(y)) else (D(abs(x)).ln()*D(y)).exp()*(-1 if x<0 and y%2==1 else 1) if x>0 or y==math.floor(y) else math.nan
        except (ValueError,OverflowError): return math.inf if x==0 and not(math.copysign(1,x)<0 and y%2==1) else -math.inf if x==0 else math.nan
    if o=="exp": return D(x).exp()
    return D(x).ln()/{"ln":1,"log2":D(2).ln(),"log10":D(10).ln()}[o]
bad=0
for mode in ("--dev","--release"):
    subprocess.run([fang,"build",mode,t+"/m.fang","-o",t+"/m"],check=True)
    out=subprocess.run([t+"/m"],input="".join(f"{o} {x!r} {y!r}\n" for o,x,y in q),capture_output=True,text=True).stdout.split()
    assert len(out)==len(q); worst={}
    for (o,x,y),g in zip(q,out):
        g=float(g); e=exact(o,x,y)
        if isinstance(e,D):
            fe=float(e)
            if math.isinf(fe) or fe==0 or math.isinf(g): u=0 if fe==g else 99
            else: u=abs(float((D(g)-e)/D(math.ulp(fe))))
        elif math.isnan(e) or math.isinf(e) or e==0: u=0 if repr(e)==repr(g) or math.isnan(e) and math.isnan(g) else 99
        else: u=abs(g-e)/math.ulp(e)
        if u>worst.get(o,(0,))[0]: worst[o]=(u,x,y,g,str(e)[:25])
    for o,w in worst.items():
        print(mode,o,*w)
        if w[0]>(4 if o=="atan2" else 1.0001 if o!="ln" else 1.5): bad+=1
sys.exit(bad>0)
