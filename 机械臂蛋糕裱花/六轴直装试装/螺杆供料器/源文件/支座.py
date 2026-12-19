"""Open-top saddles and two interchangeable gravity feed shoes."""
from 输送 import *
def yz(poly,a,b):
 return turn(ex([(-z,y) for y,z in poly],a,b))
def saddle():
 # Rear flanges drop in as a pair. F is pinned; B is captured by the F spigot.
 a=rounded(11.5,39,-48,48,-42,-38,3)
 a+=box(11.5,39,-34.8,34.8,-42,-27.)
 for s in (-1,1):
  a+=box(11.5,39,*sorted((s*28.35,s*34.8)),-41.,20.6)
  a+=box(11.5,16.45,*sorted((s*17,s*34.8)),-37,20.6)
  a+=box(34.35,39,*sorted((s*19.45,s*34.8)),-37,20.6)
  a+=yz([(s*33,-38.5),(s*46,-38.5),(s*33,-27.5)],12.6,16.4)
  a+=yz([(s*33,-38.5),(s*46,-38.5),(s*33,-27.5)],34.6,38.4)
  a-=box(10.5,40,*sorted((s*18.,s*28.6)),-43,-29.7)
 # Taper the forward/backward material at the foot and provide a clear exit for the lower key.
 a-=latch_hole(22.4,-18.9)
 a-=latch_hole(29.1,-34.5)
 a-=box(25.1,33.7,35.1,40.45,-43,-36.6)
 a-=box(24.2,34.1,-42,-35.1,-43,-36.6)
 for s in [-1,1]:
  a-=disk(2.75,-43,-36,18.7,42*s,36)
 return a
def front():
 # The T-foot is slid on from the front and sits against the end of the lengthwise T rib.
 p=yz([(-48,-42),(48,-42),(48,-38.5),(34,-38.5),(17,-27),(17,-17.7),
       (-17,-17.7),(-17,-27),(-34,-38.5),(-48,-38.5)],145.,164.8)
 p-=box(143,161.38,-12.42,12.42,-24.38,-19.63)
 p-=box(143,161.38,-8.73,8.73,-22,-11)
 for sy in (-1,1):
  p-=xc(3.2,144,166).translate((0,sy*10,-31.5))
  p-=disk(2.8,-43,-37,155,41*sy,36)
 return p
def dowel():
 # Print flat along Y. 5 mm square stem, with head and a through keyhole beyond the saddle.
 g=box(-2.5,2.5,-35.4,40.2,-2.5,2.5)
 g+=rounded(-4.45,4.45,-40,-35.3,-2.5,4.2,.85)
 g-=box(-1.34,1.34,35.58,38.3,-3,3)
 return g
def key(small=False):
 # Wedge is inserted vertically from above the exposed end of the lock bar.
 a,b,t=(.75,.94,1.03) if small else (.93,1.20,1.18)
 return ex([(-a,-5.3),(a,-5.3),(b,2.87),(3.2,2.87),(3.2,5.42),
            (-3.2,5.42),(-3.2,2.87),(-b,2.87)],-t,t).rotate((90,0,0))
def throat(poly):
 # Keep a 0.40 mm shoulder inside the opening of B, so that a slight mismatch cannot expose the slide way.
 return list(Polygon(poly).buffer(-.4,join_style=2).exterior.coords)[:-1]
def level(a,b,c,d,z,r):
 return rounded(a,b,c,d,z,z+.04,r)
def sizes(big):
 # inner rectangle, width x length, top height and taper end
 return (108.,86.,105.,67.) if big else (72.,44.,58.,42.5)
def reservoir(big):
 # A smooth inside loft with no studs, blind corners or feed screw exposed above the shoe.
 length,width,h,s=sizes(big)
 x=73.25
 u,v=x-length/2,x+length/2
 d=width/2
 outline=throat(MOUTH)
 lo=ex(outline,16,26.8)
 mid=ex(outline,26.75,27.65)
 hi=level(u,v,-d,d,s,7.)
 cavity=lo+M.batch_hull([mid,hi])+rounded(u,v,-d,d,s,h+1,7.)
 plate=rounded(37.85,109,-15.26,15.26,17.10,23.68,1.85)
 plate-=box(102.03,105.97,-17,17,18.56,22.44)
 # A short straight section clears the undercut guide lips and the locking bar.
 p=list(Polygon(outline).buffer(2.4,quad_segs=4).exterior.coords)[:-1]
 neck=ex(p,22.25,28.)
 outside=M.batch_hull([ex(p,27.85,28.0),level(u-2.32,v+2.32,-d-2.32,d+2.32,s,9.32)])
 outside+=rounded(u-2.32,v+2.32,-d-2.32,d+2.32,s,h,9.32)
 # Slender embossed fill mark on the exterior, 10 mm below the lip.
 outside+=rounded(u-2.74,v+2.74,-d-2.74,d+2.74,h-10.7,h-9.4,9.74)
 shell=plate+neck+outside
 for sign in [-1,1]:
  # Avoid any expansion across the undercut before the mouth clears the lip.
  shell-=box(32,111,*sorted([sign*12.16,sign*22.0]),23.68,27.43)
 cap=rounded(u-5.65,v+5.65,-d-5.65,d+5.65,h+.15,h+2.15,12.6)
 cap+=rounded(u-4.96,v+4.96,-d-4.96,d+4.96,h-4.4,h+.3,11.96)-rounded(u-2.95,v+2.95,-d-2.95,d+2.95,h-5,h+.6,9.95)
 # Lift tabs on the short sides. Gravity lid, no pressure seal.
 for offset in (u-4.8,v+4.8):
  cap+=disk(9.7,h+.15,h+2.15,offset,0,56)
 volumes=[(cavity^box(-60,207,-75,75,17.1,top)).volume()/1000 for top in (h,h-10.)]
 return shell-cavity,cap,volumes
def jointpose():
 return [mat(xyz=(22.4,0,-18.9)),mat(xyz=(29.1,0,-34.5))]
def supports():
 out('A','双槽后座',saddle(),rot=(0,0,0),color='ivory')
 out('D','前端滑脚',front(),rot=(0,90,0),color='ivory')
 out('P','通用横销-手动1根电动2根',dowel(),rot=(0,0,0),copies=2,positions=jointpose(),color='gold')
 out('K','横销插键-每根配1枚',key(),rot=(90,0,0),copies=2,positions=[i@mat(xyz=(0,36.94,0)) for i in jointpose()],color='amber')
 out('N','料斗小插键',key(True),rot=(90,0,0),positions=[mat(xyz=(104,26.9,20.5))],color='pink')
 cf={}
 for big,k,f,name in [(False,'G','U','短'),(True,'G5','U5','大')]:
  shell,cap,vol=reservoir(big)
  cf[k]=dict(height_mm=sizes(big)[2]-17.1,ml_to_rim=round(vol[0],1),ml_to_mark=round(vol[1],1))
  out(k,name+'料斗-滑入式',shell,'可选' if big else '通用',rot=(0,0,0),color='teal' if big else 'mint')
  out(f,name+'斗防护盖-实心面朝下',cap,'可选' if big else '通用',rot=(180,0,0),color='ice')
 print('capacities',cf);(V/'料斗容积.json').write_text(json.dumps(cf,indent=2))
if __name__=='__main__':
 first();handparts();supports();save()
