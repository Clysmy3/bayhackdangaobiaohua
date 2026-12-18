"""Original score, Foley and vocal mix for the one-minute Tongxi short.
Run with Python 3, numpy and scipy. TX_VOICE points to numbered narration WAVs
and lines.txt. Output files are written alongside this script.
"""
import os
from pathlib import Path
from math import pi,cos,sin,sqrt
import numpy as np
from scipy import signal as sp, ndimage
from scipy.io import wavfile
RNG=np.random.default_rng(756183)
uni=RNG.uniform
HERE=Path(__file__).resolve().parent
VOICE=Path(os.environ.get('TX_VOICE','/tmp/txvoice'))
F=48000
N=60*F
def time(d):
    return np.arange(int(round(d*F)))/F
def bus():
    return np.zeros((N,2),dtype=np.float64)
def tone(key):
    return 440*2**((key-69)/12)
def sinf(freq,t):
    return np.sin(2*pi*freq*t)
def db(x):
    return 10**(x/20.)
def rms(x):
    return np.sqrt(np.mean(x*x))
def amp(x):
    return 20*np.log10(x+1e-10)
def band(x,lo,hi,order=2):
    return sp.sosfilt(sp.butter(order,[lo,hi],'band',fs=F,output='sos'),x,axis=0)
def noise(t,lo,hi):
    x=band(RNG.standard_normal(len(t)),lo,hi)
    return x/rms(x)
def fade(t,d=.05):
    return np.minimum(1.,np.maximum((t[-1]-t)/d,0))
def env(t,a=.005,d=.3):
    return (1-np.exp(-t/a))*np.exp(-t/d)
def add(dest,when,src,level=1.,pan=0):
    i=int(round(F*when))
    if i<0:
        src=src[-i:];i=0
    j=min(i+len(src),N)
    if j<=i:return
    if src.ndim==2:dest[i:j]+=src[:j-i]*level
    else:
        dest[i:j,0]+=src[:j-i]*level*sqrt(1-pan)
        dest[i:j,1]+=src[:j-i]*level*sqrt(1+pan)
def save(track,name):
    print(name,"rms, peak",round(amp(rms(track)),2),round(amp(np.max(abs(track))),2))
    wavfile.write(HERE/name,F,np.clip(np.rint(track*32767),-32768,32767).astype(np.int16))
keys,bass,strings,perc,fx,talk=[bus() for i in range(6)]
# Rhodes-like tine with transient hammer noise, weak anharmonic overtones and a
# slowly widening pair of partials. Release follows the pedal-up position.
def tine(when,key,level,duration,pan):
    t=time(duration+.45)
    hz=tone(key+uni(-.018,.018))
    w=2*pi*hz*t
    bright=.18+.30*level
    modulation=(bright*np.exp(-t/.095)+.048*np.exp(-t/.58))*np.sin(2.006*w)
    release=np.exp(-np.maximum(t-duration,0)/.085)
    trem=1+.035*np.sin(2*pi*3.8*(t+when))
    x=np.zeros_like(t)
    for h,vol,dec in [(1,1,1.65),(1.0026,.27,1.25),(2.0028,.23,.68),(3.005,.083,.34),(4.010,.055,.17),(5.020,.017,.12),(7.030,.01,.1)]:
        x+=vol*np.sin(w*h+modulation)*env(t,.006/h**.4,dec*(310/hz)**.34)
    x+=.035*env(t,.001,.013)*noise(t,320,3200)
    x=x*release*fade(t)*trem
    add(keys,when,x,level,pan)
def keychord(when,notes,level,duration,roll=.014):
    for i,n in enumerate(notes):
        p=(n-61)/30.+uni(-.08,.08)
        tine(when+roll*i+uni(-.007,.007),n,level*uni(.90,1.07)*(1.03 if i==len(notes)-1 else .87),duration-i*roll*.69,p)
