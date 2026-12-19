from pathlib import Path
import os
s=Path(os.environ['S'],'场景.py').read_text()
start=s[:s.index('lightarea((.065')].replace('HERE=Path(__file__).resolve().parent',"""HERE=Path(os.environ['S']);sys.path.insert(0,str(Path(__file__).resolve().parent))
import arc""")
start=start.replace("'f8e9d5','fff4dd',460,(1,1,.025),3,.28,.00012","'f6e9d9','fff7e9',475,(1,1,.08),4,.35,.00012")
start+=s[s.index('# B601-RS'):s.index('# Fixed tray')]
start+="""
cx,cy,top=study['center']
cake=node((cx,cy,0))
tube((0,0,.003),.084,.005,ceramic,cake,180)
lathe((0,0,0),[(0,.004),(.081,.004),(.085,.0048),(.092,.0069),(.097,.009),(.100,.0109),(.1006,.0124),(.1006,.0138),(.0998,.015),(.098,.015),(.094,.0139),(.084,.0117),(.081,.0114),(0,.0114)],ceramic,cake,220)
lathe((0,0,0),[(0,.0114),(.072,.0114),(.074,.0119),(.07488,.0127),(.075,.014),(.075,.072),(.07494,.075),(.07472,.0763),(.0742,.07683),(.0735,.0771),(.071,.077),(.045,.077),(0,.077)],cream,cake,248)
for j in range(11):ring((0,0,.015+j*.0054),.07481,.000245,cream,cake,144)
"""
start+=s[s.index('# Piping supply'):s.index('strokes=[Icing')].replace("'ef6876',.43),'e46278','f67b89',340","'ed8595',.43),'df8194','f096a2',920").replace("=.085\n","=.055\n").replace("=.0015\n","=.0014\n")
start=start.replace('air_pockets(butter,1520,.00015)','air_pockets(butter,1830,.00026)').replace('=.055\n','=.023\n');start=start.replace('530,(1,1,1),3,.28,.00017','530,(1,1,1),3,.38,.00028').replace('920,(1,1,1),3,.28,.00017','920,(1,1,1),4,.38,.00026');start+=s[s.index('cam=obj('):s.index('def lens(i):')]
start=start.replace('position=.135','position=.173').replace('air_pockets(butter,1830,.00026)','air_pockets(butter,810,.00024)').replace('air_pockets(cream,1350,.00014)','air_pockets(cream,969,.000128)').replace('920,(1,1,1),4,.38,.00026','817,(1.06,1.43,1.31),5,.50,.00034').replace('default_value=.30','default_value=.34')
Path('stage.py').write_text(start+'\n'+Path('renderstage.py').read_text())
