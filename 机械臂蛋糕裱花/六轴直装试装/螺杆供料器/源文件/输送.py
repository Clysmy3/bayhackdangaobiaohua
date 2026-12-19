"""Screw, removable rear guide, thrust stop, axial keeper, hand control and one-piece chamber."""
from 几何 import *
RBORE=12.4
MOUTH=[(49.,-10),(88.,-10),(97.5,-2.1),(97.5,2.1),(88.,10.),(49.,10.)]
SLIDE_X=37.5
def screw(loose=False):
 # 14 mm hex, dry-side groove for keeper, rear journal, thrust land and helix.
 journal=8.45 if not loose else 8.29
 a=hex_stub(2.7,16.65)+lat([(0,15.8),(7.04,15.8),(journal,17.4),(journal,18.85),
    (6.5,18.85),(6.5,23.5),(journal,25.8),(journal,36.2),
    (12,36.2+(12-journal)/.80),(12,44),(6,46.9),(6,47.4),(0,47.4)])
 a+=helix(46.9,166.9)
 a+=lat([(0,166.3),(9,166.3),(9,167.4),(6.7,169.7),(0,169.7)])
 if loose:
  a=a^disk(11.8,0,178)
 return turn(a)
def hand():
 q=lat([(0,-5.4),(25,-5.4),(26,-4.4),(26,6.5),(24.8,7.7),(14,7.7),(12,10),(12,14.4),(11.5,14.9),(0,14.9)])
 for i in range(14):
  w=i*pi/7
  q-=disk(3.55,-7,9,27.1*cos(w),27.1*sin(w),40)
 for i in range(7):
  w=(i+.25)*pi*2/7
  q-=disk(3.5,-7,10,17.6*cos(w),17.6*sin(w),48)
 q-=hexagon(14.56,1.3,16)
 q-=cone(7,9,13.3,15.3)
 q-=box(-.65,.65,3,12.5,-6,-4.72)
 return turn(q)
def flange(x0,x1,top=27):
 return turn(rounded(-top,27,-28,28,x0,x1,3.2))
def latch_hole(x,z):
 return box(x-2.81,x+2.81,-50,50,z-2.8,z+2.8)
def guide():
 # Dry-side bearing with a passive catch groove and an accessible fork socket.
 g=flange(16.80,27.64)
 g+=turn(lat([(0,27.1),(12.08,27.1),(12.08,38.38),(11.64,38.9),(0,38.9)]))
 g-=turn(lat([(0,16),(9.4,16),(9.4,16.79),(8.73,17.48),(8.73,30.6),(9.55,30.6),
              (9.55,32.1),(8.73,32.98),(8.73,36.1),(11.05,39.0),(0,39)]))
 cut=ex([(19.13,6.6),(19.13,11.46),(23.07,11.46),(26.2,9.03),(23.07,6.6)],-11.4,32)
 g-=cut+cut.mirror((0,1,0))
 g-=latch_hole(22.4,-18.9)
 # Windowed shoulders leave a continuous land around the pilot and pin.
 for sy in (-1,1):
  y=sy*18.9
  g-=xc(4.0,16,29).translate((0,y,16.25))
 return g
def fork():
 # Slot is open at its lower end. The fork does not carry forward-feeding thrust.
 q=box(19.45,22.75,-11.03,11.03,-10.8,28.6)
 q-=box(18,24,-6.96,6.96,-14,27.18)
 q+=box(19.45,22.75,-14,14,27.18,32.5)

 return q
def barrel():
 # One print, rear face on bed. Square rear plate and lengthwise ways provide continuous support.
 q=turn(lat([(0,28),(16.6,28),(16.6,168.6),(6.1,180),(6.1,197),(6.55,197.55),
             (6.1,202),(6.1,204),(5.65,205),(0,205)]))
 q+=flange(28.,34.)
 q+=box(31,161,-8.35,8.35,-21,-13.5)
 q+=box(31,161,-12.0,12.0,-24,-20)
 # Stop for hopper shoe and captive slide rails. A peaked port closes with a short bridge.
 q+=box(31,109.6,-18.0,18.0,5.6,17.)
 for side in [-1,1]:
  q+=box(31,109.6,*sorted((side*15.65,side*18.65)),11.6,27.)
  q+=box(31,109.6,*sorted((side*12.55,side*18.65)),24.,27.)
 q+=box(31,SLIDE_X,-18,18,15.5,26.)
 q-=ex(MOUTH,0,33)
 q-=box(102.04,105.96,-22,22,18.59,22.41)
 q-=turn(lat([(0,27),(13.36,27),(13.01,28),(RBORE,28.65),(RBORE,169.3),(4.75,178.0),(4.75,206),(0,206)]))
 return q
def hosepin():
 # Short rail pin has its head at -Y.
 g=box(102.32,105.68,-19.2,30.1,18.84,22.16)
 g+=box(100.25,107.75,-23.15,-19.1,18.84,23.55)
 g-=box(102.91,105.09,25.58,28.22,18,23)
 return g
def handparts():
 out('S','渐芯螺杆-直径24-导程16',screw(),color='gold')
 out('B','一体机筒-12管嘴-24.8内孔',barrel(),color='teal')
 out('F','止推后盖与轴套',guide(),color='ice')
 out('J','止退叉',fork(),color='pink')
 out('H','试转手轮',hand(),'手动',color='plum')
 out('L','料斗横闩',hosepin(),rot=(0,0,0),color='amber')
if __name__=='__main__':
 first();handparts();save()
