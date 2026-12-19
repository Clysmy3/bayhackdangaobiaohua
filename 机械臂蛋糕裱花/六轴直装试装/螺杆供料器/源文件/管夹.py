"""Two-piece side-loading clamp for a nominal 12 × 16 silicone hose."""
from 电机座 import *
def hoseclip():
 q=rounded(-14.8,14.8,-6.85,6.85,0,7.5,1.65)+disk(10.46,0,7.5)
 hole=lat([(0,-1),(8.49,-1),(8.49,0),(8.0,.58),(8.0,6.92),(8.49,7.5),(8.49,8.5),(0,8.5)])
 q-=hole
 male=q^box(-16,16,-16,-.12,-1,9)
 fem=q^box(-16,16,.12,16,-1,9)
 for x in [-11.2,11.2]:
  male+=ex([(x-1.21,-.5),(x+1.21,-.5),(x+1.21,.32),(x+2.09,2.77),(x-2.09,2.77),(x-1.21,.32)],0,7.47)
  male+=box(x-2.56,x+2.56,-.7,3.27,0,.84)
  fem-=ex([(x-1.44,-.5),(x+1.44,-.5),(x+1.44,.30),(x+2.49,3.13),(x-2.49,3.13),(x-1.44,.30)],-1,9)
 fem-=box(-20,20,-20,20,-1,1.09)
 return male,fem
def hose():
 p=lat([(8.1,55),(8.1,71.9),(8.55,72.6),(8.1,77.1),(8.1,80),(8,81),(8,94),(6,94),(6,81),
        (6.1,80.1),(6.1,77),(6.55,72.55),(6.1,72),(6.1,55)])
 return p
def clips():
 q,r=hoseclip()
 for k,name,g,color in [('Q','16管夹榫片',q,'gold'),('R','16管夹槽片',r,'plum')]:
  out(k,name,g,kind='可选',rot=(0,0,0),color=color,positions=[mat((0,90,0),(181.42,0,0))])
def main():
 allfiles();clips();save()
if __name__=='__main__':main()
