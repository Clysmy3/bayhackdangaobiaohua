"""Offline cross-check only. Pass a local working directory with the slicer logs.
No G-code, printer presets, device addresses, or device connections are included in the package.
"""
from pathlib import Path
import json,sys,os,hashlib,re,zipfile
from 排盘 import plans,cfg,D
from collections import Counter
def parse(code,base):
 nr=code[:2];name,(_,plan)=next((k,v) for k,v in plans.items()if k.startswith(nr))
 plate=D/'打印盘'/(name+'.3mf')
 tmp=base/'bambu'/('螺杆'+code+'.3mf')
 with zipfile.ZipFile(plate)as z,zipfile.ZipFile(tmp)as t:
  assert z.read('3D/3dmodel.model').split(b'<resources>')[1]==t.read('3D/3dmodel.model').split(b'<resources>')[1]
  assert all('gcode' not in k and 'config'not in k for k in z.namelist())
 root=base/'bambu/out'/('螺杆'+code)
 r=json.loads((root/'result.json').read_text());a=r['sliced_plates'][0]
 assert r['return_code']==0 and not a['warning_message']
 g=(root/'plate_1.gcode').read_text()
 def var(t):return re.search(r'^; '+re.escape(t)+r' = (.+)$',g,re.M).group(1)
 def header(t):return re.search(r'^; '+re.escape(t)+r': (.+)$',g,re.M).group(1)
 h=float(var('layer_height'));walls=int(var('wall_loops'))
 assert var('nozzle_diameter')=='0.4' and var('enable_support')=='0' and var('print_sequence')=='by layer'
 assert var('printer_model')=='Bambu Lab A2L' and var('initial_layer_print_height')=='0.2' and var('filament_type')=='PLA'
 assert var('brim_type')=='outer_only'
 br=int(var('brim_width'));assert br=={'00':10,'01':12,'02':7,'08':12}.get(nr,4)
 benchmarks={'04H':(.2,4,'zig-zag','15%'),'04F':(.20,3,'zig-zag','15%'),'04K':(.24,3,'zig-zag','15%'),'04T':(.28,3,'zig-zag','12%'),'03F':(.28,3,'zig-zag','12%')}
 expected=benchmarks.get(code,(.24,3,'zig-zag','15%') if nr=='08' else (.24,4,'zig-zag','18%') if nr in ('03','04','05') else (.20,4,'gyroid','20%'))
 assert (h,walls,var('sparse_infill_pattern'),var('sparse_infill_density'))==expected
 if len(plan)>1:
  ids=[int(k) for k in header('model label id').split(',')]
  used=set(int(k) for k in re.findall(r'^; start printing object, unique label id: (\d+)',g,re.M))
  ht=[float(k) for k in header('object max height').split(',')]
  assert len(ids)==len(plan)and set(ids)==used and len(ht)==len(ids)
 else:ht=[float(header('max_z_height'))]
 deviation=max(abs(i-j) for i,j in zip(sorted(ht),sorted([cfg[o[0]]['box'][2]for o in plan])))
 assert deviation<h*.55+.001,(code,deviation)
 assert not re.findall(r'^; FEATURE: Support',g,re.M)
 assert re.search(r'pull back filament to AMS\s+M620 S65535\s+T65535\s+G150',g)
 assert all('T65535' in j for j in (root/'log').read_text().splitlines()if '[error]'in j)
 tm=re.search(r'; total estimated time: (.*)',g).group(1)
 mass=round(a['filaments'][0]['total_used_g'],2)
 assert abs(mass-float(re.search(r'; total filament weight \[g\] : (.*)',g).group(1)))<.02
 prusa=(base/('aug-'+nr+'.slice')).read_text()
 assert 'Slicing result exported' in prusa and not re.search('warning|error',prusa,re.I),nr
 pr=re.search(r'; filament used \[cm3\] = (.*)',(base/('aug-'+nr+'.gcode')).read_text()).group(1)
 result=dict(plate=plate.name,sha256=hashlib.sha256(plate.read_bytes()).hexdigest(),profile=var('filament_settings_id').strip('"'),parts=len(plan),layer=h,wall_loops=walls,infill=var('sparse_infill_density')+' '+var('sparse_infill_pattern'),brim_mm=br,layer_count=int(header('total layer number')),print_time=tm,mass_g=mass,max_abs_height_error_mm=round(deviation,3),prusa_same_geometry_cm3=float(pr),plate_warning=a['warning_message'])
 print(code,len(plan),tm,mass,br,result['max_abs_height_error_mm'])
 return result
if __name__=='__main__':
 base=Path(sys.argv[1])
 stats={p:parse(p,base)for p in sorted([n[:2] for n in plans]+['03F','04F','04K','04T','04H'])}
 (D/'验证/离线切片.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2))
