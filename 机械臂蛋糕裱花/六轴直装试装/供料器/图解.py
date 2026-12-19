"""Full-size annotated service sheets, generated from the Blender inspection renders."""
from pathlib import Path
import math,functools
from PIL import Image,ImageDraw,ImageFont
P=Path(__file__).resolve().parent;S=P/'看图';fpath='/usr/share/fonts/opentype/noto/NotoSansCJK-'
paper='#F7F6F1';ink='#152F39';muted='#48606A';rule='#CDDBD9';teal='#016E6B';berry='#923551';umber='#994713';white='#ffffff'
def pict(k):return Image.open(next(S.glob(k+'-*.png'))).convert('RGBA')
def start(w,h):
 global im,d,W,H
 W=w;H=h;im=Image.new('RGB',(w*2,h*2),paper);d=ImageDraw.Draw(im)
def dot(p,r,c):
 x,y=p;d.ellipse(tuple(round(k*2) for k in (x-r,y-r,x+r,y+r)),fill=c)
def line(points,c=rule,width=1.05):
 d.line([(round(x*2),round(y*2)) for x,y in points],fill=c,width=round(width*2),joint='curve')
def rect(x,y,w,h,c,r=0):
 d.rounded_rectangle([x*2,y*2,(x+w)*2,(y+h)*2],radius=r*2,fill=c)
@functools.lru_cache(None)
def font(z,bold,roman):
 return ImageFont.truetype(('/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf') if roman else fpath+('Bold' if bold else 'Regular')+'.ttc',z*2)
def txt(x,y,string,size,c=ink,b=False,a='lm',e=False):
 d.text((x*2,y*2),string,font=font(size,b,e),fill=c,anchor=a)
def badge(x,y,letter,c=teal,r=15):
 dot((x,y),r,c);txt(x,y,letter,round(r*1.12) if len(letter)==1 else round(r*.83),white,True,'mm',True)
def header(title,sub,code):
 rect(45,33,6,75,teal)
 txt(69,47,'D17    /    莫比乌斯队      ·      B601-RS     /     M7',17,berry,True)
 txt(67,86,title,37,ink,True)
 txt(W-47,49,code,17,teal,True,'rm',True);txt(W-47,88,sub,18,muted,False,'rm')
 line([(45,132),(W-45,132)])
def paste(a,x,y,w,h=None):
 a=a if isinstance(a,Image.Image) else pict(a)
 if h==None:h=round(w*a.height/a.width)
 a=a.resize((round(w*2),round(h*2)),Image.Resampling.LANCZOS)
 im.paste(a,(round(x*2),round(y*2)),a)
def store(filename):
 im.save(S/(filename+'.png'),optimize=True)
def tag(x,y,letter,tx,ty,col=teal):
 line([(x,y),(tx,ty)],col,1.38);dot((tx,ty),2.6,col);badge(x,y,letter,col,16.3)
def explode():
 start(1760,1100)
 header('供料器装配分解图','硬料 18 件  /  TPU 唇圈 1 件  /  原机驱动组件 1 套','01    /    EXPLODED VIEW')
 ox=-38;oy=146
 paste('02',ox,oy,1300,897)
 # Leaders stay outside printable surfaces except for the small location dot.
 for k,x,y,u,v,c in [
 ('A',595,811,610,733,teal),('B',570,347,485,326,teal),('C',581,93,475,136,teal),('F',200,184,310,201,teal),
 ('H',649,304,707,255,teal),('I',634,85,715,119,teal),('J',800,137,797,203,berry),('G',981,193,899,228,teal),
 ('E',1038,342,975,413,teal),('Q',1101,553,1140,492,teal),('R',1198,361,1172,422,teal),
 ('D',100,664,177,642,teal),('K',1148,601,1077,614,teal),('M7',131,474,224,447,umber)]:
  tag(ox+x,oy+y,k,ox+u,oy+v,c)
 txt(74,oy+332,'原装 16 齿',16,umber,True);line([(165,oy+333),(206,oy+333)],umber,1.3);dot((210,oy+333),2.3,umber)
 txt(110,oy+792,'两组穿过压盖',17,muted,True)
 txt(853,oy+792,'两组固定料筒',17,muted,True)
 x=1226;line([(x,161),(x,988)])
 x+=37;txt(x,177,'零件编号与数量',23,ink,True)
 txt(1704,177,'每台',16,muted,False,'rm')
 rows=[('A','底座与双鞍座','1'),('B','M7 压座与齿条导槽','1'),('C','防抬压盖','1'),('D','横销','4'),('K','防退小键','4'),('F','模数 1 齿条与推杆','1'),('G','活塞前芯','1'),('H','活塞后环','1'),('I','活塞方销','1'),('J','TPU 薄唇密封圈','1'),('E','料筒与插管嘴','1'),('Q','管夹榫片','1'),('R','管夹槽片','1'),('M7','电机、后座、转接盘和齿轮','1 套')]
 for j,(k,label,number) in enumerate(rows):
  y=233+49*j+10*(j>=5)+10*(j>=10)+10*(j>=13)
  c=berry if k=='J' else umber if k=='M7' else teal
  badge(x+15,y,k,c,14.5);txt(x+49,y,label,19,ink,k in ('J','M7'));txt(1704,y,number,19,c,True,'rm')
  if j in (4,9,12):line([(x,y+29),(1706,y+29)])
 txt(x,955,'J 与 J0 选一枚。外接软管另配。',16,muted)
 line([(45,1010),(1715,1010)])
 txt(47,1052,'按图中字母找同名 STL。新增结构使用插销连接，电机保留原厂紧固件。',18,ink,True)
 txt(1710,1052,'单位  mm     /     试装模型    ·    未经实物承压验证',16,muted,False,'rm')
 store('00-供料器分解与清单')
