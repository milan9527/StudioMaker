# makes work/stage2.py from the library's real_stage.py: the set moves too (rain, flames), and the tag can be gone
import os; P=os.environ.get("PROJECT",os.getcwd()); s=open(P+"/.claude/lib/real_stage.py").read()
s=s.replace("os.path.dirname(os.path.abspath(__file__))",repr(P+"/.claude/lib"))
s=s.replace("FPS = 24\n","FPS = 24\nexec(open(%r).read())\n"%(P+"/scenes/live.py"),1)
s=s.replace("def frame(i):\n","GONE = os.path.basename(D0.rstrip('/')) == 'S05'\nfor o in bpy.data.objects:\n    if o.name.startswith('tag_keep'): o.hide_render = GONE\ndef frame(i):\n    live(i)\n",1)
s=s.replace('N = C["frames"]; ease','exec(open(%r).read())\nN = C["frames"]; ease'%(P+"/work/lining.py"),1).replace('g["pose"](min(i, g["n"] - 1))\n','g["pose"](min(i, g["n"] - 1))\n    lining_pose(i)\n',1); assert "lining_pose" in s
assert "live(i)" in s and "GONE" in s; open(P+"/work/stage2.py","w").write(s)
