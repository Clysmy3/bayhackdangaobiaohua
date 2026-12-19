"""Write a model-only 3MF. No printer profile or motion commands."""
from pathlib import Path
import zipfile,xml.etree.ElementTree as ET
import trimesh
import numpy as np
D=Path(__file__).resolve().parent/'试配'
ns='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
ET.register_namespace('',ns)
def name(s):return '{'+ns+'}'+s
model=ET.Element(name('model'),unit='millimeter')
resources=ET.SubElement(model,name('resources'));build=ET.SubElement(model,name('build'))
for n,f in enumerate(sorted(D.glob('[ABC]-*公牙.stl')),1):
    g=trimesh.load_mesh(f)
    assert g.is_volume and g.body_count==1
    assert abs(g.bounds[0,2])<1e-5
    obj=ET.SubElement(resources,name('object'),id=str(n),type='model',name=f.stem)
    mesh=ET.SubElement(obj,name('mesh'));vs=ET.SubElement(mesh,name('vertices'))
    for p in g.vertices:ET.SubElement(vs,name('vertex'),**dict(zip('xyz',map(lambda k:'%.7f'%k,p))))
    fs=ET.SubElement(mesh,name('triangles'))
    for t in g.faces:ET.SubElement(fs,name('triangle'),v1=str(t[0]),v2=str(t[1]),v3=str(t[2]))
    ET.SubElement(build,name('item'),objectid=str(n),transform=f'1 0 0 0 1 0 0 0 1 {110+(n-2)*35} 110 0')
assert len(build)==3
with zipfile.ZipFile(D/'先印这盘-ABC三种公牙.3mf','w',zipfile.ZIP_DEFLATED) as out:
    out.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    out.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    out.writestr('3D/3dmodel.model',ET.tostring(model,encoding='utf-8',xml_declaration=True))
