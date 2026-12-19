from pathlib import Path
import os,sys
import numpy as np, soundfile as sf,scipy.signal as signal
from scipy.ndimage import gaussian_filter1d as smooth
from scipy.fft import rfft,rfftfreq
T=Path(os.environ['T'])
S=T/'制作'/'声音';S.mkdir(exist_ok=True)
R=48000
N=30*R
class Track:
 def __init__(self):self.bus=np.zeros((N,2),float)
 def event(self,x,t,db=-25,pan=0,ramp=(.004,.019),level=True):
  x=np.asarray(x,dtype='d')
  if x.ndim==1:x=x[:,None]
  n=round(R*t)
  if n>=N:return
  x=x[max(0,-n):min(len(x),N-n),:].copy();n=max(0,n)
  a=int(min(ramp[0]*R,len(x)//2));b=int(min(ramp[1]*R,len(x)//2))
  if not len(x):return
  if level:x/=max(1e-6,np.max(np.abs(x)))
  if a:x[:a]*=(np.sin(np.linspace(0,np.pi/2,a))**2)[:,None]
  if b:x[-b:]*=(np.cos(np.linspace(0,np.pi/2,b))**2)[:,None]
  pos=np.ones((1,2)) if x.shape[1]==2 else np.array([[np.cos((pan+1)*np.pi/4),np.sin((pan+1)*np.pi/4)]])
  self.bus[n:n+len(x)]+=10**(db/20)*pos*x
 def room(self,ratio):
  a=self.bus.copy()
  for k,(dt,f) in enumerate([(11,.25),(23,.2),(37,.16),(54,.13),(83,.09),(117,.055),(166,.038),(283,.024),(450,.009)]):
   j=round(dt/1000*R);self.bus[j:]+=a[:-j,::(1 if k%2==0 else -1)]*f*ratio
  return self
def grid(t):return np.arange(int(t*R))/R
rng=np.random.default_rng(512319)
def band(x,a,b,order=2):return signal.sosfilt(signal.butter(order,(a,b),fs=R,btype='bandpass',output='sos'),x)
def no(t,a,b):
 y=band(rng.normal(size=len(t)),a,b)
 return y/np.std(y)
def friable(t,rate,decay):
 clicks=rng.random(len(t))<rate/R
 a=np.zeros_like(t);a[clicks]=rng.lognormal(.0,.49,np.sum(clicks))
 e=signal.lfilter([1],[1,-np.exp(-1/(decay*R))],a)
 return e
def crinkle(d,coarse=.2):
 t=grid(d)
 b=.13+friable(t,235,.0074)*.078
 paper=(no(t,1345,11940)*.54+no(t,432,3760)*.37+no(t,261,1227)*.22)*b
 flaps=friable(t,22,.0035)*no(t,610,3400)*coarse
 pops=friable(t,50,.00094)*no(t,1672,9322)*.126
 return paper+flaps+pops
def stroke(d,r=0):
 t=grid(d)
 p=.22+.46*np.sin(t*np.pi/d)**2+.26*np.sin(2*np.pi*(5.2+r)*t)**2
 grain=band(rng.normal(size=len(t)),1490,10460,1)
 s=grain*(.086+.079*np.maximum(-1,no(t,32,110))+.066*friable(t,1010,.001))
 return (s+no(t,858,2114)*.093+no(t,4289,7175)*.061+.046*np.sin(2*np.pi*1231*t+r+1.5*np.sin(2*np.pi*8*t)))*p
def roll(d,soft=1):
 t=grid(d);s=crinkle(d)*.35+no(t,245,1350)*.41+no(t,827,4321)*.11+no(t,80,391)*.24
 p=np.interp(t/d,[0,.12,.42,.63,.83,.95,1],[0,.42,.33,.68,.34,.8,0])
 return (s*p+no(t,156,435)*np.sin(np.pi*t/d)**6*.35)*soft
def knock(d,f):
 t=grid(d);z=np.zeros_like(t)
 for a,r,c in [(1,1,24),(2.85,.55,56),(5.54,.23,88),(8.13,.21,115),(9.61,.08,125)]:
  z+=np.sin(2*np.pi*t*f*a)*np.exp(-t*c)*r
 return z+no(t,431,6420)*.56*np.exp(-t*270)
def bell(d,f,damp=1):
 t=grid(d);y=np.zeros_like(t)
 for a,w,decay in [(1,1,.7),(2.001,.36,1.26),(3.002,.19,1.7),(4.007,.093,1.84),(5.015,.088,2.18),(6.039,.043,2.8),(7.063,.031,2.82),(8.097,.016,3.17)]:
  y+=w*(np.sin(2*np.pi*t*f*a)+.6*np.sin(2*np.pi*t*f*a*1.002))*np.exp(-t*decay*damp)
 y+=.23*np.exp(-t*74)*no(t,165,2797)
 return y*(.95+.05*np.cos(5*t))
def servo(d,k=1,returning=False):
 t=grid(d);v=t/d
 if returning:
  env=np.sin(np.pi*v)**1.35
  f=112+115*env
 else:
  env=np.interp(v,[0,.06,.16,.38,.45,.56,.81,.93,1],[.08,.38,.69,.62,.36,.53,.94,.51,.03])
  env=smooth(env,315)
  f=87+5.7*k+80*env+18*np.sin(2*np.pi*v)
 f+=1.26*np.sin(2*np.pi*t*16.3)
 p=np.cumsum(2*np.pi*f/R)
 # Several quiet partials from the joint gears, not a synthetic UI tone.
 y=np.sin(p)*.41+np.sin(p*1.97+.061)*.21+np.sin(p*3.08)*.081+np.sin(p*6.13)*.026
 y+=no(t,170,613)*.116+no(t,905,3338)*.041+no(t,68,122)*.09
 return y*env
def language():
 if Path('sound/a.wav').exists():paths=['sound/a.wav','sound/b.wav']
 else:paths=['sound/470.wav','sound/471.wav']
 voice=Track()
 for i,fn in enumerate(paths):
  s,sr=sf.read(fn)
  s=signal.resample_poly(s,R,sr);s=band(s,72,15980)
  # Keep the intimate natural pauses while evening out soft syllables.
  rms=np.sqrt(signal.fftconvolve(s*s,np.ones(2880)/2880,mode='same').clip(0))
  s=s/max(.005,np.percentile(rms,76))
  s=s/(1+np.abs(s)*.119)
  s=s*(.108/np.sqrt(np.mean(s**2)))
  s=np.tanh(s*1.4)/1.4
  off=1.04 if i==0 else 23.98-len(s)/R
  print('VO',off,off+len(s)/R)
  voice.event(s,off,0,0,(.013,.037),False)
  sf.write(str(S/('01-祖辈.wav' if i==0 else '02-最后一笔.wav')),s,R,subtype='PCM_24')
 return voice.room(.22).bus
def build():
 stereo=Track();score=Track();mot=Track();amb=Track()
 # Window, faint wood creak and quiet light in both rooms.
 for start,dur in [(0,9.93),(20.07,9.93)]:
  for s in [-.77,.73]:
   t=grid(dur);a=(no(t,96,400)*.16+no(t,265,1300)*.092+no(t,51,93)*.275+no(t,2130,3610)*.021)
   amb.event(a,start,-42,s,(.39,.43))
 for tt,nn,db in [(.17,220,-31),(.58,329.628,-34),(.98,493.88,-36),(3.75,293.665,-36),(4.61,369.99,-36),(5.70,440,-39),(7.98,554.37,-40),(20.61,220,-36),(21.08,329.628,-39),(23.73,440,-34),(24.46,293.665,-30),(25.09,369.99,-33),(25.34,554.37,-35),(26.1,659.26,-37),(27.1,146.832,-30),(27.26,293.665,-32),(27.68,440,-33),(28.06,554.37,-36)]:
  dur=min((10 if tt<10 else 30)-tt,4.5)
  score.event(bell(dur,nn,1.26),tt,db,rng.uniform(-.47,.47),(.021,.55))
 for at,d,db in [(.25,.26,-32),(.585,.322,-34),(1.03,.37,-36),(2.29,.513,-32),(2.882,.44,-33),(3.38,.54,-31),(4,.303,-34)]:
  stereo.event(stroke(d,at),at,db,-.61,(.032,.042))
 stereo.event(roll(1.18),.424,-25,.46,(.05,.116))
 stereo.event(knock(.34,123),1.80,-26,.39)
 stereo.event(roll(.58),2.425,-33,.44)
 stereo.event(crinkle(.28),3.9,-35,.39)
 stereo.event(knock(.18,214),4.12,-37,.35)
 stereo.event(roll(.44),5.06,-35,-.57)
 stereo.event(knock(.35,431),5.38,-25,-.54)
 stereo.event(knock(.22,510),5.444,-33,-.54)
 stereo.event(crinkle(.94),5.807,-30,-.53,(.11,.12))
 for at,db in [(5.792,-33),(6.375,-32),(7.534,-29),(8.38,-27)]:
  stereo.event(knock(.149,226),at,db,.49,(.001,.03))
  stereo.event(bell(.214,726 if at<8 else 955,6.2),at+.033,db-8,.43,(.01,.078))
 stereo.event(servo(1.397,3),8.451,-28,.45,(.046,.13))
 stereo.event(crinkle(.798),8.976,-34,-.46,(.071,.154))
 # For ten seconds just the bag, the mechanism and a 4-5 frame rest after each lift.
 for k in range(4):
  at=10+2.5*k
  mot.event(servo(1.994,k),at,-26.5,.51,(.026,.070))
  mot.event(crinkle(.82,.23),at+.041,-27.3,-.52,(.086,.125))
  mot.event(roll(.65),at+.574,-35,-.51,(.121,.1))
  mot.event(crinkle(.63,.35),at+1.25,-30.8,-.52,(.049,.155))
  mot.event(servo(.247,k,True),at+2.231,-30.5,.49,(.024,.03))
  mot.event(crinkle(.23,.18),at+2.234,-33.2,-.49,(.06,.046))
 stereo.event(servo(2.81,2),20.26,-32.1,.25)
 stereo.event(servo(.72,2,True),23.225,-30,.22)
 stereo.event(roll(1.264),26.178,-27.3,.25,(.186,.19))
 stereo.event(knock(.292,184),27.594,-34,.31)
 stereo.event(crinkle(.381),27.626,-36,.24,(.033,.107))
 # Restrict long resonances to either side of the matched action.
 fx=stereo.room(.51).bus+amb.bus
 pad=score.room(.85).bus
 for b in [fx,pad]:
  b[10*R:20*R]=0;b[10*R-7200:10*R]*=np.linspace(1,0,7200)[:,None]
  b[20*R:20*R+4800]*=np.linspace(0,1,4800)[:,None]
  b[-12240:]*=np.linspace(1,0,12240)[:,None]
 fx+=mot.bus;vo=language()
 # Public projection and headphones: keep fine motor and paper sounds audible
 # without competing with the intimate Mandarin speech.
 vo*=10**(-3.65/20.)
 fx*=10**(7.6/20.)
 pad*=10**(6.85/20.)
 envelope=np.zeros(N,dtype='f')
 for tin,tout in [(1.04,3.94),(21.27,23.98)]:
  envelope[int(tin*R):int(tout*R)]=1
 env=signal.fftconvolve(envelope,np.hanning(12801)/6400.,mode='same')[:,None]
 fx*=(1.-.29*env);pad*=(1.-.33*env)
 mix=fx+vo+pad
 peak=np.abs(mix).max();gain=min(3.78,.852/peak)
 print('peak, RMS, gain',peak,np.sqrt(np.mean(mix**2)),gain)
 # Lossless production stems.
 for path,a in [(S/'旁白.wav',vo),(S/'动作及环境.wav',fx),(S/'首尾配乐.wav',pad),(S/'同一笔-合声.wav',mix)]:
  sf.write(path,a*gain,R,subtype='PCM_16')
 assert np.max(np.abs((vo+pad)[R*10:R*20]))==0
 for k in range(4):
  t=R*(10+2.5*k)
  assert np.max(abs(mix[int(t+2*R):int(t+2.21*R)]))==0
if __name__=='__main__':build()
