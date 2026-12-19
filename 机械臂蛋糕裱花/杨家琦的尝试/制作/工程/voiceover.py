"""Two lines in one take to keep one speaker and one acoustic distance."""
import os
os.environ.setdefault('HF_HUB_OFFLINE','1')
from pathlib import Path
import soundfile as sf,torch
from qwen_tts import Qwen3TTSModel
import numpy as np
model=Qwen3TTSModel.from_pretrained(str(Path('voice').resolve()),device_map="cuda:0",dtype=torch.bfloat16,attn_implementation='sdpa')
Path('sound').mkdir(exist_ok=True)
styles=[
'女声，三十岁，普通话自然纯正，温柔细腻，有点低，听得见很轻的真实呼吸。像在窗边看见家人留下的东西，贴近麦克风，轻声，讲给自己听。第一句话若有所思。两句话中间留一点空白。第二句声音里有微笑。语速稍慢，音色温暖、干净、有电影感，不用播音腔。',
'三十岁左右成年女性，普通话，中国大陆。安静、真诚、有非常温暖的中音。电影旁白。放慢半拍，亲近的音量，音调略低，克制地带着一点点怀念，次句有心里悄悄笑了一下的感觉。声音自然柔和清晰，保持近距离。句间停留一秒。',
'Gentle adult woman around 30 speaking clear mainland Mandarin. Intimate low warm soft-spoken voice, natural and tender, restrained memory of a loved one. A little pause then a tiny smile in the second sentence. Quiet close microphone. A natural slower tempo for a live action film.',
'一位温柔的青年女性，音色柔和，中低音区，讲标准普通话，轻轻的气声，像是低声说出自己刚刚想起的往事，语速慢，声音平静而又有情绪，句中有自然的停顿，收尾轻盈。']
for i,seed in enumerate([1906,2532,43,192,2743,8931,4819,423]):
 out=Path('sound')/f'q{i}.wav'
 if out.exists():continue
 torch.manual_seed(seed)
 txt='这张图，是我的祖辈画的。……今天，我添上最后一笔。' if i in [0,1,4,6] else '这张图，是我的祖辈画的。今天，我添上最后一笔。'
 wavs,sr=model.generate_voice_design(text=txt,language='Chinese',instruct=styles[i%4],temperature=.70+i%3*.058,top_p=.92,top_k=44,max_new_tokens=201)
 sf.write(out,np.asarray(wavs[0],float),sr)
 print('audio',out,len(wavs[0])/sr,sr,flush=True)
