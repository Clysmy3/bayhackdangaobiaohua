"""Build the portable offline review from the film's actual motion and surfaces."""
from pathlib import Path
import random
from math import sin, cos, radians
import base64, gzip, hashlib, json, os, subprocess
import xml.etree.ElementTree as ET
import numpy as np
import fast_simplification
from 花瓣 import Petal, nozzle_sections, SETTLE
from 手法 import SPANS, CENTER, MOUND, FPS

HERE = Path(__file__).resolve().parent
WEB = HERE/'网页'
ROOT = HERE.parent
ARM = ROOT.parent.parent/'B601-RS/model'
TMP = Path(os.environ.get('CAKE_TEMP','/tmp/bayhack-piping'))
MODULES = Path(os.environ.get('CAKE_MODULES',WEB/'node_modules')).resolve()

def packed(x,fmt='<f4'):
    return base64.b64encode(np.array(x,dtype=fmt).tobytes()).decode()

def stl(name):
    path=ARM/'meshes'/(name+'.STL')
    tri=np.fromfile(path,offset=84,dtype=[('n','<3f4'),('p','<9f4'),('a','<i2')])
    p,idx=np.unique(tri['p'].reshape(-1,3),axis=0,return_inverse=True)
    idx=idx.reshape(-1,3).astype(np.int32)
    # Reduced display mesh only. The geometric study uses the original STLs.
    count=max(600,min(len(tri)//10,5200))
    if len(idx)>count:
        p,idx=fast_simplification.simplify(p.astype('float64'),idx,target_count=count)
    assert len(p)<65535
    assert np.max(np.abs(p))<.32767
    return [name,packed(np.rint(p*100000),'<i2'),packed(idx,'<u2')]

def sprinkles():
    beads=[]
    rng=random.Random(2407)
    for deg,group_size in [(6,7),(47,5),(103,11),(151,6),(204,4),(282,14),(321,3)]:
        used=[]
        for j in range(group_size):
            for _ in range(30):
                r=rng.uniform(.041,.054)
                a=radians(deg+rng.uniform(-group_size,group_size))
                radius=(rng.uniform(.00136,.0018) if j==0 else rng.uniform(.00035,.0011))
                x,y=r*cos(a),r*sin(a)
                if all((x-u)**2+(y-v)**2>(radius+w+.0008)**2 for u,v,w in used):break
            else:continue
            used.append((x,y,radius))
            beads.append([x*1000,y*1000,CENTER[2]*1000+radius*730,radius*1000,(j+deg)%3])
    return np.round(beads,4).tolist()

def build():
    model=ET.parse(ARM/'00_arm_rs_asm_v3.xml')
    study=json.loads((TMP/'study.json').read_text(encoding='utf8'))
    digest=hashlib.sha256((ARM/'00_arm_rs_asm_v3.xml').read_bytes()).hexdigest()
    if study.get('model_sha256') != digest:
        raise ValueError('请用当前 B601-RS SDK 模型重算轨迹后再生成网页')
    frames=study['frames']
    data=dict(beads=sprinkles(),steps=study['steps'],spans=SPANS,fps=FPS,x0=CENTER[0]*1000,top=CENTER[2]*1000,
              mound=(np.array(MOUND)*1000).tolist(),settle=SETTLE,
              indicators=[[f['id'],f['phase'],*[round(t,4) for t in f['state']]] for f in frames],
              nozzle=(nozzle_sections()*1000).round(4).tolist())
    def matrices(m):
        a=np.array(m)
        a[:,:3,3]*=1000
        return packed(a)
    data['arm']={}
    for b in model.iter('body'):
        name=b.get('name')
        data['arm'][name]=[matrices([f['frames'][name] for f in frames]),
                      [stl(g.get('mesh')) for g in b.findall("geom[@group='1']")]]
    data['model_sha256']=digest
    data['tool']=matrices([f['tool'] for f in frames])
    petals=[]
    for e in SPANS:
        p=Petal(e)
        arrays=[]
        for a in [p.formed[::2,::2],p.raw[::2,::2],p.jet[::2]]:
            assert np.max(np.abs(a))<.032
            arrays.append(packed(np.rint(a*1000000),'<i2'))
        petals.append(arrays)
    data['petals']=petals
    raw=json.dumps(data,separators=(',',':'),ensure_ascii=False).encode()
    return base64.b64encode(gzip.compress(raw,compresslevel=9,mtime=0)).decode()

def pack():
    payload=TMP/'review.dat'
    payload.write_text(build())  # Meshes and motion must come from the same revision.
    js=subprocess.check_output([str(MODULES/'.bin/esbuild'),str(WEB/'app.js'),
       '--bundle','--minify','--format=iife','--legal-comments=none','--charset=utf8'],
       env={**os.environ,'NODE_PATH':str(MODULES)},text=True)
    js='\n'.join(line.rstrip(' \t') for line in js.split('\n'))
    license=(MODULES/'three/LICENSE').read_text()+'\n'+(ARM/'LICENSE').read_text()
    html=(WEB/'布局.html').read_text()
    html=html.replace('/*LICENSE*/',license).replace('@DATA@',payload.read_text()).replace('/*PLAYER*/',js.replace('</script','<\\/script'))
    (ROOT/'逐瓣裱花.html').write_text(html,encoding='utf8')
if __name__=='__main__':pack()
