"""Read-only inspection of the prearranged 04H Bambu Studio slice. Run with plate_1.gcode.
Assumes original bed coordinates and object labels. No printer connection or commands.
"""
import sys, json, math, hashlib
from collections import defaultdict
from pathlib import Path

def read(file):
    paths = defaultdict(list)
    obj = None
    feature = ''
    x = y = z = 0.
    width = height = None
    absolute = relative_e = False
    with file.open() as stream:
        for line in stream:
            val = line.rsplit(':',1)[-1].strip()
            if line.startswith('; Z_HEIGHT:'): z = float(val)
            elif line.startswith('; LAYER_HEIGHT:'): height = float(val)
            elif line.startswith('; LINE_WIDTH:'): width = float(val)
            elif line.startswith('; start printing object, unique label id:'): obj = int(val)
            elif line.startswith('; stop printing object'): obj = None
            elif line.startswith('; FEATURE:'): feature = val
            elif line.startswith(('M83','M82')): relative_e = line.startswith('M83')
            elif line.startswith(('G90','G91')): absolute = line.startswith('G90')
            elif line.startswith(('G0 ','G1 ','G2 ','G3 ')):
                args = {s[0]:float(s[1:]) for s in line.partition(';')[0].split()[1:] if s[0] in 'XYE'}
                x0, y0 = x, y
                x, y = args.get('X',x), args.get('Y',y)
                if obj is None or feature in ('Custom','Brim') or args.get('E',0.) <= 0: continue
                assert absolute and relative_e and not line.startswith(('G2 ','G3 ')), line
                if (x,y) == (x0,y0): continue
                assert width and height and z
                paths[obj,z].append((x0,y0,x,y,width/2,height))
    return paths

def z_bore(path,cx,cy):
    # Vertical axis, using the closest point on every extrusion segment in this layer.
    r = math.inf
    for x,y,b,c,w,_ in path:
        dx,dy = b-x,c-y
        u = max(0,min(1,((cx-x)*dx + (cy-y)*dy)/(dx*dx+dy*dy)))
        r = min(r, math.hypot(x+u*dx-cx,y+u*dy-cy)-w)
    return r

def x_bore(layers,cy,cz):
    # Project extrusions overlapping the entire 7 mm wall onto YZ. Bound each
    # by its full width and height even on bridging segments (conservative).
    r = math.inf
    for z,segments in layers.items():
        if abs(z-cz)>3: continue
        for x,y,b,c,w,h in segments:
            if max(x,b)+w<30.4 or min(x,b)-w>37.4: continue
            dy = max(0, min(y,c)-w-cy,cy-max(y,c)-w)
            dz = max(0, z-h-cz,cz-z)
            r = min(r, math.hypot(dy,dz))
    return r

def inspect(file):
    paths = read(file)
    groups = {i:{z:p for (j,z),p in paths.items() if i==j} for i in (8,20,21,25,26)}
    base = groups[8]
    assert len(base)==302 and abs(max(base)-60.4)<0.001
    d = 19/math.sqrt(2)
    out = dict(gcode_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
        units='mm',profile='04H',scope='Nominal toolpaths, no brim. Axis clearance based on extrusion width and height. Excludes sag, shrinkage and physical tolerance.',
        plate_x_range=[30.4,37.4],plate=[],strips=[])
    for z in [42-d,42+d]:
        for y in [74-d,74+d]:
            diameter = x_bore(base,y,z)*2
            assert 3.0 < diameter < 3.7, (y,z,diameter)
            out['plate'].append(dict(y=round(y,3),z=round(z,3),clear_diameter=round(diameter,3)))
    for i,x,t in [(20,63,1),(21,87,1),(25,130,2),(26,154,2)]:
        layers = groups[i]
        assert sorted(layers) == [n/5 for n in range(1,5*t+1)]
        holes = [min(z_bore(p,x,y)*2 for p in layers.values()) for y in (154-d,154+d)]
        assert all(3.0 < v < 3.7 for v in holes), (i,holes)
        out['strips'].append(dict(part='Y'+str(t),x=x,layer_count=len(layers),
                                height=max(layers),clear_diameters=[round(v,3) for v in holes]))
    return out

if __name__ == '__main__':
    print(json.dumps(inspect(Path(sys.argv[1])),indent=2,ensure_ascii=False))
