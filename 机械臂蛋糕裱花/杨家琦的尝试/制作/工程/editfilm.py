"""Make a portable Blender sequencer reconstruction of the film from its clean stems."""
import os,sys,json,bpy,warnings
from pathlib import Path
warnings.filterwarnings("ignore",category=DeprecationWarning)
T=Path(os.environ['T']);P=T/'制作';work=Path(os.environ['W'])
trial=os.getenv('TRIAL')=='1'
show=os.getenv('TYB_EXHIBIT')=='1'
label='现场剪辑' if show else '剪辑'
out=work/'testedit.blend' if trial else P/('同一笔-'+label+'工程.blend')
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.name='同一笔   /   D17 莫比乌斯队'+('   /   现场版' if show else '')
s.render.resolution_x=2048;s.render.resolution_y=1152;s.render.resolution_percentage=100
s.render.fps=24;s.render.fps_base=1;s.frame_start=1;s.frame_end=720
s.render.use_sequencer=True;s.render.use_compositing=False
s.render.image_settings.media_type='VIDEO';s.render.image_settings.file_format='FFMPEG'
s.render.ffmpeg.format='MPEG4';s.render.ffmpeg.codec='H264'
s.render.ffmpeg.audio_codec='AAC';s.render.ffmpeg.audio_bitrate=256
s.render.ffmpeg.audio_mixrate=48000
s.render.ffmpeg.constant_rate_factor='PERC_LOSSLESS'
s.render.filepath='//render/同一笔-'+label
s.view_settings.view_transform='Standard';s.view_settings.look='None'
s.sequencer_colorspace_settings.name='sRGB'
s.render.dither_intensity=0.
s.sync_mode='AUDIO_SYNC'
e=s.sequence_editor_create()
for i,n in enumerate(['首尾配乐','动作及环境','女声旁白','工坊 / 合屏','未来住宅','年代','片名','落款'],start=1):e.channels[i].name=n
for n,key,channel,a,w in [
 ('古 / 石墨落纸','01-工坊',4,0,120),('今 / 旧册展开','01-住宅',5,0,120),
 ('古 / 拿起裱花袋','02-工坊',4,120,120),('今 / 选择第五枚','02-住宅',5,120,120),
 ('古 / 左侧手腕','03-工坊',4,240,240),('今 / 右侧花嘴','03-住宅',5,240,240),
 ('手稿与蛋糕','04-',4,480,144),('落款','05-',4,624,96)]:
 if trial and a<240:key='03-工坊' if channel==4 else '03-住宅'
 if trial and a==624:key='04-'
 p=next((P/'分轨').glob(key+'*.mp4'))
 x=e.strips.new_movie(n,str(p),channel,a+1)
 x.transform.offset_x=(-512 if channel==4 else 512) if a<480 else 0
 x.blend_type='ALPHA_OVER'
 if trial:x.frame_final_duration=w
 assert int(x.frame_final_duration)==w,(n,x.frame_final_duration,w)
 x.color_tag='COLOR_02' if channel==4 else 'COLOR_04'
for i,n in enumerate(['首尾配乐','动作及环境','旁白'],start=1):
 y=e.strips.new_sound(n,str(P/'声音'/(n+'.wav')),i,1)
 y.show_waveform=True
 y.color_tag='COLOR_06' if i==3 else 'COLOR_05'
 assert y.frame_final_duration==720
for i,(n,start,end,up,down) in enumerate([('01-年代',3,54,15,40),('02-片名',636,720,659,0),('03-队名',646,720,671,0)],start=6):
 y=e.strips.new_image(n,str(P/'字幕图层'/(n+'.png')),i,start+1)
 y.frame_final_duration=end-start
 y.blend_type='ALPHA_OVER'
 y.alpha_mode='STRAIGHT'
 y.color_tag='COLOR_03'
 for frame,alpha in [(start+1,0.),(up+1,1.)]+([(down+1,1.),(end,0.)]if down else []):
  y.blend_alpha=alpha
  y.keyframe_insert('blend_alpha',frame=frame)
if show:
 folder=P/'人物近景'
 for c,name,position in [(9,'工坊-握袋',-512),(10,'住宅-机械腕',512)]:
  e.channels[c].name=name
  y=e.strips.new_movie(name,str(folder/(name+'.mp4')),c,301)
  y.transform.offset_x=position
  y.blend_type='ALPHA_OVER'
  y.color_tag='COLOR_02' if c==9 else 'COLOR_04'
  assert y.frame_final_duration==60 and y.frame_final_end==361
 e.channels[11].name='旁白字幕'
 for j,(start,last) in enumerate([(24,95),(509,576)],1):
  key='字幕-'+str(j)
  y=e.strips.new_image(key,str(folder/(key+'.png')),11,start+1)
  y.frame_final_duration=last-start+1
  y.alpha_mode='STRAIGHT';y.blend_type='ALPHA_OVER'
  y.color_tag='COLOR_03'
  for frame,alpha in [(start,0.),(start+4,1.),(last-4,1.),(last,0.)]:
   y.blend_alpha=alpha
   y.keyframe_insert('blend_alpha',frame=frame+1)
for frame,n in [(0,'01  同一张纸'),(54,'描第五枚'),(120,'02  选择构图'),(180,'第五枚'),(201,'确认'),(240,'03  同一个手势'),(300,'二'),(360,'三'),(420,'四'),(480,'04  这一代添的一笔'),(555,'收尖'),(561,'合屏'),(624,'05  落款')]:
 s.timeline_markers.new(n,frame=frame+1)
for y in e.strips:y.select=False
for a in bpy.context.screen.areas:
 if a.type=='VIEW_3D':
  a.type='SEQUENCE_EDITOR';v=a.spaces.active;v.view_type='SEQUENCER_PREVIEW'
  v.show_region_ui=False
  if hasattr(v,'show_region_toolbar'):v.show_region_toolbar=False
  with bpy.context.temp_override(area=a,region=next(r for r in a.regions if r.type=='WINDOW')):
   try:bpy.ops.sequencer.view_all()
   except RuntimeError:pass
 if a.type=='PROPERTIES':a.spaces.active.context='OUTPUT'
info=bpy.data.texts.new('剪辑说明.txt')
info.write('同一笔   D17 莫比乌斯队\n\n请将本工程保留在制作文件夹中，分轨、声音、字幕图层须与它一起移动。\n底部三个音轨依次为配乐、动作和旁白。\n画面分为左右两轨，20 秒合屏后为一轨。上方三轨可独立更换年代、片名、落款。\n24 fps，1 到 720 帧。按空格预览，渲染动画将输出到 render 子目录。\n')
if show:
 info.write('现场版还要带上「人物近景」文件夹。第 9、10 轨是 301 至 360 帧的同步收腕。第 11 轨是两句普通话字幕。隐藏这三轨即可回到原片。工程保留 2048×1152 的画面，交付的现场视频已另行缩至 1920×1080。\n')
s.frame_set(321 if show else 36)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True,relative_remap=True)
if not trial:
 bpy.ops.file.make_paths_relative()
 bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
print('SAVED',out,len(e.strips))