# Fingerpicked, slightly stiff strings. Harmonics are shaped by pluck
# position and decay faster toward the upper partials.
def pluck(when,key,level,duration,pan=.22):
    f=tone(key+uni(-.022,.022));t=time(duration+.21)
    pos=uni(.168,.221);x=np.zeros_like(t)
    w=2*pi*f*(t-.00012*np.exp(-t/.024))
    for i in range(1,14):
        partial=np.sin(pi*i*pos)/(i**1.54)/np.sin(pi*pos)
        d=uni(.87,1.14)*.87/(i**.72)
        x+=partial*np.sin(w*i*(1+.00010*i*i)+uni(-.16,.16))*env(t,.0026,d)
    x+=noise(t,1450,5500)*.052*env(t,.001,.009)
    x+=sinf(198.,t)*env(t,.004,.035)*.17
    x+=sinf(112.,t)*env(t,.005,.054)*.08
    x*=fade(t)*np.exp(-np.maximum(t-duration,0)/.046)
    add(strings,when,x,level,pan+uni(-.075,.075))
# Upright-style bass with soft finger attack and body resonance.
def upright(when,key,level,duration):
    t=time(duration+.3)
    f=tone(key);w=2*pi*f*(t-.0007*np.exp(-t/.029))
    x=0
    for i,a,d in [(1,1,1.01),(2,.58,.63),(3,.31,.48),(4,.17,.34),(5,.064,.24),(6,.032,.19)]:
        x+=a*np.sin(w*i*(1+.00009*i*i))*env(t,.011,d)
    x+=.074*noise(t,135,1100)*env(t,.001,.023)
    x*=fade(t)*np.exp(-np.maximum(t-duration,0)/.066)
    add(bass,when,x,level,-.035)
def tick(when,level,pan):
    t=time(.143)
    x=(noise(t,4300,10400)+.32*noise(t,1700,5100))*env(t,.01,.020)*fade(t,.035)
    add(perc,when,x,level,pan)
def brush(when,level):
    t=time(.29)
    x=(noise(t,790,4500)*.35+noise(t,190,950)*.6)*env(t,.009,.042)
    x+=.4*sinf(233.,t)*env(t,.0035,.038)
    add(perc,when,x*fade(t),level,-.13)
def thump(when,level):
    t=time(.47)
    x=np.sin(2*pi*60*t-6*np.exp(-t/.039))*env(t,.006,.082)
    x+=noise(t,80,380)*env(t,.003,.016)*.18
    add(perc,when,x*fade(t),level)
def woody(when,f,level,pan,body=.032):
    t=time(body*7)
    x=(sinf(f,t)+.51*sinf(f*1.493,t)+.29*sinf(f*2.32,t))*env(t,.0008,body)
    x+=noise(t,f*.44,f*4.5)*env(t,.0004,body*.27)*.42
    add(fx,when,x*fade(t,.02),level,pan)
def ceramic(when,key,level,pan,dur=.26):
    f=tone(key);t=time(dur*6)
    x=np.zeros_like(t)
    for p,g,d in [(1,1,dur),(1.003,.22,dur*.76),(2.007,.31,dur*.44),(3.13,.10,dur*.28),(4.171,.052,dur*.21)]:
        x+=sinf(f*p,t)*env(t,.0038,d)*g
    x+=noise(t,600,4800)*env(t,.001,.008)*.041
    add(fx,when,x*fade(t),level,pan)
def bubble(when,f,level,pan=.15):
    t=time(.182)
    x=np.sin(2*pi*f*(t+.66*t*t+.001*np.exp(-t/.005)))*env(t,.0005,.012)
    add(fx,when,x*fade(t),level,pan)
def wet(when,level,duration):
    t=time(duration)
    for p in [-.27,.26]:
        x=(.37*noise(t,1100,8700)+.53*noise(t,360,3600))*env(t,.073,duration*.27)*fade(t,duration*.45)
        add(fx,when,x,level,p)
    for i in range(53):
        off=uni(0,duration)
        bubble(when+off,uni(280,1560),uni(.25,.93)*level*(1-off/duration),uni(-.41,.41))
