"""pt_edit.py OLD NEW power_thump-args...: power_thump with one line of the finished deck replaced (a single fault of a part); the stamp says it was edited"""
import sys,os
f=os.environ["PT"]; old,new=sys.argv[1:3]; src=open(f).read(); a="\nr = ngrun.run(cir)\n"; assert src.count(a)==1
src=src.replace(a,"\n_s=open(cir).read(); assert _s.count("+repr("\n"+old+"\n")+")==1; open(cir,'w').write(_s.replace("+repr("\n"+old+"\n")+","+repr("\n"+new+"\n")+"))\nr = ngrun.run(cir)\n")
sys.argv=[f]+sys.argv[3:]; sys.path.insert(0,os.path.dirname(f)); exec(compile(src,f,"exec"),{"__file__":f,"__name__":"__main__"})
