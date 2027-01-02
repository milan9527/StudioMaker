from move import *
def L(at,along,palm,w=3.): return [("l_wrist","at",at,w),("l_wrist","dir",(1,0,0),along,1.),("l_wrist","dir",(0,1,0),palm,1.)]
def Rr(at,along,palm,w=3.): return [("r_wrist","at",at,w),("r_wrist","dir",(-1,0,0),along,1.),("r_wrist","dir",(0,-1,0),palm,1.)]
REST_L=[("l_wrist","at",PB[K["l_wrist"]].numpy(),1.)]; HD=lambda d:[("c_head","dir",(0,1,0),d,2.)]; CH=lambda d:[("c_spine3","dir",(0,1,0),d,1.)]
ALL=dict(
 salute=(FEET+L((.105,-.40,1.335),(-1,-.25,.12),(.05,1,-.1))+Rr((-.10,-.335,1.315),(1,-.35,.10),(0,1,-.05))+[("l_lowarm","at",(.36,-.13,1.20),.5),("r_lowarm","at",(-.36,-.11,1.20),.5)]+CH((0,-1,-.02))+HD((0,-1,-.02)),hands("flat","fist")),
 bow=(FEET+[("root","at",(0,.045,.975),2.)]+L((.105,-.53,1.245),(-1,-.25,.10),(.05,1,-.25))+Rr((-.10,-.465,1.225),(1,-.35,.08),(0,1,-.2))+[("l_lowarm","at",(.35,-.24,1.14),.5),("r_lowarm","at",(-.35,-.22,1.14),.5)]+[("c_spine3","dir",(0,1,0),(0,-1,-.42),4.),("c_head","dir",(0,1,0),(0,-1,-.62),4.)],hands("flat","fist")),
 point=(FEET+REST_L+Rr((-.30,-.58,1.50),(-.12,-1,.08),(.35,.05,-1))+[("r_lowarm","at",(-.34,-.33,1.42),.4)]+HD((-.12,-1,.03)),hands(None,"point")),
 hilt=(FEET+L((.235,-.16,1.02),(-.35,-1,-.25),(-.9,.3,-.1))+[("l_lowarm","at",(.37,.06,1.19),.6)]+Rr((-.30,-.30,1.24),(-.05,-1,.35),(.9,0,-.25))+HD((.35,-1,.02))+CH((.12,-1,0)),hands("fist","cup")),
 lunge=([("l_foot","at",(.16,-.36,.095),4.),("l_ball","at",(.17,-.50,.045),4.),("r_foot","at",(-.17,.34,.13),4.),("r_ball","at",(-.19,.21,.045),4.),("root","at",(0,.0,.84),3.)]+Rr((-.20,-.66,1.40),(0,-1,.1),(1,0,0))+L((.34,.24,1.12),(.3,.6,-.8),(-.6,.6,0))+HD((0,-1,0)),hands("fist","fist")))
if __name__=="__main__":
    out={}
    for n in sys.argv[1:] or ALL: t,f=ALL[n]; out[n]=solve(t,fixed=f,verbose=n).numpy()
    np.savez("/home/ec2-user/lab/zr/poses.npz",**out)