def cropalpha(a,margin=5):
 return a.crop((max(0,a.getbbox()[0]-margin),max(0,a.getbbox()[1]-margin),min(a.width,a.getbbox()[2]+margin),min(a.height,a.getbbox()[3]+margin)))
def boximage(n,x,y,w,h,trim=True):
 a=pict(n)
 if trim:a=cropalpha(a)
 wi=min(w,h*a.width/a.height);he=wi*a.height/a.width
 paste(a,x+(w-wi)/2,y+(h-he)/2,wi,he)
def sub(x,y,no,header):
 badge(x+15,y,no,teal,15);txt(x+44,y,header,22,ink,True)
def assembly():
 start(1670,1115)
 header('活塞、料筒与管夹','三种驱动共用同一套料筒和活塞','02    /    ASSEMBLY')
 line([(837,157),(837,986)]);line([(46,590),(1624,590)])
 sub(48,178,'1','把唇圈套到白色前芯上，再装后环')
 a=pict('06');a=a.crop((0,0,round(a.width*.83),a.height))
 paste(a,96,177,642)
 for k,x,y,u,v in [('F',193,312,242,413),('H',376,493,424,465),('J',570,510,542,479),('G',709,383,659,452),('I',528,281,447,302)]:
  tag(x,y,k,u,v,berry if k=='J' else teal)
 txt(49,548,'J 的开槽面朝出料口。H 的大方孔向上，圆孔向下。',18,muted)
 sub(873,178,'2','插入推杆，对齐孔后从上面穿入方销')
 boximage('08',876,224,710,257)
 txt(875,513,'F 可换成手推杆 U。I 不得突出，轻拉推杆确认没有脱开。',17,muted)
 txt(875,548,'从料筒方口一侧装入，先试滑动，卡滞就停。',18,muted)
 sub(48,637,'3','软管套到底，再把管夹两片滑合')
 a=pict('21');a=a.crop((int(.24*a.width),int(.19*a.height),a.width,int(.93*a.height)))
 boxp=min(540,245*a.width/a.height)
 paste(a,114,685,boxp)
 txt(455,749,'内径 12  /  外径 14 mm',20,teal,True)
 txt(455,791,'从根部托住金色榫片 Q。',17,muted)
 txt(455,827,'从倒钩一侧把 R 推向 Q，',17,muted)
 txt(455,859,'直到碰到挡边。',17,muted)
 txt(48,960,'只夹直管段，试拉不脱再低压试料。滑脱或渗漏就停用。',17,muted)
 sub(873,637,'4','落入底座，装压盖，再插横销')
 boximage('22',965,667,485,214)
 txt(875,904,'先装电机和 B，放入带活塞的料筒，轻转齿轮对齿。',17,muted)
 txt(875,940,'盖上 C，插入四根 D，再从上向下各插一枚 K。',17,muted)
 line([(45,1001),(1626,1001)])
 txt(47,1052,'先断电装拆。不要使用原夹爪自动回零，确认通畅后才可低速、限扭试动。',18,ink,True)
 txt(1620,1052,'试装模型    /    仅用于非食用演示',16,muted,False,'rm')
 store('00-活塞和管夹装法')
