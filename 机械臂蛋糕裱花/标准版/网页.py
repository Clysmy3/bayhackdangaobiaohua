"""Build the portable offline review from the film's actual motion and surfaces."""
from pathlib import Path
import base64, gzip, hashlib, json, os, subprocess
import xml.etree.ElementTree as ET
import numpy as np
import fast_simplification
from 成形 import Icing, die, RELAX, SUB, SIDES
from 手法 import EVENTS, CENTER, FPS, PITCH

HERE = Path(__file__).resolve().parent
WEB = HERE/'网页'
ROOT = HERE.parent
ARM = ROOT.parent/'B601-RS/model'
TMP = Path(os.environ.get('CAKE_TEMP','/tmp/bayhack-star'))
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

def build():
    model=ET.parse(ARM/'00_arm_rs_asm_v3.xml')
    study=json.loads((TMP/'study.json').read_text(encoding='utf8'))
    digest=hashlib.sha256((ARM/'00_arm_rs_asm_v3.xml').read_bytes()).hexdigest()
    if study.get('model_sha256') != digest:
        raise ValueError('请用当前 B601-RS SDK 模型重算轨迹后再生成网页')
    frames=study['frames']
    data=dict(steps=study['steps'],spans=EVENTS,fps=FPS,x0=CENTER[0]*1000,top=CENTER[2]*1000,
              pitch=PITCH,settle=RELAX,sides=SIDES//2,
              indicators=[[f['id'],f['phase'],*[round(t,6) for t in f['state']]] for f in frames],
              nozzle=(die()*1000).round(4).tolist())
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
    data['motifs']=[]
    for e in EVENTS:
        p=Icing(e)
        arrays=[]
        fields=[p.settled,p.raw]
        if e['row']==1:
            fields.append(p.pad)
        for a in fields:
            # Metres -> 0.01 mm signed fixed point. One ring per frame.
            assert np.max(np.abs(a))<.32767
            arrays.append(packed(np.rint(a[::SUB,::2]*100000),'<i2'))
        data['motifs'].append(arrays)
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
    (ROOT/'裱花练习台.html').write_text(html,encoding='utf8')
if __name__=='__main__':pack()
