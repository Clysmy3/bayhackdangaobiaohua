"""B601-RS M7 管路与齿条估算。只算数，不连接驱动。Python 3.9+，无需安装依赖。
默认材料是文献中 60 °C 黑豆糊的幂律拟合，绝非白豆沙实测。适用范围见 ../M7白豆沙推力核算.md。
"""
import argparse
from math import pi, cos, sin, radians, tan, hypot, isfinite, isclose

R_MM = 8.0
R = R_MM / 1000
G = 9.80665
ROOT = pi / 2 - .18 + 2 * 1.30 * tan(radians(20))
WIDTH = 9.3
ARM = 1.5

def area(d):
    return pi * d ** 2 / 4  # mm²

def rack_stress(t):
    # 单齿在节线处受切向力，矩形截面固定于齿根的悬臂近似。忽略应力集中、分担与径向力偏心。
    return 6 * (t / R) * ARM / (WIDTH * ROOT ** 2)  # MPa

def force_to_torque(net_kg, eta):
    return net_kg * G * R / eta

def pressure_budget(t, d, eta, friction):
    return 1000 * (eta*t/R - friction) / area(d)  # kPa

def shaft_torque(pressure, d, eta, friction):
    return (friction + pressure * area(d) / 1000) * R / eta

def nozzle(slices=32, points=120):
    # V2/接头.py 的星形内壁等效为局部水力直径。末端锥形段取到 25.7 mm。
    rows = [(0,4,1.5),(2.5,4.65,1.25),(6,5.65,.55),(10,6.3,0),(25.7,9.55,0)]
    theta = [2*pi*i/points for i in range(points)]
    for (z1,r1,h1),(z2,r2,h2) in zip(rows,rows[1:]):
        for i in range(slices):
            u = (i+.5)/slices
            depth = h1 + u*(h2-h1)
            b = depth/2
            a = r1 + u*(r2-r1) - b
            A = pi*(a*a + b*b/2)
            perimeter = 2*pi*sum(hypot(a+b*cos(6*t), 6*b*sin(6*t)) for t in theta)/points
            yield 4*A/perimeter, (z2-z1)/slices, A

def components(hose_mm, outlet_mm, neck_mm, tip):
    # 两端各 25 mm 在倒钩上，筒侧转接件和短嘴的尺寸为假设。无 200 mL 现成装配。
    return {
        '软管': [(12., hose_mm-50, area(12.))],
        '两个接头': [(9.5, 25+58.2, area(9.5))],
        '针筒嘴': [(outlet_mm, neck_mm, area(outlet_mm))],
        '星形嘴': tip,
    }

def power_loss(dh, length, A, q, K, n):
    # Q[mL/s] → mm³/s。稳态幂律流体。对圆管使用 Rabinowitsch 修正。
    gamma = (3*n+1)/(4*n) * 8 * (1000*q/A) / dh
    return 4 * length / dh * K * gamma**n / 1000  # kPa

def simulate(groups, q, K, n):
    return {name:sum(power_loss(*g,q,K,n) for g in group) for name,group in groups.items()}

def checks():
    assert isclose(area(37.6)*30/1000,33.3109352245433)
    assert isclose(ROOT,2.337118935887023)
    assert isclose(R*1e3*2*pi,50.26548245743669)
    assert isclose(rack_stress(3),66.43993520647055)
    assert isclose(force_to_torque(10,.8),.980665)
    for t in [1.,2.,3.5,5.]:
        assert isclose(shaft_torque(pressure_budget(t,50,.8,10),50,.8,10),t)
    # n=1 退化为牛顿流体，核对 Hagen–Poiseuille 压降。
    assert isclose(power_loss(12,620,area(12),1.5,1.,1.),128*.620*1.5e-6/(pi*.012**4)/1e3)
    low,high = (sum(power_loss(*g,1.5,224,.3015) for g in nozzle(s,p)) for s,p in [(32,120),(128,480)])
    assert isclose(low,high,rel_tol=1e-4)
    print('通过排量、齿根、转矩反算、牛顿极限与花嘴积分收敛检查。')

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name,default,help_text in [
        ('diameter',50,'针筒内径 mm'),('eta',.8,'外部传动效率 0–1'),('friction',10,'活塞摩擦力 N'),
        ('hose',670,'软管总长 mm，含两端共 50 mm 的套接'),('outlet',4,'筒嘴最小内径 mm'),
        ('neck',10,'筒嘴等径段长 mm'),('flow',1.5,'流量 mL/s'),('K',224,'稠度系数 Pa·sⁿ'),
        ('n',.3015,'幂律指数'),('kg',None,'秤上实际总推力的净增读数 kg，包含密封摩擦'),
        ('kpa',None,'外部给定或测得的实际筒内表压 kPa，另计摩擦')]:
        ap.add_argument('--'+name,type=float,default=default,help=help_text)
    ap.add_argument('--check',action='store_true',help='运行数值自检')
    a = ap.parse_args()
    if a.check:
        checks()
        return
    if any(v is not None and (not isfinite(v) or v<0) for v in vars(a).values()) or min(a.diameter,a.eta,a.outlet,a.flow,a.K,a.n)<=0 or a.eta>1 or a.hose<50:
        ap.error('请检查非负有限数值。直径、流量、K、n 和效率应为正，效率≤1，管总长≥50 mm。')
    if a.kg is not None and a.kpa is not None:
        ap.error('总推力与压力选一种输入。')
    d = a.diameter
    v = 1000*a.flow/area(d)
    omega = v/R_MM
    print(f'筒径 {d:g} mm，{a.flow:g} mL/s，杆速 {v:.3f} mm/s，轴速 {omega:.4f} rad/s = {omega*30/pi:.2f} rpm。')
    print(f'若容量 200 mL，行程 {200000/area(d):.1f} mm，输出轴转 {200000/area(d)/R_MM/(2*pi):.3f} 圈。')
    if a.kg is not None:
        t = force_to_torque(a.kg,a.eta)
        print('用秤测到的总力换算，已包含胶塞摩擦，不再另加。')
    else:
        p = a.kpa
        if p is None:
            g = components(a.hose,a.outlet,a.neck,list(nozzle()))
            losses = simulate(g,a.flow,a.K,a.n)
            p = sum(losses.values())
            print('幂律演算，默认是 60 ℃ 黑豆糊参数，非白豆沙预测。短嘴可能显著外推。')
            print('、'.join(f'{k} {v:.1f} kPa' for k,v in losses.items()))
            print(f'若材料有屈服应力，无滑移起流系数约 {sum(4*L/dh for group in g.values() for dh,L,_ in group):.1f} Pa/Pa。此项另算。')
        print(f'筒压 {p:.2f} kPa，另计摩擦 {a.friction:g} N。')
        t = shaft_torque(p,d,a.eta,a.friction)
    f = t*a.eta/R
    print(f'总推力 {f:.1f} N ≈ {f/G:.1f} kgf，所需轴矩 {t:.3f} N·m，占 5 N·m 额定值 {t/5:.0%}。')
    print(f'理想齿面切向力 {t/R:.1f} N，分离力 {t/R*tan(radians(20)):.1f} N，单齿名义弯曲应力 {rack_stress(t):.1f} MPa。')
    print('仅为负载换算。没有验证低速连续能力、打印件载荷与管路耐压。')
if __name__=='__main__':
    main()
