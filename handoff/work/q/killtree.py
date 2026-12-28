import subprocess,os,signal,sys
ps=[l.split(None,2) for l in subprocess.run(["ps","-ax","-o","pid=,ppid=,command="],capture_output=True,text=True).stdout.splitlines()]; k={}
for p,q,c in ps: k.setdefault(q,[]).append(p)
t=lambda p:[p]+[y for x in k.get(p,[]) for y in t(x)]
for p in t(sys.argv[1]):
    try: os.kill(int(p),signal.SIGTERM)
    except ProcessLookupError: pass
