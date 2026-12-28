"""stopjob.py NAME.sh ... : ends jobs of my own queue by their process tree"""
import subprocess,os,signal,sys
ps=[l.split(None,2) for l in subprocess.run(["ps","-ax","-o","pid=,ppid=,command="],capture_output=True,text=True).stdout.splitlines()]; kids={}
for p,q,c in ps: kids.setdefault(q,[]).append(p)
tree=lambda p:[p]+[y for k in kids.get(p,[]) for y in tree(k)]
for n in sys.argv[1:]:
    r=[p for p,q,c in ps if c=="/bin/bash run/"+n]; assert len(r)==1,(n,r)
    for p in tree(r[0]):
        try: os.kill(int(p),signal.SIGTERM)
        except ProcessLookupError: pass
    print("stopped",n)
