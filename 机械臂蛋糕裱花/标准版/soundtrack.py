"""Original miniature score and Mandarin narration. No external sound files."""
from math import pi
import numpy as np
from scipy.io import wavfile
from scipy import signal


def stamp(t):
    ms=round(t*1000)
    return f'00:{ms//60000:02d}:{(ms//1000)%60:02d},{ms%1000:03d}'


def narration(voice):
    rows=[]
    for i,row in enumerate((voice/'旁白.tsv').read_text(encoding='utf8').splitlines(),1):
        start,words=row.split('\t')
        start=float(start)
        hz,y=wavfile.read(voice/f'{i:02d}.wav')
        assert hz==24000 and y.dtype==np.int16 and y.ndim==1
        wav=signal.resample_poly(y.astype(float)/32768.,2,1)
        end=start+len(wav)/48000
        if rows and start<rows[-1][1]: raise ValueError('Overlapping spoken lines')
        rows.append((start,end,words,wav))
    return rows


def score(tmp,duration,rows,rose):
    sr=48000
    n=round(duration*sr)
    track=np.zeros((n,2))
    rng=np.random.default_rng(17)
    def play(start,key,gain,decay,pan=0,kind=0):
        pos=int(sr*start)
        length=min(n-pos,round(sr*4.5*decay))
        if length<=1:return
        t=np.arange(length)/sr
        v=t*2*pi*440*2**((key-69)/12)
        if kind==0: # soft, slightly detuned keys
            wave=np.sin(v+.27*np.cos(v*2.003)*np.exp(-t/.1))+.27*np.sin(2.005*v)*np.exp(-t/.3)
            wave+=.11*np.sin(v*.997)+.17*np.sin(3.01*v)*np.exp(-t/.1)
        elif kind==1: # picked nylon string
            wave=sum(k**-1.85*np.sin(v*k*(1+.00013*k*k))*np.exp(-t*2.67*(k-1)) for k in range(1,8))
        elif kind==2: # glockenspiel
            wave=np.sin(v)+.32*np.sin(v*2.72)*np.exp(-t/.21)+.09*np.sin(v*3.94)*np.exp(-t/.21)
        else:
            wave=np.sin(v)+.29*np.sin(2*v)+.14*np.sin(3*v)
        shape=(1-np.exp(-t/(.018 if kind==3 else .005)))*np.exp(-t/decay)
        shape*=np.minimum(1,(t[-1]-t)/.12)
        angle=(1+pan)*pi/4
        track[pos:pos+length]+=gain*(wave*shape)[:,None]*np.array([np.cos(angle),np.sin(angle)])
    chords=[(41,[57,60,64,67]),(43,[55,59,62,69]),(40,[55,59,62,67]),(45,[57,60,64,71]),
            (38,[53,57,60,64]),(43,[55,60,62,69]),(36,[55,59,64,67]),(36,[55,58,62,67]),
            (41,[57,60,64,69]),(40,[55,59,62,65]),(45,[55,60,64,69]),(38,[53,60,64,69]),
            (41,[57,60,64,67]),(38,[53,57,60,64]),(43,[55,59,62,65]),(36,[52,55,60,64])]
    melody=[(0,72),(1.5,76),(2,79),(3.5,76),(5,74),(6,71),(7,69),
            (8,67),(9.5,71),(10,74),(11,76),(12.5,81),(14,79),(15.5,76),
            (16,77),(17.5,76),(18,72),(19.5,69),(20,71),(22.5,74),(23.25,79),
            (24,76),(25.5,72),(27,69),(28,67),(30,70),(31,72),
            (32,76),(33.5,79),(34,81),(35.5,84),(37,83),(38,79),(39,76),
            (40,72),(41,69),(42.5,72),(43,76),(44.5,77),(46,76),(47,74),
            (48,72),(49.5,76),(50,79),(51.5,81),(52,77),(53,74),(54,72),
            (56,71),(57.5,74),(58,79),(59.5,76),(60,72)]
    beat=duration/64.
    shift=2 if rose else 0
    for j,(bass,chord) in enumerate(chords):
        t=4*j*beat
        play(t,bass+shift,.15,.55 if j!=15 else 1.08,0,3)
        for k,q in enumerate(chord):
            play(t+.037*k,q+shift,.076,.81 if j!=15 else 1.31,(k-1.5)*.24)
            if 0<j<15: play(t+2.4*beat+.033*k,q+shift,.035,.37,(1.5-k)*.17)
        if j<15:
            play(t+2.25*beat,bass+12+shift,.046,.31,-.04,3)
            if not rose:
                for h in range(4):
                    ti=np.arange(2550)/sr
                    noise=signal.sosfilt(signal.butter(2,[3800,9970],fs=sr,btype='bandpass',output='sos'),
                                         rng.normal(size=len(ti)))
                    noise*=np.exp(-ti/.014)*(1.-np.exp(-ti/.002))
                    off=round((t+beat*(h+.55))*sr)
                    track[off:off+len(noise)]+=noise[:,None]*(.021 if h%2==0 else .036)
    for t,q in melody: play(beat*t+.04,q+shift,.108,.49,.16,1)
    for t,q in [(2.5,84),(3,88),(23,83),(23.5,86),(47,81),(47.5,84),(60.4,79),(60.85,84)]:
        play(beat*t,q+shift,.052,.58,-.22,2)
    for delay,gain in [(.031,.08),(.068,.064),(.134,.055),(.301,.025)]:
        dx=int(delay*sr)
        track[dx:]+=gain*track[:-dx,::-1]
    track*=.043/(np.sqrt(np.mean(track**2))+1e-9)
    mouth=np.zeros(n)
    duck=np.zeros(n)
    t=np.arange(n)/sr
    for a,b,_,wave in rows:
        i=round(a*sr)
        assert i+len(wave)<=n
        mouth[i:i+len(wave)]=wave
        duck=np.maximum(duck,np.clip(np.minimum((t-a+.24)/.24,(b+.33-t)/.33),0,1))
    track*=((1.-.49*duck)*np.clip((duration-t)/.86,0.,1.))[:,None]
    mix=track+mouth[:,None]*.95
    mix*=.88/np.max(abs(mix))
    wavfile.write(tmp/'mix.wav',sr,np.rint(mix*32767).astype(np.int16))
    print('Audio',len(mix)/sr,'seconds, peak',round(float(abs(mix).max()),4))


def srt(path,rows):
    path.write_text('\n'.join(f'{k}\n{stamp(a)} --> {stamp(b)}\n{words}\n'
                              for k,(a,b,words,_) in enumerate(rows,1)),encoding='utf8')