# Score. Eighty beats per minute in 4/4. The last two bars resolve into D6/9.
#             bass  next   Rhodes voicing, bottom to top
changes=[
 (38,45,[54,61,64,69]), # Dmaj9
 (37,42,[52,57,61,66]), # F#m7/C#
 (35,42,[54,57,62,66]), # Bm7
 (33,40,[55,59,62,64]), # A9sus
 (40,35,[55,59,62,66]), # Em9
 (42,37,[57,61,64,69]), # F#m7
 (43,38,[54,59,62,69]), # Gmaj9
 (33,40,[55,59,61,66]), # A13
 (38,45,[54,61,64,69]), # Dmaj9
 (35,42,[54,57,62,66]), # Bm7
 (40,35,[55,59,62,66]), # Em9
 (33,40,[55,59,62,64]), # A9sus
 (43,38,[54,59,62,69]), # Gmaj9
 (42,37,[52,57,61,66]), # F#m7
 (40,35,[55,59,62,66]), # Em9
 (33,40,[55,59,61,66]), # A13
 (38,45,[54,61,64,69]), # Dmaj9
 (43,38,[54,59,62,69]), # Gmaj9
 (33,40,[55,59,62,64]), # A9sus
 (38,45,[54,59,64,69])  # D6/9
]
b=.75
strength=[.89,.83,.81,.75,.79,.88,1,.97,.87,.9,.83,.75,.54,.90,.98,.96,1,.93,.73,1.]
for i,(root,fifth,chord) in enumerate(changes):
    start=3*i+.035
    v=strength[i]
    if i==19:
        keychord(start,chord,.76,2.75,.078)
        upright(start,root,.82,2.62)
        pluck(start+.31,74,.54,2.15,-.17)
        continue
    if i in (0,1,2,3,12,18):
        keychord(start,chord,.72*v,1.94,.032 if i!=12 else .084)
        if i not in [3,12,18]:
            tine(start+2.26,chord[1],.38,.61,-.26)
            tine(start+2.61,chord[2],.29,.40,-.14)
        if i==18:keychord(start+1.56,[55,59,61,66],.42,1.23,.029)
    else:
        keychord(start,chord,v*.65,1.12,.014)
        keychord(start+b*(1.55 if i%3!=1 else 1.80),chord[1:],v*.45,1.01,.012)
        if i%2==0:keychord(start+b*3.03,chord[:3],v*.32,.43,.009)
    if i in [0,1,2,3,12,18]:
        upright(start+.015,root,.69*v,2.23)
    else:
        upright(start+uni(-.015,.016),root,.82*v,1.20)
        upright(start+2*b+.019,fifth,.57*v,.84)
        if i in (5,7,9,13,15):
            upright(start+b*3.56,changes[i+1][0]-1,.36,.27)
    if i in list(range(4,12))+list(range(13,18)):
        thump(start,.82*v)
        if i not in (11,17):thump(start+b*2.54,.47*v)
        for j in [1,3]:
            brush(start+b*j+uni(.008,.026),.19*v)
        for j in range(8):
            if i==11 and j>=5:break
            if i==17 and j>=6:break
            if j in [0,4] and i%2:continue
            tick(start+b*(j*.5+(.042 if j%2 else .01))+uni(-.015,.012),(.097 if j%2 else .057)*v*uni(.75,1.08),uni(.20,.42))
# A soft question (F# A B), a reply that falls to E, then variations in the
# gaps between words. The two-note handover cue is its own short phrase.
phrases={
 0:[(.12,66,.58),(.53,69,.48),(.96,71,.50)],
 1:[(1.8,69,.59),(2.24,66,.66),(2.61,64,.51)],
 2:[(.13,62,.44),(1.91,66,.34)],
 3:[(1.77,64,.48),(2.17,67,.38),(2.59,69,.39)],
 4:[(1.92,66,.50),(2.26,64,.38),(2.58,62,.46)],
 5:[(.45,61,.32),(1.17,64,.38)],
 6:[(1.12,71,.61),(1.55,69,.48),(2.29,66,.58),(2.70,64,.37)],
 7:[(.16,61,.41),(2.26,64,.36)],
 8:[(1.94,66,.47),(2.32,69,.47),(2.69,71,.42)],
 9:[(.12,74,.35),(2.36,69,.28)],
 10:[(.08,67,.32),(1.60,66,.31),(2.35,64,.42)],
 11:[(.08,62,.36),(.85,64,.32)],
 12:[],
 13:[(.33,66,.39),(1.26,69,.31)],
 14:[(.91,67,.44),(1.54,66,.37),(2.28,64,.56),(2.6,62,.34)],
 15:[(.05,61,.53),(1.12,64,.26)],
 16:[(.15,62,.34)],
 17:[(.08,66,.53),(.47,69,.42),(.89,71,.56),(1.55,69,.3)],
 18:[(.77,67,.28),(1.55,64,.29)]}
