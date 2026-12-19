"""Flat four-bolt RS00 backplate and two open skids. Axes in millimetres.
Do not include M1. The stationary motor rear face is X=-72.50 and remains fixed.
"""
from 支座 import *
X_FACE=-72.5
PCD=38.0
PITCH=PCD/sqrt(2.)
R=PITCH/2
THICK=7.0
XC=X_FACE-THICK
HOLES=[(y,z) for z in (R,-R) for y in (-R,R)]
def xz(poly,a,b):
 return ex(poly,-b,-a).rotate((90,0,0))
def thru():
 # Circular lower arc with a 45-degree roof over the 3.5 mm pass-through.
 r=1.75;rt=r/sqrt(2.)
 return xc(r,XC-1,X_FACE+1)+yz([(-rt,rt),(0,2*rt),(rt,rt)],XC-1,X_FACE+1)
def mbase():
 # Rear wall, 7 mm clamping lands. Corner relief clears adjacent stock casing screws.
 q=yz([(-18.45,-41.8),(18.45,-41.8),(18.45,15.35),(15.35,18.45),
       (-15.35,18.45),(-18.45,15.35)],XC,X_FACE)
 # Through openings in the upright; peak the upper edges for support-free printing.
 q-=yz([(-8.22,-3),(0,-8.1),(8.22,-3),(8.22,5),(0,13.22),(-8.22,5)],XC-.4,X_FACE+.4)
 q-=yz([(-8.22,-34),(8.22,-34),(8.22,-21),(0,-12.78),(-8.22,-21)],XC-.4,X_FACE+.4)
 for y,z in HOLES:
  q-=thru().translate((0,y,z))
 for s in (-1,1):
  # Avoid even flush screw heads on the outer bolt circle. Only the inner 4 holes are used.
  for z in (-18.0312,18.0312):
   q-=xc(2.68,-73.05,-72.0).translate((0,s*18.0312,z))
 # Narrow central region under the two ports, taper into original A slots.
 for s in (-1,1):
  foot=[(-88,11.55),(-86,10.8),(-31,10.8),(-6,18.39),(35.4,18.39),(36.2,19.19),(36.2,27.41),
        (35.4,28.21),(-7,28.21),(-32.,19.65),(-78.5,19.65),(-87.3,19.13),(-88,18.4)]
  web=[(-85.,13.12),(-31.5,13.12),(-5,21.02),(11.32,21.02),(11.32,25.4),
       (-6,25.4),(-32.,17.18),(-85.,17.18)]
  q+=ex([(x,s*y)for x,y in foot],-42,-39.0)
  q+=ex([(x,s*y)for x,y in web],-41,-32.2)
  # Keep the original two 9.82 x 11.9 tongues, including lower P2 bore.
  q+=ex([(x,s*y)for x,y in [(8,18.39),(35.4,18.39),(36.2,19.19),(36.2,27.41),
     (35.4,28.21),(8,28.21),(4.1,24.9),(4.1,21.7)]],-42,-30.1)
  # Two short webs resist bending at each root without blocking a straight screwdriver.
  ya,yb=sorted((s*13.28,s*17.44))
  q+=xz([(-87.8,-39.5),(-87.8,-37.25),(XC,-19.3),(-76,-19.3),(-76,-39.5)],ya,yb)
  q+=xz([(-75.,-39.5),(-75,-26.65),(X_FACE,-26.65),(-49.5,-32.5),(-49.5,-39.5)],ya,yb)
 # Short crossmembers: rear heel and root of locating tongues.
 q+=rounded(-81.,-69.65,-18.25,18.25,-42,-37.75,1.45)
 q+=rounded(5.4,10.6,-24.,24.,-42,-35.5,1.3)
 q-=latch_hole(29.1,-34.5)
 return q
def shim(th):
 # Put one horizontal bridge under each row of heads. One edge nick per millimetre.
 y=R
 prof=rounded(-4.2,4.2,-y-4.18,y+4.18,XC-th,XC,2.4)
 for side in (-1,1):prof-=disk(1.79,XC-th-1,XC+1,0,y*side,64)
 for j in range(th):prof-=disk(1.15,XC-th-1,XC+1,-4.2,3.6*j-1.8*(th-1),32)
 return turn(prof).translate((0,0,R))
def dummy_screw(L):
 # Reference hardware only: flat underside, head Ø5.5 × 3 mm, shank Ø3.
 back=X_FACE+3.0-L
 q=xc(2.75,back-3.,back)+xc(1.5,back-.02,back+L)
 q-=turn(hexagon(2.5,back-3.1,back-1.5))
 return q
def motorpieces():
 out('E','轻量四孔直装座-板厚7',mbase(),'电动',rot=(0,0,0),color='ivory')
 for i in (1,2):
  out('Y'+str(i),'头下垫条-'+str(i)+'mm-每组两片',shim(i),'电动',rot=(0,-90,0),copies=2,
      positions=[mat(),mat(xyz=(0,0,-2*R))],color=('amber' if i==1 else 'mint'))
def allfiles():
 first();handparts();supports();motorpieces();save()
if __name__=='__main__':allfiles()
