"""右手运嘴、左手转台和挤压的离线动作谱。长度 mm，角度 °，计时用画格。
所有数值都是这支短片的设计参数，并非设备参数或教程实测数据。
"""
from math import sin, cos, pi, radians
import numpy as np

FPS = 24
CENTER = np.array([.465, 0., .087])  # rotation centre, top of cake (metres)
GRIP_HALF = .016
GRIP_TO_HEEL = np.array([.012, 0., -.128])
SLOT = 16.
STANDOFF = 2.48  # short, free span between steel and resting buttercream
BEVEL = 35.
LIP = SLOT * np.array([-sin(radians(BEVEL)), 0., cos(radians(BEVEL))])
MOUND = [(0,0),(.0087,0),(.0086,.001),(.0063,.005),(.0042,.010),(.002,.015),(.00075,.017),(0,.0173)]
ROWS = ('花心', '内瓣', '中瓣', '外瓣')
STEPS = ('对位', '落嘴', '起瓣', '提腕', '落瓣', '收压', '离花', '回腕', '退让', '成花')

def smooth(t):
    t = min(1., max(0., t))
    return t**3*(10.-15.*t+6.*t*t)

def ramp(t, r=.18):
    """Cosine ease into a constant angular speed, then ease out."""
    if t > .5:
        return 1. - ramp(1.-t, r)
    t = max(t, 0.)
    return (t/2-r*sin(pi*t/r)/(2*pi) if t < r else t-r/2)/(1-r)

def schedule():
    spans = []
    frame, table = 72, 0.
    # Per row: petals, time squeezing, time off, additional indexing between rows.
    for row, (count, on, off, offset) in enumerate([(1,72,27,0), (3,38,24,30),
                                                     (5,36,23,24), (7,38,23,14)]):
        table += offset
        for k in range(count):
            step = 398 if row == 0 else 360/count
            spans.append(dict(id=len(spans), row=row, name=ROWS[row], k=k+1, n=count,
                              a=frame, b=frame+on, angle=table, turn=step))
            frame += on+off
            table += step
    return spans

SPANS = schedule()
LAST = SPANS[-1]['b']
END = LAST + 127

def zrot(angle):
    a = radians(angle)
    return np.array([[cos(a),-sin(a),0],[sin(a),cos(a),0],[0.,0.,1.]])

def pose(state):
    """Return the world heel position and rotation. State remains in mm and degrees."""
    radius, height, sweep, opening, roll, turn, pressure = state
    x = radians(roll)
    y = radians(BEVEL - opening)
    rx = np.array([[1.,0.,0.],[0.,cos(x),-sin(x)],[0.,sin(x),cos(x)]])
    ry = np.array([[cos(y),0.,sin(y)],[0.,1.,0.],[-sin(y),0.,cos(y)]])
    rz = zrot(sweep)
    return CENTER + rz @ np.array([-radius,0.,height])*.001, rz @ rx @ ry

def free_span(t):
    # The tip begins to peel radially outwards during pressure release.
    return STANDOFF+.83*smooth((t-.79)/.21)

def stroke(event, t):
    """One loaded stroke, including zero-pressure boundary samples."""
    row = event['row']
    u = ramp(t)
    table = event['angle'] + event['turn'] * u
    # Normalised squeeze cue, not calibrated flow. Pressure falls BEFORE free motion.
    pressure = smooth(t/.196) * smooth((1.-t)/.245) * (.80+.20*sin(pi*u)**2)
    if row == 0:
        # Roll the bud around a prepared cone. Spiral out as the seam closes.
        r = 4.15 + 2.24*u
        h = 8.45 - 2.7*u + 1.88*sin(pi*u)
        sweep = -6.8 + 13.6*u
        beta = -13.20 + 6.1*u + 1.48*sin(pi*u)
        roll = -.63 + 1.26*u
    else:
        # A distinct rising and descending arch for each petal. Stagger the
        # highest point a little and tuck the trailing edge under the next.
        j = row-1
        phase = event['id']*2.39996
        arch = sin(pi*(u+.055*sin(phase)*sin(pi*u)))
        r = (7.53,10.55,13.65)[j] + (.77,1.03,1.40)[j]*(1-2*u)
        r += (.24,.51,.83)[j]*arch + .21*sin(phase)
        h = (4.52,2.87,1.58)[j]+(4.18,4.95,4.87)[j]*arch*(1.+.078*cos(phase))
        h += .32*(1.-2.*u)+.14*sin(phase)
        sweep = (13.8,12.1,10.4)[j]*(2*u-1)
        beta = (-6.35,2.8,16.6)[j] + (5.9,9.4,13.6)[j]*arch
        beta += (1.85,2.45,3.32)[j]*(1.-2.*u) + 1.13*sin(phase) + .72*sin(2*pi*u)
        roll = (2*u-1)*((2.,3.7,5.8)[j]+3.*arch) + 1.68*arch*sin(phase)
        if event['k'] == 1:
            r -= (.62,.82,1.18)[j]*(1.-smooth((u-.09)/.48))
        if row >= 2 and event['k'] == event['n']-1:
            # The preceding row closes underneath this seam.
            r += (1.22 if row == 2 else 1.18)*smooth((u-.54)/.35)
        if event['k'] == event['n']:
            if row == 3:
                r += .84*(1.-smooth((u-.23)/.3))
            # Pass in front of the first petal, instead of cutting through it.
            over = smooth((u-(.43,.33,.21)[j])/(.37,.42,.42)[j])
            r += (2.9,3.32,3.88)[j]*over
            beta += (4.5,6.,8.6)[j]*over
    return np.array([r+free_span(t),h,sweep,beta,roll,table,pressure])

def gesture(frame):
    """Keep lifting, sideways travel and touchdown separate from the squeeze."""
    for i,e in enumerate(SPANS):
        a,b = e['a'],e['b']
        if frame < a:
            end = stroke(e,0.)
            if i == 0:
                # Approach from off the cake. Descend only when over the core.
                v = smooth((frame-6)/39)
                q = end.copy()
                q[:5] = end[:5]*v+np.array([118.,end[1],-23.,13.,-5.])*(1-v)
                q[1] += 60*(1.-smooth((frame-27)/45))
                return e, q, 0 if frame<42 else 1
            prev = SPANS[i-1]
            t = (frame-prev['b'])/(a-prev['b'])
            start = stroke(prev,1.)
            v = smooth(t)
            q = start + (end-start)*v
            # Peel away from the fresh edge, move back with the valve closed.
            free = sin(pi*t)**2
            q[0] += 7.5*free
            q[1] += 8.85*free
            return (prev if t<.5 else e), q, 6 if t<.33 else 7 if t<.68 else 1
        if frame <= b:
            t = (frame-a)/(b-a)
            return e, stroke(e,t), 2 if t<.18 else 3 if t<.5 else 4 if t<.78 else 5
    v = smooth((frame-LAST)/37)
    w = smooth((frame-LAST-16)/47)
    q = stroke(SPANS[-1],1.)
    q[1] += 69*v
    q[0] += 22*smooth((frame-LAST)/20)+86*w
    q[2] += 14*w
    q[3:5] += (np.array([10.,0.])-q[3:5])*v
    q[5] += 72*smooth((frame-LAST-47)/80)
    return SPANS[-1], q, 6 if frame<LAST+12 else 8 if frame<LAST+63 else 9
