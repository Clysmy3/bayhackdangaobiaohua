import numpy as np,soundfile as sf,sys
n=int(sys.argv[1]) if len(sys.argv)>1 else 1
sound,sr=sf.read('sound/q%d.wav'%n)
dur=[(0,2.9),(4.52,7.23)] if n==1 else [(0,3.05),(4.25,7.20)]
for (start,end),item in zip(dur,'ab'):
 x=sound[round(start*sr):round(end*sr)].copy()
 f=round(.018*sr)
 x[:f]*=np.linspace(0.,1.,f);x[-f:]*=np.linspace(1.,0.,f)
 sf.write('sound/'+item+'.wav',x,sr,subtype="PCM_24")
