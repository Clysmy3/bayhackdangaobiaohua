"""EBU R128 and overlaid counts for the master sound."""
from pathlib import Path
import os,re,subprocess as sp
import numpy as np,soundfile as sf
import imageio_ffmpeg as ff
T=Path(os.environ['T']);S=T/'制作'/'声音'
def measure(f):
 ta=sp.run([ff.get_ffmpeg_exe(),'-i',str(f),'-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True).stderr
 end=ta.split('Summary:')[-1]
 return np.array([float(re.search(re.escape(key)+r'\s*(-?[\d.]+)',end).group(1)) for key in ['I:','LRA:','Peak:']])
def run():
 for n in ['同一笔-合声','旁白','动作及环境','首尾配乐']:
  f=S/(n+'.wav');print(n,'integrated LUFS, range, peak',measure(f))
  x,sr=sf.read(f);print('RMS per second',np.round(20*np.log10(1e-5+np.sqrt(np.mean(x.reshape(-1,sr*2)**2,axis=1)))).astype(int))
if __name__=='__main__':run()