def choose():
 start(1670,1090)
 header('按可用时间选打印盘','一套料筒，三种驱动。按一条路线打印即可。','03    /    PRINT GUIDE')
 rows=[
  ('24','直推 · 先验证出料','07  +  03','先印 7 个硬料件和 2 枚备选唇圈，实际装一枚。','手推顺畅后补 08，拔出方销，用齿条 F 换掉 U。'),
  ('01','电机驱动 · 主方案','01  +  02  +  03','复用第七电机、后座、转接盘和 16 齿齿轮。','256 mm 方盘能放下时，可用 06 替代 01 和 02。'),
  ('05','全打印手拧 · 免接电','01  +  02  +  03  +  04','从 02 盘删掉压盖 C，用 N 替换。','把 L 放进电机位，装好盖子后从上方插入旋钮 P。')]
 for i,(n,name,seq,a,b)in enumerate(rows):
  y=155+270*i
  if i:line([(46,y-9),(1624,y-9)])
  if n=='24':boximage(n,80,y+6,470,235)
  else:boximage(n,70,y,470,247,False)
  txt(584,y+46,name,25,ink,True)
  txt(1605,y+46,seq,25,teal,True,'rm',True)
  txt(584,y+111,a,20,muted);txt(584,y+153,b,20,muted)
  q=['A2L 常规试切约 2 小时 41 分钟，含两枚 TPU 唇圈。','A2L 常规试切，06 与 03 合计约 11 小时 27 分钟。','手拧旋钮仅供低力手动试验，不能装到电机上。'][i]
  txt(584,y+205,q,18,berry,True)
 line([(46,969),(1624,969)])
 txt(47,1013,'03 单独用 TPU。00 试配，05 补印活塞，09 在机械臂端加装打印管夹。',18,ink,True)
 txt(1621,1013,'所有 3MF 均为模型盘，导入后选本机工艺。',16,muted,False,'rm')
 store('00-打印选择')

