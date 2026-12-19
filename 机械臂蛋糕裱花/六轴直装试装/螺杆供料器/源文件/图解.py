"""Annotated service and selection sheets, based only on the Blender renders of released geometry."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
import math,functools,json
P=Path(__file__).resolve().parents[1];R=P/'图片'
base='/usr/share/fonts/opentype/noto/NotoSansCJK-'
ink='#112E37';fg='#304E57';teal='#036760';plum='#832C4A';bronze='#9C430D';mute='#52707B'
paper='#F5F6F1';tile='#E1EBEA';line='#C5D4D4';white='#FFFFFF';dark='#123843';pale='#BAE7DA';citrus='#FFB464'
@functools.lru_cache(None)
def font(sz,w):
 return ImageFont.truetype(base+w+'.ttc',int(sz*2),index=2)
def txt(x,y,s,sz=18,c=ink,w='Regular',a='lm',maxlen=0):
 x=int(x*2);y=int(y*2)
 f=font(sz,w)
 if maxlen:
  while g.textlength(s,font=f)>maxlen*2:sz-=.5;f=font(sz,w)
  assert sz>=13.0,(sz,s)
 g.text((x,y),s,font=f,fill=c,anchor=a)
def xy(a):return tuple(round(i*2)for i in a)
def rect(box,c,r=0):
 if r:g.rounded_rectangle(xy(box),radius=r*2,fill=c)
 else:g.rectangle(xy(box),fill=c)
def stroke(p,c=teal,l=1.5):g.line([xy(v)for v in p],fill=c,width=round(l*2),joint='curve')
def dot(p,c=teal,r=3.2):
 x,y=p;g.ellipse(xy([x-r,y-r,x+r,y+r]),fill=c)
def pict(n,x,y,w,h,mode='contain',bg=None):
 m=Image.open(next(R.glob(f'{int(n):02d}-*.png'))).convert('RGBA')
 if bg:rect((x,y,x+w,y+h),bg)
 bounds=xy([w,h]);z=(ImageOps.fit if mode=='fill' else ImageOps.contain)(m,bounds,method=Image.Resampling.LANCZOS)
 img.paste(z,xy((x+w*.5-z.width*.25,y+h*.5-z.height*.25)),z)
def intro(h,num,title,sub):
 global img,g,H
 H=h;img=Image.new('RGB',(2560,h*2),paper);g=ImageDraw.Draw(img)
 rect([0,0,1280,121],dark)
 txt(42,29,'D17    /    莫比乌斯队       +       B601-RS       /       白豆沙裱花',15,pale,'Bold')
 txt(42,79,title,37,white,'Bold')
 txt(1236,30,'螺杆供料器     /     '+num,16,citrus,'Bold','rm')
 txt(1236,82,sub,18,white,'Medium','rm',610)
def save(name,foot='尺寸单位为 mm。模型用于断电试装，出料与承压尚未实测。'):
 stroke([(42,H-55),(1238,H-55)],line)
 txt(43,H-29,foot,16,fg,'Medium',maxlen=1000)
 txt(1238,H-29,'D17     /     2026.12.19',14,mute,'Bold','rm')
 img.save(R/('00-'+name+'.jpg'),quality=94,subsampling=0)
def tag(x,y,s,tx,ty,c=teal):
 x+=40;tx+=40;y+=131;ty+=131
 w=g.textlength(s,font=font(16,'Bold'))*.5+19
 if abs(tx-x)<w*.46:pos=(x,y+(-14 if ty<y else 14))
 else:pos=(x+(-1 if tx<x else 1)*w/2,y)
 stroke([pos,(tx,ty)],c,1.45);dot((tx,ty),white,4.6);dot((tx,ty),c,2.8)
 rect((x-w/2,y-14,x+w/2,y+14),c,6)
 txt(x,y-.7,s,16,white,'Bold','mm')
def exploded():
 intro(996,'01','装配分解图','沿轴向从左向右看。字母与 STL 文件名一致。')
 rect([0,121,1280,760],tile);pict(2,40,131,1200,628)
 for v in [(70,43,'原螺丝 × 4',95,88,plum),(215,57,'Y1  上下垫条',146,108,bronze),(124,182,'M7  裸电机',136,241,plum),
 (243,361,'原齿轮',206,274,plum),(261,225,'C  直套',267,278,plum),(346,104,'J  止退叉',330,168),
 (440,212,'F  后盖',338,255),(529,372,'S  螺杆',536,304),(73,543,'E  直装座',99,448,plum),
 (346,560,'A  后座',334,487),(759,47,'U  斗盖',767,110),(604,166,'G  小料斗',731,177),
 (952,195,'N  小插键',850,236),(934,263,'L  横闩',844,272),
 (731,420,'B  机筒',766,347),(1004,531,'D  滑脚',894,515),
 (968,425,'Q  榫片',1000,372,bronze),(1065,259,'R  槽片',1025,331,bronze),
 (1115,417,'硅胶管',1105,360,bronze),(537,461,'P × 2   横销',386,499,plum),(540,411,'K × 2   插键',400,444,plum)]:tag(*v)
 for x,title,s1,s2,c in [(42,'手轮试料','用 H 直插 S 的六角柄，保留一组 P 和 K。','不装电机、C 和 E，先敞口试料。',teal),
 (458,'电机试装','取下 H。保留 M7 原转接盘和原齿轮。','从背面穿四颗 M3 固定电机，再滑入 A。',plum),
 (877,'接管与换斗','Q 和 R 每端一对，适用外径 16 的软管。','大斗 G5 和盖 U5 替换 G 和 U。',bronze)]:
  txt(x,803,title,24,c,'Bold');txt(x,852,s1,17,fg,maxlen=365);txt(x,884,s2,17,fg,maxlen=365)
 save('装配分解图','图示 11 mm 杆长配 1 mm 垫条。装配前断电，原电机、金属件和四颗螺丝不用打印。')
def cards(num,title,sub,fname,data,foot):
 h=1334;intro(h,num,title,sub)
 for j,(n,head,s1,s2) in enumerate(data):
  x=40+611*(j%2);y=145+j//2*376
  rect((x,y,x+589,y+355),white,9)
  pict(n,x+1,y+1,587,232,'contain',tile)
  rect((x+13,y+13,x+58,y+47),dark,5)
  txt(x+35,y+29,f'{j+1:02}',19,white,'Bold','mm')
  if n==32:
   # Front view, projected axis x=50%, y=55.1%. Draw arrow from top over to the left.
   ox=x+294;oy=y+128;r=65
   arc=[(ox+r*math.cos(t/100),oy-r*math.sin(t/100))for t in range(25,298)]
   stroke(arc,teal,4);px,py=arc[-1]
   g.polygon([xy(v)for v in [(px-3,py+8),(px-7,py-11),(px+9,py-8)]],fill=teal)
  txt(x+18,y+259,head,22,ink,'Bold',maxlen=553)
  txt(x+18,y+297,s1,17.5,fg,maxlen=553)
  txt(x+18,y+325,s2,17.5,fg,maxlen=553)
 save(fname,foot)
def pages():
 cards('02','手轮版怎么装','08 一盘，或按顺序打印 01、02、03。','手轮与料筒',[
 (8,'从六角柄套入 F，再放 J','F 的长圆凸台朝螺旋，两个小插孔向上。','让 J 的两腿跨过轴颈，插到 S 的环槽里。'),
 (31,'将螺杆送入机筒 B','从 B 的方形法兰端插入，进料口朝上。','让 F 的圆凸台进入 B，两块方板平行贴近。'),
 (30,'从出料端滑入前脚 D','图为仰视。D 的 T 槽开口朝后盖。','沿 B 下方的长轨向后滑，封闭端留在出料口一侧。'),
 (12,'两块方板一起落入 A','A 带两道底槽的一面朝下。上孔穿 P1。','从销尾端将大插键 K1 向下插入，轻拉确认锁住。'),
 (13,'滑入 G，装短横闩 L 和小键 N','料斗从管嘴方向滑向后盖，窄尖端朝出口。','用 L 穿过轨道前孔，在尾孔落入小键 N。装好盖 U。'),
 (32,'套 H，朝出口看时逆时针试转','手轮插上六角柄，无锁扣。先手转一圈检查卡点。','停转后加少量豆沙，盖好，敞口接杯。先别接管。')],
 '固定底座再试。H 和电机只能选一个。卡顿、渗漏、底座抬起或出料停滞时立刻停转。')
 cards('03','裸电机四孔直装','保留 00 的 C。04 仅需一个 E 和一组 P、K，按杆长选垫条。','电机与直套',[
 (48,'确认圆形背面的四个空孔','只用靠里的四个 M3 空孔。外圈原螺丝不要动。','四孔对角 38 mm，上下左右相邻孔距 26.87 mm。'),
 (47,'11 mm 杆长选上图单缺口 Y1','从头底平面量到杆尖。10 mm 不垫，11 mm 用 Y1。','12 mm 用双缺口 Y2。上排、下排各一片，不叠加。'),
 (49,'先不装电机，量螺杆露出长度','螺丝穿过垫条和 7 mm 背板，头下贴平后测量。','四颗都以露出约 3 mm 为目标，达到 4 mm 别拧入。'),
 (15,'电机平背直接贴在 E 上','螺丝从后面穿入。垫条在螺丝头下，不能夹在电机和板之间。','四颗先用手轻旋，确认对孔后再对角逐步拧紧。'),
 (50,'单环端对原齿轮，六角端朝前','保留金属转接盘、短轴和原齿轮，拔下手轮 H。','C 单环套原齿轮。先理好线，避开转动的齿轮和直套。'),
 (16,'两根定位舌一起对准 A 底槽','对齐螺杆的六角柄，水平推进。原上销 P1 保留。','下孔穿 P2，另一侧插 K2。手动轻转确认没有偏斜。')],
 'W 上罩和第三组销键已取消。电动时须隔离裸露的旋转件，固定线束和底座。无防护时只用手轮。')
 cards('04','两端接管','本页仅对应内径 12、外径 16 的硅胶管。','硅胶管安装',[
 (14,'认清管夹的两片','金色 Q 带凸榫和挡边，紫色 R 带槽。','每一端用一对。旧版外径 14 的管夹不能混用。'),
 (26,'先放靠支架侧的 R','还没套软管时，先把 R 从接头上方横向放入。','沿接头下移，先停在倒钩下方，留出 Q 的位置。'),
 (27,'管子推到底，再放外侧 Q','把软管越过倒钩，套入约 25 mm。','Q 从开放侧靠上直管段，小挡边朝接头根部。'),
 (28,'沿管轴把 R 向花嘴方向推','R 的两槽对准 Q 的两榫，滑到挡边为止。','确认两片都贴合，不夹偏、不切管，轻拉不滑。'),
 (29,'沿管看长边方向','管夹长边要横跨支架，避免与双加强筋干涉。','供料端同理，R 从倒钩侧向机筒根部滑合。'),
 (22,'先留长，再比划每个工作位置','图中 67 cm 仅对应此姿态。软管不能折、扯或擦臂。','先敞口，再试短管，最后接花嘴。每次拆前卸压。')],
 '06 盘含 Q 两片、R 两片。夹紧力、管材硬度、弯曲半径和耐压都需实物核对。出现鼓包或滑移立即停机。')
if __name__=='__main__':exploded();pages()
def quick():
 intro(1186,'00','先确定打哪几盘','正转送豆沙，停转收尾。默认无需自动回抽。')
 pict(3,40,146,586,331,'fill')
 pict(1,653,146,586,331,'fill')
 for x,head,sub,c in [(40,'先手动试料','08 整盘，或 01 ＋ 02 ＋ 03。二选一。',teal),(653,'再加装第七电机','保留 00 的 C，再补 04。先摘手轮 H。',plum)]:
  txt(x,510,head,24,c,'Bold');txt(x,551,sub,19,fg,'Medium')
 rect((40,588,1238,837),tile,10)
 for j,(n,a,b)in enumerate([('00','先验证原齿轮、六角柄和试转环','约 51 分钟。C 留作正式联轴套，T1 和 T2 只试配。'),('08','赶时间，256 方盘一次试手轮','约 7 小时 13 分。若已打 01 和 02，只补 03。'),('04','四孔直装座、垫条、一组销键','约 1 小时 31 分。头下杆长 11 mm 用两片 Y1。'),('06','内 12 外 16 的两端管夹','约 23 分钟。用旧款 12 × 14 软管时，沿用旧夹。')]):
  y=623+j*60
  if j:stroke([(61,y-30),(1219,y-30)],line)
  rect((60,y-18,114,y+18),dark,6);txt(87,y-1,n,18,white,'Bold','mm')
  txt(134,y,a,20,ink,'Bold',maxlen=455);txt(633,y,b,18,fg,maxlen=570)
 pict(4,40,864,501,236,'fill')
 for j,(head,sub)in enumerate([('先敞口，再接管，最后接花嘴','手轮在左时，站在手轮端朝出口看，逆时针轻转。'),('补料只开盖','停转、断电并确认卸压。小斗刻线约 55 mL，大斗约 443 mL。'),('先看停转时的花尾','管子鼓起、接头位移、后盖漏料或转不动时立刻停。')]):
  y=885+79*j;txt(573,y,head,20,teal,'Bold');txt(573,y+33,sub,17,fg,maxlen=651)
 save('先看这张','时间为 A2L 离线估算。3MF 仅含几何，按层、关支撑、原朝向、100% 比例，切片参数见说明。')
if __name__=='__main__':quick()

def bent():
 intro(1112,'05','90° 弯头的四种方向','两侧端口保持水平。只调整机身安装朝向，别硬扭插头。')
 for j,(n,head,s1) in enumerate([(43,'向上','上方留空，预留自然弯曲余量。'),(44,'向下','先查桌面。若会顶线，可将机身绕轴转 180° 再装。'),(45,'向后','检查背板和螺丝刀通道。固定好电机后再接线。'),(46,'向前','固定线束，避免接触前端原齿轮和直套。')]):
  x=40+611*(j%2);y=145+j//2*424
  rect((x,y,x+589,y+407),white,9)
  pict(n,x,y,589,318,'fill',tile)
  txt(x+20,y+346,head,22,teal,'Bold')
  txt(x+20,y+383,s1,17,ink,'Medium',maxlen=548)
 txt(42,1018,'黑色弯头为位置示意。实物外形、弯曲余量和桌面间距需断电复核，选好方向后再拧紧。',17,fg,'Medium')
 save('弯头走线','电机可绕轴翻转半圈，联轴套还需手动对正齿形和六角柄。不建议将接线端竖直对着台面。')
def mounting():
 intro(1112,'06','四孔背板与螺丝长度','平底 M3  /  头下杆长 11 mm 示例')
 pict(40,40,144,558,441,'fill')
 pict(15,622,144,616,441,'contain',tile)
 txt(51,616,'背面装好后',23,teal,'Bold')
 txt(633,616,'从左到右依次为原螺丝、垫条、背板、电机',21,ink,'Bold')
 for x,t in [(65,'杆长'),(275,'选哪种垫条'),(690,'背板与垫条总厚'),(1020,'伸入电机')]:
  txt(x,685,t,18,fg,'Bold')
 for i,row in enumerate([['10 mm','不垫','7 mm','约 3 mm'],['11 mm','单缺口 Y1，上下各 1 片','8 mm','约 3 mm'],['12 mm','双缺口 Y2，上下各 1 片','9 mm','约 3 mm']]):
  y=745+65*i
  rect((40,y-31,1238,y+31),pale if i==1 else white,3)
  for x,t in zip([65,275,690,1020],row):txt(x,y,t,21,ink,'Bold'if i==1 else'Medium')
 txt(42,957,'先将四颗螺丝穿过选好的垫条和背板，压平后量露出长度。',22,plum,'Bold')
 txt(43,1003,'RS00 手册标注背面 4 个 M3 螺孔，深度 4 mm。露出达到 4 mm 就停下，别靠拧入孔底试长度。',18,fg,'Medium')
 save('螺丝与垫条','垫条放在螺丝头下。电机背面直接贴板。图中内六角头仅示意，使用与实物螺丝匹配的工具。')
if __name__=='__main__':bent();mounting()
