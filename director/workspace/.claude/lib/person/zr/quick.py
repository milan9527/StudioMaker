# th files -> act_NAME.npz without the lead, for measuring
import sys; from move import *
for f in sys.argv[1:]: th=np.load(f)["th"]; G,_,P=mats(T_(th)); np.savez("act_q_"+f,G=G.astype(np.float32),P=P.astype(np.float32),lead=0)
