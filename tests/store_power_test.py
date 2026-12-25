#!/usr/bin/env python3
"""What would a power cut leave? Records what the store does to a full disk, then rebuilds the file as it could be found after
a cut at random moments: nothing that was synced may be missing, unless the store says that the file is damaged.
usage: store_power_test.py FANG SEED MOMENTS   (needs strace)"""
import re,subprocess,os,random,sys,shutil,time,signal,tempfile
if not os.environ.get('IN'):
    if not shutil.which('strace') or subprocess.run(['unshare','-Urm','true'],capture_output=True).returncode: print('skipped: needs strace and small disks'); sys.exit(0)
    work=tempfile.mkdtemp(prefix='.power-',dir=os.path.dirname(os.path.abspath(sys.argv[1])))
    try:
        subprocess.run([sys.argv[1],'build','--release',os.path.join(os.path.dirname(os.path.abspath(__file__)),'store_full.fang'),'-o',f'{work}/s'],check=True)
        sys.exit(subprocess.run(['unshare','-Urm','--kill-child','-pf',sys.executable,sys.argv[0],work,*sys.argv[2:]],env={**os.environ,'IN':'1'}).returncode)
    finally: shutil.rmtree(work,ignore_errors=True)
seed=int(sys.argv[2]); T0=time.time(); r=random.Random(seed); H=sys.argv[1]; D=f'{H}/p'; os.makedirs(f'{D}/d')
subprocess.run(['mount','-t','tmpfs','-o','size=3m','x',f'{D}/d'],check=True)
P=subprocess.Popen(['strace','-o',f'{D}/tr','-xx','-s','3000000','-e','trace=write,fallocate,fdatasync,fsync,pwrite64,ftruncate,rename',f'{H}/s','run',f'{D}/d/b.db',str(seed)],stdout=subprocess.DEVNULL,start_new_session=True)
while os.path.getsize(f'{D}/tr')<60e6 if os.path.exists(f'{D}/tr') else True:
    time.sleep(.01)
    if P.poll() is not None: break
os.killpg(P.pid,signal.SIGKILL); P.wait()
L=[];pos=0
for l in open(f'{D}/tr'):
    m=re.match(r'(\w+)\((.*)\)\s+= (-?\d+)',l)
    if not m or int(m[3])<0: continue
    f,a=m[1],m[2]; by=lambda: bytes.fromhex(a.split('"')[1].replace('\\x',''))
    if f=='write' and a.startswith('3,'): d=by()[:int(m[3])]; L.append(('w',pos,d)); pos+=len(d)
    elif f=='pwrite64': L.append(('w',int(a.rsplit(',',1)[1]),by()))
    elif f=='fallocate' and 'PUNCH' in a: o,n=a.split(',')[2:4]; L.append(('p',int(o),int(n)))
    elif f in('fdatasync','fsync'): L.append(('s',))
    elif f in('rename','ftruncate'): break       # a rewrite into a new file: another mechanism
os.remove(f'{D}/tr')
sq=[i for i,o in enumerate(L) if o[0]=='p' or o[0]=='w' and o[1]==8 and i>5]
print(seed,'operations',len(L),'steps that give room back',sum(o[0]=='p' for o in L),'bytes',pos,round(time.time()-T0,1),'s',flush=True)
pts=sorted({min(max(r.choice(sq)+r.randint(-4,4),1),len(L)) for _ in range(int(sys.argv[3]))}|{r.randrange(1,len(L)) for _ in range(15)})
base=os.open(f'{D}/base',os.O_RDWR|os.O_CREAT); done=0
import ctypes; C=ctypes.CDLL(None,use_errno=True)
def put(fd,o):
    if o[0]=='w': os.pwrite(fd,o[2],o[1])
    elif o[0]=='p' and C.fallocate(fd,3,ctypes.c_long(o[1]),ctypes.c_long(o[2])): sys.exit('punch')
def n_at(k):  # last batch number written in full by the first k operations
    for o in reversed(L[:k]):
        if o[0]=='w' and o[1]!=8:
            i=o[2].rfind(b'\x01'+bytes(7),0); j=o[2].rfind(b'n'); 
            if j>=16 and int.from_bytes(o[2][j-16:j-8],'little')==1:
                v=int.from_bytes(o[2][j-8:j],'little')
                if 0<v<12 and o[2][j+1:j+1+v].isdigit(): return int(o[2][j+1:j+1+v])
    return 0
stat={}; shown=0
for p in pts:
    if time.time()-T0>60: print(seed,'stopped early'); break
    b=max([i+1 for i in range(p) if L[i][0]=='s'],default=0)
    for o in L[done:b]: put(base,o)
    done=b; safe=n_at(b)
    for model in ('torn end','any sectors'):
        subprocess.run(['cp','--sparse=always',f'{D}/base',f'{D}/c.db'],check=True); c=os.open(f'{D}/c.db',os.O_RDWR); T=L[b:p]
        if model=='torn end':
            k=r.randint(0,len(T))
            for o in T[:k]: put(c,o)
            if k<len(T) and T[k][0]=='w' and T[k][1]!=8: x=T[k]; put(c,('w',x[1],x[2][:r.randint(0,len(x[2]))]))
        else:
            for o in T:
                if o[0]=='w' and o[1]!=8:
                    at=o[1]
                    while at<o[1]+len(o[2]):
                        e=min((at//512+1)*512,o[1]+len(o[2]))
                        if r.random()<.7: os.pwrite(c,o[2][at-o[1]:e-o[1]],at)
                        at=e
                elif r.random()<.6: put(c,o)
        os.close(c)
        q=subprocess.run([f'{H}/s','check',f'{D}/c.db'],capture_output=True,text=True)
        res='fine' if q.returncode==0 and int(q.stdout)>=safe else 'refused as damaged' if 'damaged' in q.stderr else 'BAD'
        if res=='BAD' and shown<3: shown+=1; print('BAD',p,'safe',safe,q.stdout,q.stderr[-200:])
        stat[model,res]=stat.get((model,res),0)+1
        for f in ('c.db','c.db.lost'):
            if os.path.exists(f'{D}/{f}'): os.remove(f'{D}/{f}')
print(seed,stat,round(time.time()-T0),'s'); subprocess.run(['umount',f'{D}/d'])
sys.exit(any(k[1]=='BAD' for k in stat) or not sq)