for i,notes in phrases.items():
    for n,(at,key,v) in enumerate(notes):
        d=notes[n+1][0]-at if n+1<len(notes) else min(1.05,3.-at+.07)
        pluck(i*3+.035+at+uni(-.012,.021),key,v,min(d,.98),.22)
# Small acoustic cues tied to the arm, with breathing space for the voice.
ceramic(18.81,78,.043,-.12,.133)
woody(21.558,363,.056,-.26,.019)
woody(21.609,589,.030,-.26,.016)
wet(27.42,.032,.66)
ceramic(35.31,71,.028,.04,.139)
ceramic(38.73,74,.027,.04,.184)
wet(40.65,.014,.92)
for t,f,v in [(41.39,584,.023),(41.54,814,.032),(41.68,583,.038),(41.91,692,.025),(42.26,846,.021),(42.61,551,.016)]:
    bubble(t,f,v)
woody(47.10,318,.047,.13,.044)
woody(47.55,461,.034,.13,.025)
ceramic(49.53,78,.059,.08,.265)
ceramic(49.805,81,.068,.12,.406)
# Short decorrelated room tails with staggered early reflections.
def room(x,wet,seconds,pre):
    t=time(seconds)
    impulse=np.zeros((len(t),2))
    for chan in [0,1]:
        tail=noise(t,155,5500)*np.exp(-t*6/seconds)
        tail[:int(pre*F)]=0
        for j,a in [(pre+.008,1),(pre+.021,.77),(pre+.043,.57),(pre+.078,.34)]:
            tail[int((j+uni(-.005,.006))*F)]+=a*24
        impulse[:,chan]=tail/np.sqrt(np.sum(tail**2))
    return x+wet*sp.fftconvolve(x,impulse,axes=0)[:len(x)]
# Keep intelligibility paramount. These lines were recorded for the picture.
starts=[.38,6,12.05,14.7,20.9,27.65,30.08,33.99,39.85,45.85,53.]
lines=(VOICE/'lines.txt').read_text().splitlines()
timeline=[]
mask=np.zeros(N)
for i,start in enumerate(starts,1):
    sr,v=wavfile.read(VOICE/f'{i:02}.wav')
    v=sp.resample_poly(v/32768.,F,sr)
    at=int(round(start*F))
    mask[at:at+len(v)]=1.
    end=(at+len(v))/F
    assert i==len(starts) or end<=starts[i]
    timeline.append(f'{i:02}\t{start:.3f}\t{end:.3f}\t{lines[i-1]}')
    add(talk,start,v,1.0)
(HERE/'timeline.tsv').write_text('序号\t开始（秒）\t结束（秒）\t文案\n'+'\n'.join(timeline)+'\n')
talk=room(talk,.046,.308,.017)
# Keep the score on a lower shelf throughout, release it slowly in large gaps.
z=mask.reshape(-1,480).max(axis=1)
z=ndimage.maximum_filter1d(z,size=21)
z=ndimage.gaussian_filter1d(z,14.)
duck=np.repeat(10**(-z*3.7/20.),480)[:,None]
# Relative levels for keys, strings, bass and brushed percussion.
score=room(keys,.206,1.25,.021)*.038+room(strings,.208,.94,.017)*.048+bass*.034+room(perc,.123,.54,.015)*.033
score=band(score,40,11600,2)
score*=db(-28.1)/rms(score)
score*=duck
fx=room(fx,.156,.62,.014)
music=score+fx
music*=np.minimum(1.,np.arange(N)[::-1]/(F*.71))[:,None]
print(*timeline,sep='\n')
for label,x in [('score',score),('fx',fx),('voice',talk)]:
    print(label,round(amp(rms(x)),2),round(amp(np.max(abs(x))),2))
# Soft knee peak control only on the very highest narration transients.
out=talk+music
thr=.69
out=np.sign(out)*np.where(abs(out)>thr,thr+.175*np.tanh((abs(out)-thr)/.175),abs(out))
save(out,'final.wav')
save(music,'music.wav')
