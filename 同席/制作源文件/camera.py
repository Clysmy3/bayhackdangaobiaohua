waves=[ring((0,0,.101),.060,.0012,oil,pot,96) for _ in range(3)]
cam=obj('Camera',bpy.data.cameras.new('Cookware'),(1,0,0));s.camera=cam
cam.data.clip_start=.005;cam.data.dof.use_dof=True
def placecam(pos,look,lens=50,fstop=5):
    cam.location=pos;cam.rotation_euler=(Vector(look)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=lens
    cam.data.dof.focus_distance=(Vector(look)-Vector(pos)).length
    cam.data.dof.aperture_fstop=fstop
def shot(t):
    xyz=Vector([motion[str(round(t*24))]["basket"][k][3] for k in range(3)])
    if t<5.75:return placecam((.73,-.34,1.55),(.437,0,.07),40,8)
    if t<11.75:
        a=.78-.39*(t-5.75)/6
        return placecam((.252+1.74*sin(a),.01-1.74*cos(a),.778-.082*(t-5.75)/6),(.252,.01,.164),48,6)
    if t<14.5:return placecam((.99,-.12,.56),(.395,.225,.122),71,7)
    if t<19.35:return placecam((.23,-.884,.358),(-.094,-.244,.143),61,6)
    if t<22.15:return placecam((.77,-.099,.33),(.37,.208,xyz.z+.136),59,7)
    if t<25.6:return placecam((1.28,-.536+.04*(t-22),.651),(.256,.094,.182),43,6)
    if t<30:return placecam((.942,-.38,.465),(.448,.0,.132+xyz.z*.45),47,7)
    if t<39.5:return placecam((.23,-.884,.358),(-.094,-.244,.143),61,6)
    if t<43:return placecam((.88,-.50,.301),(.444,0,.118+xyz.z*.32),53,8)
    if t<45.48:return placecam((.874,-.448,1.13),(.315,-.069,.125),48,7)
    if t<49.3:return placecam((.644,-.841,.420),(.353,-.216,.081+xyz.z*.64),49,7)
    if t<52.5:return placecam((.63,-.697,.571),(.407,-.244,.084),55,6)
    return placecam((.772,-1.55,.756),(.234,-.02,.158),46,6)
def setup(i):
    t=i/24
    d=motion[str(i)]
    for k,m in d['arm'].items():arm[k].matrix_world=Matrix(m)
    basket.matrix_world=Matrix(d['basket'])
    for j,o in enumerate(drops):
        dt=(t-40.53-j*.226)
        h=d['basket'][2][3]-.005-4.9*dt*dt
        o.hide_render=dt<0 or h<.102
        o.location=(.034*cos(2.4*j),.034*sin(2.4*j),h)
    for j,o in enumerate(waves):
        q=max(0,min(1,(t-(26.62 if t<36 else 40.22)-j*.16)/.66))
        o.hide_render=q<=0 or q>=1
        o.scale=(1+q,1+q,.88*(1-q))
    idx=0 if t<13.5 else 1 if t<19 else 2 if t<23 else 3 if t<27.5 else 6+math.ceil(39.5-t) if t<39.5 else 4 if t<43 else 5 if t<49.35 else 6
    if 35.2916<=t<37.12:idx=19+5-math.ceil(39.5-t)
    if 37.12<=t<38.7:idx=22+3-math.ceil(39.5-t)
    tex.image=screens[idx]
    shot(t)
def render(i):
    pathout=folder/(str(i).zfill(4)+'.jpg')
    if pathout.exists():return
    setup(i)
    s.render.filepath=str(pathout)
    st=time.perf_counter()
    bpy.ops.render.render(write_still=True)
    print("sec",i,round(time.perf_counter()-st,3),flush=True)
folder=P/os.environ.get('TX_DIR','preview');folder.mkdir(parents=True,exist_ok=True)
for it in os.environ.get('TX_FRAMES','0 185 309 400 519 568 600 651 728 989 1049 1144 1208 1335').split():
    if ':' in it:
        for i in range(*map(int,it.split(':'))):render(i)
    else:render(int(it))
