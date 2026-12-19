"""Printer-agnostic 3MF. Positions in mm. No machine profile, filament or printer commands."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import numpy as np,json,xml.etree.ElementTree as ET,trimesh as tr,math
D=Path(__file__).resolve().parent
cfg=json.loads((D/'模型参考/零件表.json').read_text())['parts']
O=D/'打印盘';O.mkdir(exist_ok=True)
ns='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
ET.register_namespace('',ns)
def tag(s):return '{'+ns+'}'+s
plans={
 '00-可选-背板齿条与短筒试配':(220,[('P4',60,105),('P1',136,103),('P2',135,65),('P3',184,100),('D',151,150),('K',88,159)]),
 '01-硬料-底座与四组销键':(220,[('A',110,81)]+[('D',x,y) for y in (148,172) for x in (61,159)]+[('K',x,196) for x in (48,73,147,172)]),
 '02-硬料-料筒活塞齿条与导盖':(220,[('B',45,58),('C',122,58),('E',189,59),('F',93,125),('G',49,171),('H',99,171),('I',151,165),('Q',193,132),('R',193,156)]),
 '03-仅TPU-两种唇圈二选一':(220,[('J',82,110),('J0',138,110)]),
 '04-可选-手拧版三个替换件':(220,[('L',48,106),('N',121,106),('P',188,106)]),
 '05-可选-只打活塞三件':(220,[('G',81,107),('H',139,107),('I',110,146)]),
 '06-替代01和02-256方盘全部硬料':(256,
  [('A',100,55),('B',44,147),('C',121,147),('E',218,148),('F',90,202),('G',219,27),('H',219,77),('I',209,193),('Q',220,217),('R',220,239)]+[('D',x,y) for y in (222,241) for x in (51,141)]+[('K',174,y) for y in (119,138,157,176)])}
plans['07-赶时间-手推筒硬料']=(220,[('E',57,79),('U',141,79),('G',49,146),('H',101,146),('I',152,151),('Q',152,129),('R',153,174)])
plans['08-在07基础上补齐M7-免重打']=(220,[('A',106,51),('B',40,141),('C',113,141),('F',83,201)]+[('D',x,141,90)for x in (158,174,190,206)]+[('K',x,200) for x in (170,183,196,209)])
plans['09-可选-另一端管夹一对']=(220,[('Q',87,110),('R',133,110)])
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
