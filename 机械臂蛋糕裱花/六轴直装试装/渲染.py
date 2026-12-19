"""Run in Blender with this project's .blend open to export the silent preview frames."""
import bpy,os
from pathlib import Path
s=bpy.context.scene
out=Path(os.environ['B601_RENDER']);out.mkdir(exist_ok=True,parents=True)
p=bpy.context.preferences.addons['cycles'].preferences
try:
    p.compute_device_type='OPTIX';p.refresh_devices()
    for d in p.devices:d.use=d.type=='OPTIX'
    if any(d.use for d in p.devices):s.cycles.device='GPU';s.cycles.denoiser='OPTIX'
except TypeError:pass
s.render.use_persistent_data=True
def shot(k,i,path):
    s.frame_set(i)
    s.camera=next(o for o in s.objects if o.type=='CAMERA' and o.name[0]==k)
    s.render.filepath=str(path);bpy.ops.render.render(write_still=True)
shot('A',230,Path(__file__).parent/'六轴直装.png')
s.render.resolution_x=1280;s.render.resolution_y=800;s.cycles.samples=5
s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=96
for i in range(1,s.frame_end+1):
    k='A' if i<34 or i>=225 else 'B' if i<98 or i>=164 else 'D'
    shot(k,i,out/f'{i:03}.jpg')
