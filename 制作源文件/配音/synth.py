"""本地合成，输入 UTF-8 文本一行一句，输出 01.wav、02.wav 等。
pip install sherpa-onnx==2.0.4 soundfile==0.14.0 scipy numpy
curl -LfsS https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-multi-lang-v1_1.tar.bz2 -o kokoro.tar.bz2
echo 'b78e1ac42b852e839cceaafbe88f66806bf5860992d1d7b9a3f2ad1198427aed  kokoro.tar.bz2' | sha256sum -c -
tar xjf kokoro.tar.bz2
python synth.py lines.txt
Kokoro-82M-v1.1-zh (Apache 2.0) https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh
"""
import os,sys
import numpy as np
import soundfile as sf
from scipy import signal
import sherpa_onnx as s
from pathlib import Path
d='kokoro-multi-lang-v1_1/'
# 修正“看锅”的多音字及口语变调，保留原台词。
lex=Path(d+'lexicon-zh.txt').read_text().strip()
extra="""
看锅 ㄎ ㄢ 1 ㄍ 我 1
一声 ㄧ 4 ㄕ ㄥ 1
一下 ㄧ 2 ㄒ 压 4
沥一沥 ㄌ ㄧ 4 ㄧ 5 ㄌ ㄧ 4
顾不上 ㄍ ㄨ 4 ㄅ ㄨ 5 ㄕ ㄤ 4
"""
Path('lexicon-context.txt').write_text(lex+extra)
audio_config=s.OfflineTtsKokoroModelConfig(
    model=d+'model.onnx', voices=d+'voices.bin', tokens=d+'tokens.txt',
    lexicon=d+'lexicon-us-en.txt,lexicon-context.txt'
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
    lines=[x for x in Path(sys.argv[1] if len(sys.argv)>1 else 'lines.txt').read_text().splitlines() if x.strip()]
    for i,line in enumerate(lines,1):
        speaker=100 if i==3 else 3
        speed=1.0
        make(i,line,speaker,speed)
