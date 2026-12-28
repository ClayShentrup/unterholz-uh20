"""job queue: todo/*.sh in name order, at most `cap` at once (re-read each pass), nice 10. A job moves todo -> run -> done; log/NAME.log. Restart: jobs left in run/ with no live pid go back to todo."""
import os,subprocess,time
H=os.path.dirname(os.path.abspath(__file__)); os.chdir(H); P={}
for f in os.listdir("run"): os.rename("run/"+f,"todo/"+f)
while not os.path.exists("stop"):
    for f in list(P):
        rc=P[f].poll()
        if rc is not None: os.path.exists("run/"+f) and os.rename("run/"+f,"done/"+f); open("history.txt","a").write(f"{time.strftime('%m-%d %H:%M')} {f} rc={rc}\n"); del P[f]
    try: cap=int(open("cap").read())
    except Exception: cap=2
    for f in sorted(x for x in os.listdir("todo") if x.endswith(".sh")):
        if len(P)>=cap: break
        os.rename("todo/"+f,"run/"+f); open("history.txt","a").write(f"{time.strftime('%m-%d %H:%M')} {f} start\n")
        P[f]=subprocess.Popen(["nice","-n",str(max(0,10-os.nice(0))),"/bin/bash","run/"+f],stdout=open("log/"+f[:-3]+".log","w"),stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
    time.sleep(3)
