"""Assembly paths of Q and R. Hose contact is intentional; no load or seal assessment."""
from 读件 import *
def walk(part,path,against):
 vals=[]
 for a,b in zip(path,path[1:]):
  for step in np.linspace(a,b,1+int(np.ceil(np.linalg.norm(np.subtract(a,b))/.25))):
   value=max((part.translate(step)^p).volume() for p in against)
   assert value<.0005,(step,value)
   vals.append(value)
 return len(vals)
def verify():
 p=reference(parts())
 out={}
 q0,r0=[inv(p[k]) for k in ('Q','R')]
 rad=inv(p['B'])
 zero=(0,0,0)
 h=inv(p['Tube'])
 park=(8.1,1.6,0)
 assert (r0.translate(park)^h).volume()<.0001
 out['B']={'place_R':walk(r0,[(8.1,28,0),park],[rad]),'add_Q':walk(q0,[(0,-30,0),zero],[rad,r0.translate(park)]),'slide_R':walk(r0,[park,(8.1,0,0),zero],[q0,rad]),'hose_contact_mm3':{k:round((inv(p[k])^h).volume(),3) for k in ('Q','R')}}
 if (D.parent/'V3/参考/尺寸.json').is_file():
  b=inv(wrist())
  q,r=[shift(inv(p[k]),mat((0,0,90),(0,0,56.42))@np.linalg.inv(cfg[k]['poses'][0])) for k in ('Q','R')]
  park=(-1.5,0,7.8);r1=r.translate(park);h=hose()
  assert (r1^h).volume()<.0005
  out['J6_V3.1']={'dry_R':walk(r,[(-1.5,33,26),(-1.5,0,26),park],[b]),'add_Q':walk(q,[(31,0,0),zero],[b,r1]),'slide_R':walk(r,[park,(0,0,7.8),zero],[q,b]),'hose_contact_mm3':{k:round((s^h).volume(),3)for k,s in [('Q',q),('R',r)]}}
 out.update(step_mm=.25,nominal_hose_mm=[12,16],scope='Rigid Q and R displacements. Fitted hose is compliant. Insertion load and retention untested.')
 print(out)
 (V/'两端管夹.json').write_text(json.dumps(out,indent=2,ensure_ascii=False))
if __name__=='__main__':verify()
