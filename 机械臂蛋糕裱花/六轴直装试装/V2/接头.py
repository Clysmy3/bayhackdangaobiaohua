"""B601 / prototype V2. Geometry in mm, right-handed trial thread, NOT a standard gauge."""
from pathlib import Path
import sys,math,os
import numpy as np
import manifold3d as mf
import trimesh as tr
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from 结构 import T,web,cy,in_tool,M
P=float(os.getenv('PITCH_MM',25.4/14))
TRIALS=[(25.4/14,'A-1.814'),(1.5,'B-1.50'),(2.,'C-2.00')]
DEPTH=5.5
ROOT=33-DEPTH
L=float(os.getenv('TIP_MM',33))
z=L-33
N=120
bore=4.75
def cone(a,b,x,y):
    return M.cylinder(y-x,a,b,N).translate((0,0,x))
def pipe(r,x,y):
    return cone(r,r,x,y)
def rings(rows):
    v=np.concatenate(rows)
    j=np.arange(len(v)-N);k=j-j%N+(j+1)%N
    f=np.concatenate([np.c_[j,k,k+N],np.c_[j,k+N,j+N],
        [[0,i+1,i] for i in range(1,N-1)],
        [[len(v)-N,len(v)-N+i,len(v)-N+i+1] for i in range(1,N-1)]])
    g=M(mf.Mesh(v.astype('f'),f.astype('uint32')))
    assert g.volume()>0
    return g
a=np.arange(N)*2*math.pi/N
def layer(h,r):
    return np.stack([r*np.cos(a),r*np.sin(a),np.full(N,h)],axis=1)
def helix(p,female=False):
    start,end=(26.4,33.6) if female else (ROOT,33.25)
    # Matched phase in assembled coordinates. Rounded, truncated trial profile.
    rows=[]
    for h in np.linspace(start,end,math.ceil((end-start)*32/p)+1):
        t=np.abs(((h-ROOT)/p-a/(2*math.pi)+.5)%1-.5)
        if female:
            r=9.5+.9*np.clip((.46-t)/.32,0,1)
        else:
            r=9.15+1.05*np.clip((.386-t)/.31,0,1)
            r=np.minimum(r,9.05+(h-start)*1.32)
            r=np.minimum(r,9.15+max(0,32.4-h)*1.9)
        rows.append(layer(h,r))
    return rings(rows)
def connector(p):
    g=helix(p)+pipe(13.5,33,54)+cone(13.5,12.5,54,55)
    g+=pipe(6.1,54,79)+cone(6.1,5.65,79,80)
    g+=cone(6.1,6.55,72,72.55)+cone(6.55,6.1,72.55,77)
    return g-pipe(bore,24,82)
def nozzle():
    # 8 mm across the widest pair of points at the inner lip, 5 mm across its valleys.
    def star(inner):
        rows=[]
        for h,r,depth in [(0,4,1.5),(2.5,4.65,1.25),(6,5.65,.55),(10,6.3,0),(25.7+z,9.55,0)]:
            rows.append(layer(h, r-depth*(1-np.cos(6*a))/2+(0 if inner else .45)))
        if inner:
            rows.insert(0,layer(-.5,4-1.5*(1-np.cos(6*a))/2))
            rows.append(layer(26.7+z,9.5))
        else:
            rows.extend([layer(26.5+z,12),layer(32.6+z,12),layer(33+z,11.6)])
        return rings(rows)
    return star(False)-(star(True)+helix(P,True).translate((0,0,z)))
def base():
    g=cy(28,9,8)
    for i in [-1,1]:
        for j in [-1,1]:
            g-=cy(1.8,8,10).translate((13.435*i,13.435*j,0))
    return g
def arm(p=P):
    # Long web terminates on the socket, leaving the clamp land and nozzle free.
    pt=T@np.array([-9,0,44+z,1000])
    x,h=pt[0],pt[2]
    g=base()+web([(-14,24,8),(14,24,8),(-23,96,16),(x-2,h-4,8)])
    g-=web([(-6,42,5),(4,38,5),(-23,90,6),(x+27,h-38,5)],10)
    g-=in_tool(pipe(13,54+z,130+z))
    g+=in_tool(connector(p).translate((0,0,z)))
    return g-in_tool(pipe(bore,20+z,85+z))
def write(g,name):
    m=g.to_mesh()
    x=tr.Trimesh(m.vert_properties[:,:3],m.tri_verts)
    assert x.is_volume and x.body_count==1,(name,x.body_count,x.is_watertight)
    assert not x.is_empty
    x.export(D/(name+'.stl'))
    x=tr.load_mesh(D/(name+'.stl'))
    assert x.is_volume and x.body_count==1
    print(name,round(x.volume/1000,2),x.extents.round(3))
def samples():
    for k,(p,tag) in enumerate(TRIALS,1):
        g=helix(p)+pipe(13.5,33,35.4)
        g-=pipe(7.6,25,36)
        for i in range(k):
            g-=pipe(1,32,36).translate((12.9*math.cos(.22*i),12.9*math.sin(.22*i),0))
        write(g.rotate((180,0,0)).translate((0,0,35.4)),'试配/'+tag+'-公牙')
    write((connector(P)^pipe(20,54,81)).translate((0,0,-54)),'试配/D-插管端')
    write((base()^pipe(30,9,10.8)).translate((0,0,-9)),'试配/E-法兰孔位')
if __name__=='__main__':
    samples()
    g=arm()
    tip=nozzle()
    print('intersections mm3', (g^in_tool(tip)).volume())
    assert (g^in_tool(tip)).volume()<.0001
    assert (g^in_tool(pipe(4.74,25+z,82+z))).volume()<.00001
    write(g.translate((0,0,-9)),'零件/J6一体支架-mm')
    for pitch,tag in TRIALS:
        printable=arm(pitch).translate((0,0,-9))
        write(printable,'零件/'+tag+'-一体支架')
    write(tip,'参考/金属花嘴')
    # Model fitted hose wall; sleeve expands around the barb.
    wall=pipe(7.1,55,72)+cone(7.1,7.55,72,72.55)+cone(7.55,7.1,72.55,77)+pipe(7.1,77,80)+cone(7.1,7,80,81)+pipe(7,81,94)
    wall-=pipe(6.1,54,80.1)+pipe(6,80,95)+cone(6.1,6.55,72,72.55)+cone(6.55,6.1,72.55,77)
    print("hose conflict",(g^in_tool(wall.translate((0,0,z)))).volume());assert (g^in_tool(wall.translate((0,0,z)))).volume()<.001
    write(wall,'参考/PVC')
    band=pipe(7.74,59,68)-pipe(7.12,58,69)
    band+=M.cube((4.5,10,7.8),True).translate((9.5,0,63.5))
    band+=cy(2.7,-7,14).rotate((90,0,0)).translate((9.8,0,63.5))
    band+=M.cylinder(2.6,3.5,3.5,6).rotate((90,0,0)).translate((9.8,-6,63.5))
    write(band,'参考/卡箍')
    for name,part in [('花嘴',tip),('接头',connector(P)),('软管',wall),('卡箍',band)]:
        write(part.split_by_plane((0,1,0),0)[0],'参考/剖面'+name)
    write(connector(P),'参考/接头局部')
    import json
    (D/'参考/尺寸.json').write_text(json.dumps(dict(pitch=P,tip=L,T=T.tolist(),thread_depth=DEPTH)))
