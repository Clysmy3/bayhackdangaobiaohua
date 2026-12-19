"""Printer-agnostic 3MF. Positions in mm. No machine profile, filament or printer commands."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import numpy as np,json,xml.etree.ElementTree as ET,trimesh as tr,math
D=Path(__file__).resolve().parents[1]
cfg=json.loads((D/'验证/零件表.json').read_text())
O=D/'打印盘';O.mkdir(exist_ok=True)
ns='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
ET.register_namespace('',ns)
def tag(s):return '{'+ns+'}'+s
plans={'00-先试配-联轴套C与短螺杆T2和环T1':(220,[('C',68,110),('T2',110,110),('T1',152,110)])}
plans['01-正式螺杆S-单件竖打']=(220,[('S',110,110)])
plans['02-机筒B与后盖F止退叉J']=(220,[('B',61,111),('F',152,92),('J',152,155)])
plans['03-手拧测试套件-底座小斗手轮']=(220,[('A',26,72),('D',67,72),('P',97,70),('L',121,55),('K',146,38),('N',146,60),('H',184,60),('G',52,166),('U',154,166)])
plans['05-大斗与盖-替换G和U']=(220,[('G5',110,55),('U5',110,162)])
plans['04-轻量电机座-四孔直装-不装上罩']=(220,[('E',84,74),('P',167,68),('K',193,98),('Y1',63,154),('Y1',87,154),('Y2',130,154),('Y2',154,154)])
plans['07-可选-单独补印C或换C2']=(220,[('C',86,110),('C2',134,110)])
plans['06-硅胶管12x16-供料端与J6端共两对']=(220,[('Q',81,88),('R',81,117),('Q',139,88),('R',139,117)])
plans['08-快速手拧整盘-替代01和02和03']=(256,[('B',46,49),('F',120,50),('S',204,46),('J',206,93),('H',152,129),('A',31,137),('D',74,137),('L',111,126),('P',235,165),('K',204,137),('N',204,167),('G',58,220),('U',162,211)])
def write(name,size,plan):
 model=ET.Element(tag('model'),unit='millimeter')
 res=ET.SubElement(model,tag('resources'));build=ET.SubElement(model,tag('build'))
 bbs=[];objs={};masses=[]
 for row in plan:
  k,x,y=row[:3];ang=row[3] if len(row)>3 else 0
  g=tr.load_mesh(D/cfg[k]['file'])
  bounds=g.bounds.copy()
  if ang:bounds=bounds[:,[1,0,2]]
  bb=bounds+[x,y,0];masses.append(g.volume)
  assert bb[0,:2].min()>=3 and bb[1,:2].max()<=size-3,(name,k,bb)
  for j,b in bbs:
   assert np.max(np.maximum(b[0,:2]-bb[1,:2],bb[0,:2]-b[1,:2]))>=4.,(k,j,name,b,bb)
  bbs.append((k,bb))
  if k not in objs:
   objs[k]=str(len(objs)+1)
   f=Path(cfg[k]['file'])
   obj=ET.SubElement(res,tag('object'),id=objs[k],type='model',name=f.stem)
   mesh=ET.SubElement(obj,tag('mesh'));vs=ET.SubElement(mesh,tag('vertices'))
   for p in g.vertices:ET.SubElement(vs,tag('vertex'),**dict(zip('xyz',map(lambda v:'%.7f'%v,p))))
   fs=ET.SubElement(mesh,tag('triangles'))
   for t in g.faces:ET.SubElement(fs,tag('triangle'),v1=str(t[0]),v2=str(t[1]),v3=str(t[2]))
  ET.SubElement(build,tag('item'),objectid=objs[k],transform=('0 1 0 -1 0 0 0 0 1' if ang else '1 0 0 0 1 0 0 0 1')+f' {x} {y} 0')
 f=O/(name+'.3mf')
 with ZipFile(f,'w',ZIP_DEFLATED) as out:
  out.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
  out.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
  out.writestr('3D/3dmodel.model',ET.tostring(model,encoding='utf-8',xml_declaration=True))
 sc=tr.load(f,force='scene');assert len(sc.graph.nodes_geometry)==len(plan) and abs(sc.volume-sum(masses))<.05
 print(name,len(plan),round(sc.volume/1000.,2),sc.extents.round(2))
if __name__=='__main__':
 for name,(size,plan) in plans.items():write(name,size,plan)
