import bpy,os
from pathlib import Path
s=bpy.context.scene
e=s.sequence_editor
show=any(strip.channel==11 for strip in e.strips)
out=Path(os.environ['W'])/('showtest' if show else 'edittest')
out.mkdir(exist_ok=True)
assert len(e.strips)==(18 if show else 14)
assert s.render.fps==24 and (s.frame_start,s.frame_end)==(1,720) and s.render.resolution_x==2048 and s.render.resolution_y==1152
if show:
 assert len([x for x in e.strips if x.channel==11])==2
 for x in e.strips:
  if x.channel in [9,10]:
   assert x.frame_final_start==301 and x.frame_final_end==361
for x in e.strips:
 p=x.sound.filepath if x.type=='SOUND' else x.filepath if x.type=='MOVIE' else x.directory
 if not os.getenv('TRIAL'):assert p.startswith('//'),p
 file=Path(bpy.path.abspath(p))
 if x.type=='IMAGE':file=file/x.elements[0].filename
 assert file.is_file(),file
 print(x.name,x.channel,int(x.frame_final_start),int(x.frame_final_duration))
s.render.image_settings.media_type='IMAGE'
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
frames=[20,73,144,181,210,237,262,389,476,511,565,602,626,653,709]
if show:frames+=[24,26,31,91,95,299,300,318,351,359,360,509,532,572,576,718]
for f in sorted(frames):
 s.frame_set(f+1);s.render.filepath=str(out/f'{f:03d}.png');bpy.ops.render.render(write_still=True)
print("EDIT OK",len(e.strips))
