import os
import numpy as np, json, xml.etree.ElementTree as ET
from pathlib import Path
from scipy.spatial.transform import Rotation
p=Path(os.environ.get('TX_ASSET','../arm_robotics_workspace/rebot-b601-workspace/simulation/mujoco/assets/00_arm_rs_asm_v3'))
world=ET.parse(p/'00_arm_rs_asm_v3.xml').getroot().find('worldbody')
poses=json.loads((Path(os.environ.get('TX_TEMP','/tmp/txfilm'))/'motion.json').read_text())
def get(f):
    return {k:np.asarray(v) for k,v in poses[str(f)]['arm'].items()},np.asarray(poses[str(f)]['basket'])
def load(m):
    return np.fromfile(p/'meshes'/f'{m}.STL',offset=84,dtype=[('normal','<3f4'),('xyz','<9f4'),('end','<i2')])['xyz'].reshape(-1,3).astype(np.float64)
groups={b.get('name'):[g.get('mesh') for g in b.findall('geom') if g.get('group')=='1'] for b in world.iter('body')}
meshes={m:load(m) for g,ms in groups.items() for m in ms}
def tf(m,v):return v@m[:3,:3].T+m[:3,3]
if __name__=='__main__':
 for f in [0,530,780]:
    arm,basket=get(f)
    print('Frame',f)
    for g,ms in groups.items():
        if f==530 and not g.startswith('gripp'):continue
        for m in ms:
            v=tf(np.linalg.inv(basket)@arm[g] if f==530 else arm[g],meshes[m])
            print(m,*np.round(np.array([v.min(0),v.max(0)])*1000,2))
