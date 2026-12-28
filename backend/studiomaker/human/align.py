"""When every character of a line is spoken: aligns the text with the recording (wav2vec2, Apache 2.0). Usage: align.py folder with texts.json and 0.wav, 1.wav, ...; writes align.json"""
import os,sys,json
os.chdir(sys.argv[1])
import torch,numpy as np,wave; from transformers import Wav2Vec2ForCTC,Wav2Vec2Processor
N="jonatasgrosman/wav2vec2-large-xlsr-53-chinese-zh-cn"; p=Wav2Vec2Processor.from_pretrained(N); m=Wav2Vec2ForCTC.from_pretrained(N).to("cuda").eval()
res=[]
for k,text in enumerate(json.load(open("texts.json"))):
    w=wave.open(f"{k}.wav"); r=w.getframerate(); x=np.frombuffer(w.readframes(-1),np.int16).astype(np.float32)/32768; x=x.reshape(-1,w.getnchannels()).mean(1); n=int(len(x)*16000/r); x=np.interp(np.arange(n)*r/16000,np.arange(len(x)),np.convolve(x,np.ones(3)/3,"same")).astype(np.float32); text="".join(c for c in text if "\u4e00"<=c<="\u9fff")
    with torch.no_grad(): L=torch.log_softmax(m(p(x,sampling_rate=16000,return_tensors="pt").input_values.to("cuda")).logits[0].float(),-1).cpu().numpy()
    blank=p.tokenizer.pad_token_id; ids=[i for i in p.tokenizer(text).input_ids if i!=blank]; print("heard",p.batch_decode(torch.tensor(L.argmax(1))[None]),len(text),len(ids)); s=[blank]
    for i in ids: s+=[i,blank]
    T,S=len(L),len(s); D=np.full((T,S),-1e9); B=np.zeros((T,S),int); D[0,0]=L[0,s[0]]; D[0,1]=L[0,s[1]]
    for t in range(1,T):
        for j in range(S):
            c=[(D[t-1,j],j)]; 
            if j>0: c.append((D[t-1,j-1],j-1))
            if j>1 and s[j]!=blank and s[j]!=s[j-2]: c.append((D[t-1,j-2],j-2))
            v,k=max(c); D[t,j]=v+L[t,s[j]]; B[t,j]=k
    j=S-1 if D[-1,S-1]>D[-1,S-2] else S-2; path=[j]
    for t in range(T-1,0,-1): j=B[t,j]; path.append(j)
    path=np.array(path[::-1]); f=len(x)/16000/T; out=[]
    for k,c in enumerate(text): q=np.flatnonzero(path==2*k+1); out.append([c,round(float(q[0]*f),3),round(float((q[-1]+1)*f),3)])
    
    print(out); res.append(out)
json.dump(res,open("align.json","w"),ensure_ascii=False)
