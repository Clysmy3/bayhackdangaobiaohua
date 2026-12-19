"""J6 V3: mm. Reuses V2's mating thread profile + measured arm frame."""
from pathlib import Path
import sys,json,math
import trimesh as tr,numpy as np
import manifold3d as mf
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'V2'))
import 接头 as j
from 接头 import M,pipe,cone,cy,in_tool,web,T
j.D=D
P=j.P=1.9
D0=5.5
L=round(D0+3*P,2)
def ribs():
    # Mirrored triangular load paths between the flange and the 14-mm spine.
    # Bottom overlaps disc and inner face overlaps web; stay inside x=+/-5.
    yz=[(5.7,16.1),(23.5,16.1),(23.5,18.0),(22.4,20.5),(9.0,43.7),(7.8,45.1),(5.7,46.2)]
    return M.batch_hull([M.cube((9.6,.04,.04),True).translate((0,y,z)) for y,z in yz])
def model(length):
    j.DEPTH=length;j.ROOT=33-length
    # Clear entire flow path, including the extended screw lead.
    # Recess the start of the triangular window, supporting the tapered ends across the root.
    fill=web([(-6,42,5.6),(4,38,5.6),(-23,90,6.6)],7)^M.cube((58,14,27),True).translate((0,0,34.5))
    trim=web([(-6,51,5),(1,51,5),(-23,90,6)],12)
    g=j.arm(P)+((fill-trim))+ribs()+ribs().mirror((0,1,0))
    g-=in_tool(pipe(4.75,19,86))
    for i in [-1,1]:
        for k in [-1,1]:
            assert (g^cy(4.15,17.001,85).translate((i*13.435,k*13.435,0))).volume()<1e-5
    return g
def save():
    short=model(D0)
    tip=j.nozzle()
    j.write(short.translate((0,0,-9)),'打印/备选-短牙5.5-双筋-P1.90')
    j.write(tip,'参考/按原6.5口深示意的花嘴')
    g=model(L)
    j.write(g.translate((0,0,-9)),'打印/J6-V3.1-双筋-加三圈-P1.90-L11.20')
    # Optional rigid stop. Extended part can also be installed with a shallow female cup.
    ring=pipe(13.5,0,L-D0)-pipe(10.65,-1,6)
    j.write(ring,'打印/限深垫圈5.7-配11.2长牙')
    j.write(pipe(13.5,0,1.9)-pipe(10.65,-1,6),'打印/追加垫片1.9-叠在原3.8上')
    for part in [short,g]:
        assert (part^in_tool(pipe(4.74,16,82))).volume()<1e-4
    vs=[(short^in_tool(tip)).volume(),(g^in_tool(tip)).volume(),(g^in_tool(tip.translate((0,0,-(L-D0))))).volume(),(g^in_tool(ring.translate((0,0,33-L+D0)))).volume()]
    print('nominal intersections: short, long, w/shim, shim itself [mm3]',vs)
    assert max(vs[0],vs[2],vs[3])<.001
    j.write((g^in_tool(pipe(16,18,81))).transform(np.c_[T[:3,:3].T,-T[:3,:3].T@(T[:3,3]*1000)]),'参考/长牙接头')
    (D/'参考/尺寸.json').write_text(json.dumps(dict(pitch=P,short=D0,long=L,T=T.tolist(),overlap_mm3=vs)))
if __name__=='__main__':save()
