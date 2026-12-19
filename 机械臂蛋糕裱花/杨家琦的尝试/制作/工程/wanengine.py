"""Headless local image-to-video plate generation. No remote API or service."""
from pathlib import Path
import sys,os,logging,time,traceback,json,functools
W=Path.cwd()
sys.path.insert(0,str(Path(os.environ.get('COMFY_PATH',W/'comfy'))))
os.environ.setdefault('HF_HUB_OFFLINE','1')
os.environ.setdefault('PYTORCH_ALLOC_CONF','expandable_segments:True')
import torch, numpy as np,cv2 as cv
from PIL import Image,ImageOps
from gallery import make
import folder_paths
import comfy.model_management as mm
import comfy.utils
from nodes import UNETLoader,CLIPLoader,VAELoader,CLIPTextEncode,VAEDecode,LoraLoaderModelOnly,common_ksampler
from comfy_extras.nodes_wan import WanImageToVideo,WanFirstLastFrameToVideo
from comfy_extras.nodes_model_advanced import ModelSamplingSD3
cv.setNumThreads(1);torch.set_num_threads(8);torch.set_grad_enabled(False)
for k in ('text_encoders','diffusion_models','loras','vae'):
 folder_paths.add_model_folder_path(k,str(W/'models'/k),is_default=True)
def image(x):
 p=Path(x) if Path(x).is_file() else W/'img'/(x+'.png')
 a=Image.open(p).convert('RGB')
 return torch.from_numpy(np.asarray(a,dtype='f')/255.)[None]
@functools.lru_cache(maxsize=1)
def VAE():return VAELoader().load_vae('wan_2.1_vae.safetensors')[0]
@functools.lru_cache(maxsize=1)
def enc():return CLIPLoader().load_clip('umt5_xxl_fp8_e4m3fn_scaled.safetensors',type='wan')[0]
@functools.lru_cache(maxsize=32)
def encode(txt):
 return CLIPTextEncode().encode(enc(),txt)[0]
@functools.lru_cache(maxsize=2)
def load(level):
 name=f'wan2.2_i2v_{level}_noise_14B_fp8_scaled.safetensors'
 print('Loading',name,flush=True)
 net=UNETLoader().load_unet(name,'default')[0]
 lora=f'wan2.2_i2v_lightx2v_4steps_lora_v1_{level}_noise.safetensors'
 return LoraLoaderModelOnly().load_lora_model_only(net,lora,1.0)[0]
@torch.no_grad()
def shoot(name,start,prompt,seed,end=None,w=768,h=864,length=49,shift=5.,steps=4):
 tm=time.monotonic()
 print('SHOT',name,start,end,w,h,length,flush=True)
 pos=encode(prompt)
 # CFG is exactly 1 in this distilled image-to-video workflow.
 neg=[[torch.zeros_like(t[0]),{}] for t in pos]
 node=WanFirstLastFrameToVideo if end else WanImageToVideo
 data=dict(positive=pos,negative=neg,vae=VAE(),width=w,height=h,length=length,batch_size=1,start_image=image(start))
 if end:data.update(end_image=image(end))
 pos,neg,latent=node.execute(**data).result
 for level in ('high','low'):
  hi=level=='high'
  net=ModelSamplingSD3().patch(load(level),shift)[0]
  latent=common_ksampler(net,seed,steps,1.,'euler','simple',pos,neg,latent,disable_noise=(not hi),start_step=0 if hi else steps//2,last_step=steps//2 if hi else steps,force_full_denoise=(not hi))[0]
  print(level,'in',round(time.monotonic()-tm,2),flush=True)
 frames=VAEDecode().decode(VAE(),latent)[0].cpu().numpy()
 a=np.clip(frames*255+.5,0,255).astype(np.uint8)
 if len(a)!=length:raise ValueError(a.shape)
 d=Path('vid')/name;d.mkdir(parents=True,exist_ok=True)
 for i,im in enumerate(a):cv.imwrite(str(d/f'{i:03d}.jpg'),im[:,:,::-1],[cv.IMWRITE_JPEG_QUALITY,98,cv.IMWRITE_JPEG_SAMPLING_FACTOR,cv.IMWRITE_JPEG_SAMPLING_FACTOR_444])
 imgs=[str(d/f'{idx:03d}.jpg')for idx in np.linspace(0,len(a)-1,8).astype(int)]
 make(imgs,4,290,round(290*h/w),str(d/'grid.jpg'))
 print('Done',name,'in',round(time.monotonic()-tm,2),torch.cuda.max_memory_allocated()/1.e9,flush=True)
def queue():
 d=Path('motion')
 for p in sorted(d.glob('*.json')):
  info=json.loads(p.read_text())
  try:
   shoot(**info);p.replace(p.with_suffix('.done'))
  except Exception:
   p.replace(p.with_suffix('.fail'));raise
if __name__=='__main__':
 if '--test' in sys.argv:
  x=image('openL')
  print(x.shape,torch.cuda.is_available(),type(VAE()))
  n=WanFirstLastFrameToVideo.execute([],[],VAE(),640,720,13,1,image('actorsL'),x)
  print(n.result[2]['samples'].shape)
  print('PASS')
 else:
  try:queue()
  finally:
   import gc
   mm.unload_all_models()
   for func in (encode,load,enc,VAE):func.cache_clear()
   gc.collect()