def dimension():
 import trimesh as tr, numpy as np
 from itertools import pairwise
 start(1690,1190)
 header('料筒与活塞配合尺寸','单位 mm    /    剖面取自打印模型    /    尺寸为设计值','04    /    DIMENSIONS')
 pal={'E':('#a5ddd4','#087871'),'F':('#eda3ab','#a3475e'),'H':('#c6758f','#8b2949'),'G':('#eee4ce','#827250'),'I':('#f5be67','#a75516'),'J':('#394757','#182840'),'软管':('#f5c0c8','#ae5469')}
 def fmt(p):return tuple(round(v*2) for v in p)
 def section(k,tf,area,trans=0):
  a=tr.load_mesh(P/'模型参考'/(k+'.stl'));s=a.section([0,1,0],[0,14.21,0])
  overlay=Image.new('RGBA',im.size);o=ImageDraw.Draw(overlay)
  for v in s.discrete:
   pts=[fmt(tf(x+trans,z-75.5)) for x,_,z in v]
   o.polygon(pts,fill=pal[k][0]);o.line(pts,width=3,fill=pal[k][1],joint='curve')
  r=tuple(int(i*2) for i in area);tmp=overlay.crop(r);im.paste(tmp,(r[0],r[1]),tmp)
 def arrow(p,q,c):
  u=np.array(p,dtype=float);v=np.array(q,dtype=float);uv=(v-u)/np.linalg.norm(v-u)
  xu=uv[::-1]*[1,-1.]
  line([p,q],c,1.28)
  for x in (u,v):
   v1=x+uv*10
   d.polygon([fmt(t) for t in [x,v1+xu*3.7,v1-xu*3.7]],fill=c);uv=-uv
 def horiz(x0,x1,base,y,value,c=muted):
  if type(base) in (int,float):base=[base,base]
  for x,b in zip([x0,x1],base):line([(x,b),(x,y-8 if y<b else y+8)],c,.85)
  arrow((x0,y),(x1,y),c)
  txt((x0+x1)/2,y-22,value,17,c,True,'mm')
 def vert(x,y0,y1,start,value,c=muted,off=0):
  for y in [y0,y1]:line([(start,y),(x+6 if start<x else x-6,y)],c,.8)
  arrow((x,y0),(x,y1),c)
  txt(x-13 if x<start else x+13,(y0+y1)/2+off,value,18,c,True,'rm' if x<start else 'lm')
 box=(43,165,1126,715)
 tf=lambda x,z:(161+(x-60)*8.12,439-z*8.12)
 for k in ('软管','E','F','G','H','I','J'):section(k,tf,box)
 bx=lambda v:tf(v,0)[0];bz=lambda v:tf(0,v)[1]
 for x in range(50,1113,29):line([(x,439),(x+17,439)],'#597A81',.75)
 horiz(bx(60),bx(164.5),[bz(25)-4,bz(6.1)-14],193,'料筒全长  104.5')
 horiz(bx(139.5),bx(164.5),[bz(6.1)-10,bz(6.1)-10],305,'插管段  25')
 horiz(bx(88),bx(118),[bz(17.65),bz(17.65)],bz(10),'行程  30',berry)
 vert(bx(113),bz(18.8),bz(-18.8),bx(116),'Ø37.6',teal,34)
 vert(bx(164.5)+53,bz(4.75),bz(-4.75),bx(164.5)+2,'Ø9.5',teal)
 vert(bx(60)-33,bz(25),bz(-25),bx(60)-4,'50',off=65)
 horiz(bx(60),bx(66),[bz(-25)+2,bz(-25)+2],690,'6')
 line([(bx(104),bz(-22)),(bx(104),659),(655,659)],teal,1.25)
 txt(666,659,'筒身外径 Ø44，单边壁厚 3.2',17,teal,True)
 txt(325,244,'活塞位置为推进行程的起点',16,muted)
 line([(1143,164),(1143,698)])
 txt(1183,194,'运动换算',23,ink,True)
 txt(1183,254,'1.11 mL',36,teal,True)
 txt(1183,296,'齿条每前进 1 mm 的理论排量',18,muted)
 txt(1183,373,'33.31 mL',36,teal,True)
 txt(1183,414,'30 mm 有效行程，齿轮约转 214.9°',18,muted)
 line([(1183,461),(1636,461)])
 txt(1183,503,'软管需要先灌满',22,berry,True)
 txt(1183,553,'内径 12 × 长 670，空管容积约 76 mL。',17)
 txt(1183,593,'预灌并排气后，再装填料筒。',17)
 txt(1183,633,'回抽量受齿隙、管壁弹性和气泡影响。',17)
 line([(45,737),(1645,737)])
 txt(48,785,'活塞上侧局部',22,ink,True);txt(787,785,'出料方向  →',18,teal,True,'rm')
 tf=lambda x,z:(77+(x-70)*34.8,885+(18.8-z)*34.8)
 for k in ('E','H','I','G','J'):section(k,tf,(46,814,792,1080))
 line([(50,885),(793,885)],teal,1.05)
 for k,x,y,xx,yy,c in [('H',308,1020,333,969,berry),('I',196,1037,201,986,umber),('J',491,1032,493,959,ink),('G',732,1021,669,982,umber)]:
  tag(x,y,k,xx,yy,c)
 txt(841,787,'唇圈与沟槽',22,ink,True)
 for i,(label,n) in enumerate([('活塞外径','Ø36.9'),('槽底直径   /   槽宽','Ø32.1   /   3.9'),('J 自由外径   /   J0 低干涉','Ø37.76   /   Ø37.60'),('可选购的圆截面 O 形圈','内径 32 × 线径 3')]):
  y=847+i*62;txt(841,y,label,18,muted);txt(1633,y,n,20,ink,True,'rm');line([(842,y+30),(1635,y+30)])
 line([(45,1105),(1645,1105)])
 txt(48,1146,'唇圈剖面的凹槽朝右。J 与 J0 二选一，如换用橡胶 O 形圈，取下打印圈。',17,ink,True)
 txt(1635,1146,'理论体积不包含空气压缩与泄漏。',16,muted,False,'rm')
 store('00-料筒与密封尺寸')

