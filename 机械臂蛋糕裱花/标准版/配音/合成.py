import os,sys
import numpy as np
import soundfile as sf
from scipy import signal
import sherpa_onnx as s
from pathlib import Path
HERE=Path(__file__).resolve().parent
d=str(Path(os.environ['KOKORO_MODEL']).resolve())+'/'
audio_config=s.OfflineTtsKokoroModelConfig(
    model=d+'model.onnx', voices=d+'voices.bin', tokens=d+'tokens.txt',
    lexicon=d+'lexicon-us-en.txt,'+d+'lexicon-zh.txt'
)
config=s.OfflineTtsConfig(model=s.OfflineTtsModelConfig(kokoro=audio_config,num_threads=4))
assert config.validate()
model=s.OfflineTts(config)

def speak(text, speaker=3, speed=1.0):
    spoken=model.generate(text=text, sid=speaker, speed=speed)
    sr=spoken.sample_rate
    x=np.array(spoken.samples)
    x=signal.sosfilt(signal.butter(2, 70, btype='highpass',fs=sr,output='sos'),x)
    nz=np.flatnonzero(abs(x)>np.max(abs(x))*0.018)
    y=x[max(nz[0]-int(0.065*sr),0):nz[-1]+int(0.11*sr)].copy()
    y[:int(.014*sr)]*=np.linspace(0,1,int(.014*sr))
    y[-int(.04*sr):]*=np.linspace(1,0,int(.04*sr))
    y*=min(.116/np.sqrt(np.mean(y**2)), .90/np.max(np.abs(y)))
    return y, sr

def make(i,text, speaker=3, speed=1.0, folder='.'):
    y,sr=speak(text,speaker,speed)
    file=Path(folder)/f'{i:02}.wav'
    sf.write(str(file),y,sr,subtype='PCM_16')
    print(file,len(y)/sr,sr,speaker,speed,round(20*np.log10(np.sqrt(np.mean(y**2))),1),text,flush=True)

if __name__=='__main__':
    script=(HERE/'旁白.tsv').read_text(encoding='utf-8').splitlines()
    for i,row in enumerate(script,1):
        start,txt=row.split('\t')
        make(i,txt,speaker=3,speed=1.0,folder=HERE)
