"""Independent geometry QC on the cinematic B601 rig. No hardware controller involved."""
from rigfilm import *
from 成形 import die
import csv
if __name__=='__main__':
 tr=json.load(open('arm/arc.json'));k=np.asarray([v['q'] for v in tr['frames']])
 g=np.asarray([v['tool'] for v in tr['frames']]);F=np.stack([fk(q) for q in k])
 pred=F@np.linalg.inv(transform(GRIP_X,GRIP)); err=(pred[:,:3,3]-g[:,:3,3])*1000.
 a=die().reshape(-1,3)
 p=np.einsum('ij,kpj->kip',a,g[:,:3,:3])+g[:,None,:3,3]
 z=(p[:,:,2].min(axis=1)-CENTER[2])*1000.
 stats=tr['stats']
 stats.update(max_nozzle_error_mm=float(np.linalg.norm(err,axis=1).max()),min_metal_height_mm=float(z.min()),min_height_frame=int(tr['frames'][z.argmin()]['film']))
 assert stats['min_metal_height_mm']>0 and stats['max_nozzle_error_mm']<.0001
 assert np.all(k>limits[0]) and np.all(k<limits[1]) and len(tr['frames'])==375
 print(json.dumps(stats,indent=2))
 (Path('arm')/'validated.json').write_text(json.dumps(stats,indent=2))