def drive_install():
 from PIL import ImageEnhance
 start(1740,1140)
 header('第七电机怎样装进底座','后座留在电机上。先断电，再拆装。','05    /    MOTOR MOUNT')
 line([(633,164),(633,1008)]);line([(1188,164),(1188,1008)])
 sub(46,184,'1','保留原机传动组件')
 sub(671,184,'2','齿轮朝上，后座对槽')
 sub(1228,184,'3','确认落平，再放导槽')
 # Staggered components shown for identification only.
 boximage('07',63,240,327,658)
 for label,fn,x,y,ex,ey in [
 ('16 齿轮','带原固定件',405,282,252,282),
 ('金属转接盘','短 D 形轴',405,414,298,425),
 ('M7 电机','平面转子',405,590,334,597),
 ('定子后座','连同线夹保留',405,812,346,845)]:
  line([(ex,ey),(x-18,ey),(x-18,y)],teal,1.3);dot((ex,ey),3,teal)
  txt(x,y,label,21,ink,True);txt(x,y+36,fn,17,muted)
 txt(49,941,'左图拆开仅为辨认零件。',18,berry,True)
 txt(49,975,'保留原装紧固件，转接盘不必从转子拆下。',17,muted)
 def enhance(k):
  a=pict(k)
  alpha=a.getchannel('A')
  a=ImageEnhance.Contrast(a.convert('RGB')).enhance(1.16)
  a=ImageEnhance.Brightness(a).enhance(.96)
  a.putalpha(alpha)
  return cropalpha(a)
 a=enhance('27');paste(a,688,236,414)
 txt(670,732,'两个端子朝机架两侧，线束从侧槽引出。',17,muted)
 # Seat crop, camera is looking down with tool end on the left.
 a=pict('26').rotate(180)
 a=ImageEnhance.Brightness(a).enhance(.97)
 ax,ay,w=666,781,210
 sc=w/87
 x0,y0=int((52-43.5)/194*a.width),int(a.height/2+(5-43.5)/194*a.width)
 side=round(a.width*87/194)
 paste(a.crop((x0,y0,x0+side,y0+side)),ax,ay,w,w)
 for dx in (-13.435,13.435):
  for dy in (-13.435,13.435):
   x1=ax+w/2+dx*sc;y1=ay+w/2-dy*sc
   d.ellipse(((x1-9.8)*2,(y1-9.8)*2,(x1+9.8)*2,(y1+9.8)*2),outline=berry,width=3)
 txt(896,805,'四处避让凹坑',19,berry,True)
 txt(896,847,'Ø8 mm，深 1.6 mm',17,muted)
 txt(896,895,'靠后座凸耳限制转动。',17,ink)
 txt(896,935,'不要求沉孔空着。',17,ink)
 a=enhance('28');paste(a,1216,236,480)
 txt(1226,661,'后座要贴底，不能靠插销硬压。',17,muted)
 boximage('09',1251,695,385,222)
 txt(1226,946,'B 压住固定外圈，F 的齿面朝向齿轮。',17,ink)
 txt(1226,980,'轻微转动对齿，确认转接盘不蹭 B。',17,muted)
 line([(46,1031),(1694,1031)])
 txt(47,1080,'如果后座与电机脱开、线夹受力或齿轮卡住，先用 07 手推筒试料。',18,berry,True)
 txt(1691,1080,'装好压盖和四组销键之后，才可考虑试动。',16,muted,False,'rm')
 store('00-第七电机安装')
def wrist():
 start(1720,1000)
 header('机械臂端的打印管夹','有合适的卡箍就跳过这一页。支架无需重打。','06    /    OPTIONAL CLIP')
 desc=[('29','先放槽片 R','先不套软管。把紫色槽片 R 放在靠支架的一侧，','凹面朝管心，停在倒钩下方。'),
       ('30','再套软管，送进榫片 Q','软管套到根部，金色 Q 从外侧靠上。','两条凸榫对齐 R 的槽，挡边朝花嘴。'),
       ('31','沿管轴向下推合','把 R 顺着榫滑向花嘴，到挡边为止。','只夹直段。卡滞时退回检查，不要硬压。')]
 for i,(k,title,first,second) in enumerate(desc):
  x=45+i*551
  if i:line([(x-17,166),(x-17,733)])
  sub(x,181,str(i+1),title)
  paste(k,x,223,517)
  txt(x,703,first,17,ink);txt(x,741,second,17,ink)
 line([(45,785),(1675,785)])
 a=pict('32');paste(a.crop((337,304,1260,1147)),44,793,204)
 txt(264,839,'沿软管看，管夹长边横跨支架。',21,teal,True)
 txt(264,886,'09 是额外一对 Q、R，供料器端已有一对。',18,muted)
 txt(264,935,'适配软管内径 12、外径 14 mm，试拉不脱后再用手推筒试漏。',17,muted)
 line([(1018,812),(1018,955)])
 txt(1050,840,'临时试装件',21,berry,True)
 txt(1050,888,'已有金属卡箍时，两者选一种。',18,ink)
 txt(1050,932,'管夹滑移、翘起或漏料就停用。',18,ink)
 store('00-末端管夹选装')
if __name__=='__main__':
 explode();assembly();choose();dimension();drive_install();wrist()
