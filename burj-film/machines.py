"""근접 컷에 나오는 중장비: 굴착기, 덤프트럭, 천공기, 타워크레인, 콘크리트 타설 붐"""
from detail import *
from detail import V3, unit
mats = lambda h: [h[k] for k in ORDER]
I = IX

def bolts(s, pts, ax, r=.022, h=.02, m=None):
    for p in pts: s.disc(p, ax, r, h, 6, I['galv'] if m is None else m)
def rail(s, pts, z0=0., h=1.05, r=.022, m=None, mid=True):
    """난간: 기둥과 가로대"""
    m = I['yel'] if m is None else m; P = [V3(*p) for p in pts]
    for a, b in zip(P, P[1:]):
        L = np.linalg.norm(b-a); n = max(1, round(L/1.6))
        for k in range(n+1): q = a+(b-a)*k/n; s.rod(q, q+V3(0,0,h), r, 8, m)
        for q in ((h, h*.52) if mid else (h,)): s.rod(a+V3(0,0,q), b+V3(0,0,q), r, 8, m)
def cyl_pair(h, r=.075):
    """유압 실린더: 통과 로드를 따로 두고 매 프레임 두 점 사이에 맞춘다"""
    a = Mesh(); a.tube([(0,0,0),(0,0,1)], r, 16, I['yel']); a.tube([(0,0,.96),(0,0,1.0)], r*1.18, 16, I['blk']); b = Mesh(); b.tube([(0,0,0),(0,0,1)], r*.52, 14, I['chrome']); a, b = a.fine('cylA', mats(h), 0), b.fine('cylB', mats(h), 0); return obj('cylA', a), obj('cylB', b)
def aim(o, a, b, L=None):
    d = b-a; l = np.linalg.norm(d); o.location = a; o.rotation_euler = Vector(d).to_track_quat('Z', 'Y').to_euler(); o.scale = (1, 1, l if L is None else L)
def hyd(c, a, b, body):
    a, b = np.asarray(a), np.asarray(b); aim(c[0], a, b, body); aim(c[1], a, b)
def place(o, M): o.matrix_world = M

class Excavator:
    """약 36톤급. boom/stick/bucket 각도와 선회각으로 움직인다"""
    def __init__(s, h, crew=None):
        s.h = h; MT = mats(h); s.all = []; W = 1.38
        u = Mesh()                                              # 하부: 궤도
        for sg in (1, -1):
            y0 = sg*W; L, r = 1.95, .46
            path = [(L+r*math.cos(a), r+.04+r*math.sin(a)) for a in np.linspace(-math.pi/2, math.pi/2, 9)]+[(x, 2*r+.04-.03*math.sin(math.pi*(x+L)/(2*L))) for x in np.linspace(L, -L, 20)[1:-1]]+[(-L+r*math.cos(a), r+.04+r*math.sin(a)) for a in np.linspace(math.pi/2, 1.5*math.pi, 9)]+[(x, .04) for x in np.linspace(-L, L, 20)[1:-1]]
            P = np.array(path); seg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1); T = seg.sum(); N = 46; s.path = P
            cum = np.concatenate([[0], np.cumsum(seg)]); Q = np.vstack([P, P[:1]])
            for k in range(N):                                  # 슈 하나하나
                d = T*k/N; x, z = np.interp(d, cum, Q[:,0]), np.interp(d, cum, Q[:,1]); x2, z2 = np.interp((d+.02) % T, cum, Q[:,0]), np.interp((d+.02) % T, cum, Q[:,1]); a = math.atan2(z2-z, x2-x); ca, sa = math.cos(a), math.sin(a)
                loc = lambda u0, w0: (x+u0*ca+w0*sa, z+u0*sa-w0*ca); w = T/N*.47
                u.ext([loc(-w, 0), loc(w, 0), loc(w, .035), loc(-w, .035)], y0-.30, y0+.30, I['gry']); [u.ext([loc(q-.012, .03), loc(q+.012, .03), loc(q+.008, .075), loc(q-.008, .075)], y0-.30, y0+.30, I['gry']) for q in (-w*.7, 0, w*.7)]; u.ext([loc(-w*.95, -.10), loc(w*.95, -.10), loc(w*.95, 0), loc(-w*.95, 0)], y0-.09, y0+.09, I['blk'])
            u.ext([(-1.75,.30),(1.75,.30),(1.75,.66),(1.2,.74),(-1.2,.74),(-1.75,.66)], y0-.15, y0+.15, I['blk'])
            for x in (-L, L):
                u.disc((x, y0, r+.04), (0,1,0), .36, .12, 26, I['blk']); u.disc((x, y0, r+.04), (0,1,0), .20, .46, 18, I['yel']); bolts(u, [(x+.14*math.cos(TAU*k/10), y0+sg*.235, r+.04+.14*math.sin(TAU*k/10)) for k in range(10)], (0,1,0))
                for k in range(18 if x < 0 else 0): a = TAU*k/18; u.disc((x+.37*math.cos(a), y0, r+.04+.37*math.sin(a)), (0,1,0), .035, .10, 6, I['gry'])
            for x in np.linspace(-1.45, 1.45, 8): u.disc((x, y0, .20), (0,1,0), .12, .44, 14, I['blk']); u.disc((x, y0+sg*.225, .20), (0,1,0), .05, .03, 8, I['gry'])
            for x in (-.7, .7): u.disc((x, y0, .86), (0,1,0), .07, .30, 12, I['blk'])
        u.box(-1.0,-1.25,.45,1.0,1.25,.85, I['blk']); u.disc((0,0,.98),(0,0,1),.78,.26,36,I['blk']); bolts(u, [(.72*math.cos(TAU*k/28),.72*math.sin(TAU*k/28),1.10) for k in range(28)], (0,0,1), .025, .04)
        s.under = obj('exU', u.fine('exU', MT, .008, 1))
        b = Mesh()                                              # 상부: 원점은 선회 중심, 바닥 1.12
        b.box(-2.75,-1.45,1.12,1.75,1.45,1.34, I['blk'])
        b.ext([(-1.05,1.34),(1.62,1.34),(1.62,1.72),(1.25,1.95),(-1.05,1.95)], -1.45, -.42, I['yel'])                    # 연료·유압 탱크 쪽
        b.ext([(-2.35,1.34),(-.55,1.34),(-.55,2.62),(-2.25,2.62),(-2.35,2.5)], -1.45, 1.45, I['yel'])                    # 엔진룸
        b.prism(([(-2.35-.62*(1-abs(k)**4), 1.43*k) for k in np.linspace(1, -1, 17)]), 1.26, 2.34, I['blk'])
        for sg in (1, -1):                                      # 문 이음새, 통풍 그릴, 손잡이
            for x0, x1 in ((-2.2,-1.45),(-1.40,-.62)):
                b.box(x0, sg*1.455-.012, 1.45, x1, sg*1.455+.012, 2.46, I['yel']); [b.box(x0+.10, sg*1.47-.006, z, x1-.10, sg*1.47+.012, z+.03, I['blk']) for z in np.arange(1.75, 2.3, .065)]; b.box(x1-.14, sg*1.475-.01, 1.58, x1-.08, sg*1.475+.02, 1.68, I['blk'])
        b.box(-2.0,-1.0,2.62,-.8,.9,2.72, I['yel']); [b.box(-1.9+.13*k,-.7,2.72,-1.84+.13*k,.6,2.735, I['blk']) for k in range(8)]; b.tube([(-1.75,-.95,2.6),(-1.75,-.95,3.10),(-1.80,-.95,3.22),(-1.95,-.95,3.30)], .062, 14, I['gry']); b.disc((-1.05,.75,2.85),(0,0,1),.13,.36,18,I['blk']); b.disc((-1.05,.75,3.06),(0,0,1),.16,.07,18,I['blk'])
        rail(b, [(-2.2,-1.38,2.62),(-.62,-1.38,2.62)], h=.62); rail(b, [(-2.2,1.38,2.62),(-.95,1.38,2.62)], h=.62); rail(b, [(-.95,-1.38,1.95),(1.15,-1.38,1.95)], h=.72)
        [b.box(1.1,-1.62,z,1.5,-1.44,z+.03, I['blk']) for z in (1.30,1.55)]; b.box(.5,-1.40,1.95,1.0,-1.0,2.02, I['blk'])
        for y in (-.30, .30): b.ext([(.55,1.34),(1.72,1.34),(1.62,2.02),(1.30,2.28),(1.05,2.24)], y-.045, y+.045, I['yel'])  # 붐 받침
        b.disc((1.32,0,2.02),(0,1,0),.12,.74,20,I['galv'])
        # 운전실: 기둥, 유리, 지붕
        C = [(.02,1.36),(1.62,1.36),(1.78,1.95),(1.52,3.02),(.10,3.02),(.02,2.6)]
        for y in (.50, 1.42):
            for a, c in zip(C, C[1:]+C[:1]): b.beam((a[0],y,a[1]),(c[0],y,c[1]),.042,I['blk'])
        for x, z in ((1.62,1.36),(1.78,1.95),(1.52,3.02),(.10,3.02),(.02,2.6)): b.beam((x,.50,z),(x,1.42,z),.042,I['blk'])
        b.beam((.78,1.42,1.36),(.78,1.42,3.02),.035,I['blk']); b.box(.0,.44,3.0,1.60,1.48,3.12, I['yel']); b.box(.0,.46,1.34,1.64,1.46,1.62, I['yel']); b.face([(.02,1.44,1.62),(.78,1.44,1.62),(.78,1.44,2.0),(.02,1.44,2.0)], None, I['yel'])
        b.box(.35,.75,1.62,.85,1.18,1.86, I['blk']); b.box(.28,.75,1.86,.42,1.18,2.55, I['blk']); b.box(1.25,.8,1.62,1.45,1.12,2.2, I['blk']); [b.rod((1.0,y,1.7),(1.12,y,2.12),.02,8,I['blk']) for y in (.68,1.26)]
        b.tube([(1.70,1.44,1.9),(1.86,1.60,2.1),(1.86,1.60,2.5)], .016, 8, I['blk']); b.box(1.82,1.50,2.42,1.86,1.72,2.80, I['blk']); [b.box(1.45,y,3.12,1.58,y+.18,3.24, I['flood']) for y in (.55,1.2)]; b.disc((.3,.95,3.17),(0,0,1),.05,.12,12,I['red'])
        b.tube([(1.68,.95,2.05),(1.62,1.05,2.55)], .011, 6, I['blk'])
        s.house = obj('exH', b.fine('exH', MT, .022, 2))
        g = Mesh(); y0, y1 = .52, 1.40; g.face([(1.79,y0,1.95),(1.79,y1,1.95),(1.53,y1,3.0),(1.53,y0,3.0)]); g.face([(1.63,y0,1.6),(1.63,y1,1.6),(1.79,y1,1.95),(1.79,y0,1.95)])
        for y in (.50, 1.42): g.face([(.82,y,1.62),(1.66,y,1.62),(1.78,y,1.95),(1.52,y,3.0),(.82,y,3.0)]); g.face([(.04,y,2.0),(.76,y,2.0),(.76,y,3.0),(.12,y,3.0),(.04,y,2.6)])
        s.glass = obj('exG', g.build('exG', [h['pane']]))
        m = Mesh()                                              # 붐: 꺾인 상자 단면, 원점은 뿌리 핀
        top = [(-.10,.17),(.9,.62),(2.75,1.72),(3.4,1.84),(5.75,.98),(6.02,.78)]; bot = [(6.02,.52),(5.72,.50),(3.35,1.02),(2.9,.98),(1.0,-.06),(-.10,-.17)]
        m.ext(top+bot, -.24, .24, I['yel']); [m.ext([q for q in ((3.0,1.9),(3.45,1.98),(3.5,1.78),(2.9,1.72))], y-.03, y+.03, I['yel']) for y in (-.16,.16)]
        m.disc((0,0,0),(0,1,0),.19,.56,20,I['yel']); m.disc((5.90,0,.65),(0,1,0),.17,.60,20,I['yel']); m.disc((5.90,0,.65),(0,1,0),.07,.70,14,I['galv']); m.disc((3.02,0,1.25),(0,1,0),.10,.72,16,I['galv'])
        for y in (-.11,-.04,.04,.11): m.tube([(.0,y,.35),(.9,y,.72),(2.72,y,1.82),(3.4,y,1.95),(4.4,y,1.62)], .024, 8, I['hose'])
        for x, z in ((1.3,.92),(2.2,1.46),(3.9,1.78)): m.box(x-.03,-.16,z-.10,x+.03,.16,z+.05, I['gry'])
        m.box(1.9,.24,.88,2.12,.34,1.02, I['flood']); s.boom = obj('exB', m.fine('exB', MT, .018, 2))
        k = Mesh()                                              # 암: 원점은 붐 끝 핀
        k.ext([(-.95,.16),(-.75,.34),(.05,.30),(2.75,.13),(2.86,0),(2.75,-.13),(.35,-.26),(-.1,-.24),(-.8,.02)], -.20, .20, I['yel']); k.disc((0,0,0),(0,1,0),.16,.50,18,I['galv']); k.disc((2.78,0,0),(0,1,0),.12,.50,16,I['galv']); k.disc((-.82,0,.18),(0,1,0),.08,.50,14,I['galv'])
        [k.tube([(-.5,y,.25),(-.4,y,.345),(.05,y,.322),(.6,y,.284),(1.5,y,.230),(1.62,y,.15)], .022, 8, I['hose']) for y in (-.09,.09)]
        for y in (-.15, .15): k.ext([(-.16,.26),(.02,.56),(.09,.62),(.21,.62),(.28,.56),(.52,.23)], y-.025, y+.025, I['yel'])   # 버킷 실린더를 암에 잡아 주는 브래킷
        k.disc((.15,0,.52),(0,1,0),.055,.40,14,I['galv']); s.stick = obj('exS', k.fine('exS', MT, .016, 2))
        q = Mesh()                                              # 버킷: 원점은 암 끝 핀. 벌어진 쪽이 +x
        fx = lambda L: [(-x, z) for x, z in L]; out = [(-.10,.18),(-.42,-.05),(-.62,-.45),(-.60,-.88),(-.30,-1.22),(.15,-1.38),(.55,-1.36)]; inn = [(x*.93+.02, z*.95) for x, z in out][::-1]
        q.ext(fx(out+inn), -.72, .72, I['blk'])
        for y in (-.72, .72): q.ext(fx(out+[(.60,-1.25),(.36,-.45),(.22,.05),(.12,.20)]), y-.025, y+.025, I['blk'])
        for y in np.linspace(-.62, .62, 5): q.ext(fx([(.45,-1.44),(.60,-1.45),(.86,-1.33),(.62,-1.29),(.45,-1.30)]), y-.06, y+.06, I['gry'])
        for y in (-.15, .15): q.ext(fx([(-.14,.14),(.14,.14),(.14,-.05),(-.3,-.12)]), y-.035, y+.035, I['blk'])
        s.bucket = obj('exK', q.fine('exK', MT, .012, 1)); s.cy = [cyl_pair(h, .095), cyl_pair(h, .095), cyl_pair(h, .10), cyl_pair(h, .08)]; l = Mesh(); [l.beam((0,y,0),(1,y,0),.045,I['blk']) for y in (-.18,.18)]; l.disc((1,0,0),(0,1,0),.06,.50,16,I['galv']); l.disc((0,0,0),(0,1,0),.06,.50,16,I['galv']); s.link = [obj('exL', l.fine('exL', MT, .01, 1)) for _ in range(2)]
        s.op = Human(h, 71); s.load = None; s.all = [s.under, s.house, s.glass, s.boom, s.stick, s.bucket, *s.link, *[o for c in s.cy for o in c], s.op.o]
    def set(s, x, y, z, body, swing, bo, st, bk):
        """bo: 붐 각, st: 암의 절대각, bk: 버킷의 절대각(모두 수평 기준, 아래가 음수)"""
        B = Matrix.Translation((x, y, z)); s.under.matrix_world = B@Matrix.Rotation(body, 4, 'Z'); H = B@Matrix.Rotation(swing, 4, 'Z'); s.house.matrix_world = s.glass.matrix_world = H; R = lambda a: Matrix.Rotation(-a, 4, 'Y'); rt = Vector((1.32, 0, 2.02))
        MB = Matrix.Translation(rt)@R(bo-.18); s.boom.matrix_world = H@MB; tip = MB@Vector((5.90, 0, .65)); MS = Matrix.Translation(tip)@R(st); s.stick.matrix_world = H@MS; wr = MS@Vector((2.78, 0, 0)); MK = Matrix.Translation(wr)@R(bk); s.bucket.matrix_world = H@MK
        W = lambda v: np.array(H@v)
        for c, sg in zip(s.cy[:2], (1, -1)): hyd(c, W(Vector((1.62, sg*.36, 1.50))), W(MB@Vector((3.02, sg*.34, 1.25))), 1.75)
        hyd(s.cy[2], W(MB@Vector((3.2, 0, 2.0))), W(MS@Vector((-.82, 0, .20))), 1.6); a = MS@Vector((2.32, 0, .30)); e = MK@Vector((.14, 0, .18)); j = MS@Vector((2.42, 0, .62)); hyd(s.cy[3], W(MS@Vector((.15, 0, .52))), W(j), 1.35)
        for o, p, q in ((s.link[0], MS@Vector((2.40, 0, .05)), j), (s.link[1], j, e)): d = q-p; o.matrix_world = H@Matrix.Translation(p)@Vector((1,0,0)).rotation_difference(d).to_matrix().to_4x4()@Matrix.Scale(d.length, 4, (1,0,0))
        p = H@Vector((.52, .96, 1.44)); s.op.pose(p.x, p.y, p.z, swing, hip=.42, lean=-.05, fl=(.55,.14,.08), fr=(.55,-.14,.08), hl=(.50,.28,.68), hr=(.50,-.28,.68)); s.tooth = np.array(H@MK@Vector((-.7, 0, -1.36))); s.mouth = np.array(H@MK@Vector((-.30, 0, -.80))); s.MK = H@MK; return s.tooth
    def reach(s, r, z):
        """버킷 핀을 (앞으로 r, 높이 z)에 두는 붐·암 각도"""
        x, y = r-1.32, z-2.02; a, b = math.hypot(5.90, .65), 2.78; D = min(math.hypot(x, y), (a+b)*.998); th = math.atan2(y, x); A = math.acos(clamp((a*a+D*D-b*b)/(2*a*D), -1, 1)); e = th+A; px, py = a*math.cos(e), a*math.sin(e); return e-math.atan2(.65, 5.90)+.18, math.atan2(D*math.sin(th)-py, D*math.cos(th)-px)
    def show(s, v):
        for o in s.all: o.hide_render = o.hide_viewport = not v

class Truck:
    """8×4 덤프트럭. 원점은 뒤쪽 바퀴 중심 부근 지면, +x가 앞"""
    def __init__(s, h, cab='wht', bed='yel'):
        MT = mats(h); t = Mesh(); C, D = I[cab], I[bed]
        for y in (-.42, .42): t.box(-2.6,y-.05,.80,6.6,y+.05,1.08, I['blk'])
        [t.box(x,-.42,.84,x+.10,.42,1.0, I['blk']) for x in np.arange(-2.4, 6.4, 1.1)]
        s.wheels = []; w = Mesh(); R = .54                      # 바퀴: 접지 무늬 블록, 림, 너트
        prof = [(-.15,.40),(-.155,.47),(-.14,.515),(-.10,.53),(.10,.53),(.14,.515),(.155,.47),(.15,.40)]; N = 44; i0 = len(w.v)
        for k in range(N): a = TAU*k/N; w.v += [(r*math.cos(a), y, r*math.sin(a)) for y, r in prof]; w.c += [0]*8
        for k in range(N):
            for j in range(7): w.f.append((i0+k*8+j, i0+k*8+j+1, i0+((k+1)%N)*8+j+1, i0+((k+1)%N)*8+j)); w.m.append(I['rubber']); w.uv += [(0,0)]*4
        for k in range(36):
            a = TAU*k/36; ca, sa = math.cos(a), math.sin(a)
            for y0, y1, o in ((-.145,-.05,0),(-.035,.035,.5),(.05,.145,0)):
                aa = a+TAU/36*o; q = .032; w.ext([(r0*math.cos(aa+d), r0*math.sin(aa+d)) for r0, d in ((.525,-q),(.548,-q),(.548,q),(.525,q))], y0, y1, I['rubber'])
        w.tube([(0,-.13,0),(0,.05,0),(0,.10,0)], [.40,.38,.20], 28, I['wht'], caps=False); w.disc((0,.07,0),(0,1,0),.30,.03,28,I['wht']); w.disc((0,.12,0),(0,1,0),.13,.16,18,I['blk']); bolts(w, [(.19*math.cos(TAU*k/10),.10,.19*math.sin(TAU*k/10)) for k in range(10)], (0,1,0), .022, .04); [w.disc((.27*math.cos(TAU*(k+.5)/8),.087,.27*math.sin(TAU*(k+.5)/8)),(0,1,0),.045,.006,12,I['blk']) for k in range(8)]
        wm = w.fine('trW', MT, .006, 1)
        for x in (-.70, .70, 3.75, 5.35):
            for sg in (1, -1):
                for off in ((1.08, .74) if x < 1 else (1.06,)): s.wheels.append((obj('trW', wm), x, sg*off, sg))
            t.disc((x,0,R),(0,1,0),.09,1.9,12,I['blk']); [t.box(x-.55,y-.04,.70,x+.55,y+.04,.80, I['gry']) for y in (-.55,.55)]
        t.box(2.0,.62,.62,3.05,1.18,1.12, I['galv']); t.box(1.8,-1.15,.62,2.9,-.65,1.10, I['blk']); [t.box(-1.45,sg*1.25-.02,.30,-1.41,sg*.70,.95, I['rubber']) for sg in (1,)]; [t.box(-1.45,-1.25,.30,-1.41,-.70,.95, I['rubber'])]
        # 운전실
        t.ext([(4.55,.98),(6.72,.98),(6.80,1.45),(6.76,2.0),(6.50,2.98),(6.35,3.08),(4.75,3.08),(4.55,2.95)], -1.20, 1.20, C); t.box(6.55,-1.24,.50,6.92,1.24,.98, I['blk']); t.box(6.72,-1.18,.98,6.86,1.18,1.12, C)
        [t.box(6.78,-.85,z,6.845,.85,z+.045, I['blk']) for z in np.arange(1.18,1.80,.085)]; [t.box(6.88,sg*.78-.20,.62,6.96,sg*.78+.20,.86, I['flood']) for sg in (1,-1)]; t.box(6.93,-.28,.60,6.95,.28,.74, I['wht'])
        for sg in (1, -1):
            t.ext([(5.15,2.02),(6.30,2.02),(6.42,2.18),(6.30,2.78),(5.15,2.78)], sg*1.195-.012, sg*1.195+.012, I['dark']); t.ext([(5.05,1.05),(5.08,1.05),(5.08,2.9),(5.05,2.9)], sg*1.20-.006, sg*1.20+.006, I['blk']); t.box(6.36,sg*1.20-.006,1.05,6.385,sg*1.20+.006,2.0, I['blk']); t.box(5.16,sg*1.22-.012,1.72,5.36,sg*1.22+.012,1.77, I['blk'])
            t.tube([(6.42,sg*1.20,2.72),(6.62,sg*1.42,2.78),(6.62,sg*1.42,2.65)], .018, 8, I['blk']); t.box(6.56,sg*1.45-.10,2.05,6.64,sg*1.45+.10,2.65, I['blk']); [t.box(5.55,sg*1.24-.10,z,6.2,sg*1.24+.02,z+.05, I['blk']) for z in (.55,.82)]
            a0 = [(5.35+.68*math.cos(a), .54+.68*math.sin(a)) for a in np.linspace(.15, math.pi-.15, 11)]; t.ext(a0+[(5.35+.74*math.cos(a), .54+.74*math.sin(a)) for a in np.linspace(math.pi-.15, .15, 11)], sg*.90, sg*1.23, I['blk'])
        t.face([(6.775,-1.06,2.03),(6.775,1.06,2.03),(6.545,1.02,2.88),(6.545,-1.02,2.88)], None, I['dark']); t.box(6.30,-1.05,3.0,6.72,1.05,3.07, I['blk']); [t.tube([(6.82,y,2.0),(6.70,y+.35,2.5)], .010, 6, I['blk']) for y in (-.6,.15)]; [t.box(6.2,y-.05,3.08,6.3,y+.05,3.14, I['form']) for y in (-.8,-.3,.3,.8)]
        t.tube([(4.40,-.95,1.0),(4.40,-.95,3.1),(4.36,-.95,3.25),(4.22,-.95,3.32)], .07, 14, I['galv']); t.disc((4.40,-.95,1.9),(0,0,1),.12,.9,16,I['galv'])
        # 적재함
        z0, z1 = 1.22, 2.72; t.box(-2.75,-1.25,z0-.10,4.25,1.25,z0, D); [t.box(-2.75,sg*1.25-.035,z0,4.25,sg*1.25+.035,z1, D) for sg in (1,-1)]; t.box(4.18,-1.25,z0,4.25,1.25,z1+.35, D); t.ext([(4.2,z1+.28),(5.25,z1+.42),(5.25,z1+.48),(4.2,z1+.35)], -1.25, 1.25, D); t.box(-2.82,-1.25,z0,-2.75,1.25,z1-.1, D)
        for sg in (1, -1): [t.ext([(x,z0-.05),(x+.13,z0-.05),(x+.13,z1),(x,z1)], sg*1.32-.05, sg*1.32+.05, D) for x in np.arange(-2.7, 4.2, .85)]; t.box(-2.8,sg*1.30-.08,z1-.05,4.25,sg*1.30+.08,z1+.07, D)
        [t.ext([(-2.86,z),(-2.80,z),(-2.80,z+.10),(-2.86,z+.10)], -1.2, 1.2, D) for z in (1.4,1.9,2.4)]; [t.box(-2.70,sg*.85-.18,.78,-2.62,sg*.85+.18,.92, I['red']) for sg in (1,-1)]; t.box(-2.72,-1.2,.70,-2.62,1.2,.78, I['blk'])
        s.body = obj('trB', t.fine('trB', MT, .016, 2)); s.soil = h['soil']; s.heap = None; s.fill = -1; s.z0 = z0; s.set(0, 0, 0, 0, 0)
    def set(s, x, y, z, a, dist=0., pitch=0.):
        s.M = Matrix.Translation((x, y, z))@Matrix.Rotation(a, 4, 'Z')@Matrix.Rotation(-pitch, 4, 'Y'); s.body.matrix_world = s.M
        for o, wx, wy, sg in s.wheels: o.matrix_world = s.M@Matrix.Translation((wx, wy, .548))@Matrix.Rotation(0 if sg > 0 else math.pi, 4, 'Z')@Matrix.Rotation(dist/.548*sg, 4, 'Y')
        if s.heap: s.heap.matrix_world = s.M
    def level(s, k, lx=.8):
        """흙이 쌓인 정도 0..1. 떨어지는 자리부터 봉긋해진다"""
        def f(X, Y): e = np.clip((1.22-np.abs(Y))/.5, 0, 1)*np.clip(np.minimum(X+2.7, 4.15-X)/.7, 0, 1); return s.z0+.02+1.15*k+(1.15*k*np.exp(-((X-lx)/1.7)**2-(Y/.95)**2)+.28*fbm(X, Y, .9, 5, 4)*k)*e+.05*fbm(X, Y, 5, 3, 9)*k-.25*(1-e)*k
        s.heap = grid('heap', s.soil, -2.72, 4.16, -1.21, 1.21, .05, f, s.heap); s.heap.matrix_world = s.M
    def show(s, v):
        for o in [s.body, s.heap, *[w[0] for w in s.wheels]]:
            if o: o.hide_render = o.hide_viewport = not v

class Rig:
    """대구경 천공기: 마스트를 세우고 오거를 돌린다. 앞(+x)에 구멍"""
    def __init__(s, h):
        MT = mats(h); e = Excavator(h); [bpy.data.objects.remove(o) for o in e.all if o is not e.under]; s.under = e.under; b = Mesh()
        b.box(-3.0,-1.45,1.12,1.5,1.45,1.36,I['blk']); b.ext([(-3.0,1.36),(-.2,1.36),(-.2,2.75),(-2.8,2.75),(-3.0,2.55)],-1.42,1.42,I['red']); b.prism([(-3.0-.55*(1-abs(k)**4),1.42*k) for k in np.linspace(1,-1,15)],1.3,2.5,I['blk'])
        for sg in (1,-1): [b.box(x,sg*1.43-.01,1.5,x+.85,sg*1.43+.015,2.6,I['red']) for x in (-2.8,-1.9,-1.0)]; [b.box(-1.8,sg*1.45-.005,z,-1.1,sg*1.45+.012,z+.03,I['blk']) for z in np.arange(1.8,2.4,.07)]
        b.box(.1,.45,1.36,1.55,1.42,3.05,I['wht']); b.box(.9,.42,1.95,1.58,1.45,2.9,I['dark']); b.box(.3,.42,1.95,.8,1.45,2.85,I['dark']); rail(b,[(-2.8,-1.35,2.75),(-.3,-1.35,2.75),(-.3,1.35,2.75)],h=.95); b.tube([(-2.2,.6,2.7),(-2.2,.6,3.4),(-2.35,.6,3.6)],.07,12,I['gry'])
        mx = 2.7; H = 21.
        for y in (-.36,.36):                                    # 마스트
            b.box(mx-.55,y-.07,.55,mx-.40,y+.07,H,I['red']); b.box(mx-.05,y-.05,.55,mx+.05,y+.05,H,I['red'])
            for k in range(27): z = .7+k*.75; b.rod((mx-.47,y,z),(mx,y,z+.75 if k%2 else z),.035,6,I['red']); b.rod((mx-.47,y,z),(mx,y,z),.03,6,I['red'])
        [b.rod((mx-.47,-.36,z),(mx-.47,.36,z+.7),.03,6,I['red']) for z in np.arange(.8,20,.75)]; b.box(mx-.9,-.55,H,mx+1.5,.55,H+.45,I['red']); [b.disc((x,y,H+.55),(0,1,0),.42,.10,20,I['blk']) for x in (mx-.5,mx+1.1) for y in (-.2,.2)]
        for y in (-.9,.9): b.rod((-.4,y,2.6),(mx-.5,y*.5,11.5),.10,12,I['galv']); b.rod((-.4,y,2.6),(lerp(-.4,mx-.5,.55),lerp(y,y*.5,.55),lerp(2.6,11.5,.55)),.15,14,I['red'])
        for y in (-.12,.12): b.rod((-1.6,y,2.9),(mx-.5,y,H+.9),.016,6,I['cable']); b.rod((mx+1.1,y*.6,H+.5),(mx+1.1,y*.6,12.5),.016,6,I['cable'])
        b.disc((-1.6,0,2.95),(0,1,0),.36,.7,22,I['blk']); s.body = obj('rig', b.fine('rig', MT, .014, 1)); a = Mesh(); a.box(-.62,-.6,-.45,.62,.6,.5,I['yel']); [a.disc((.0,sg*.42,.85),(0,0,1),.17,.75,16,I['blk']) for sg in (1,-1)]; a.disc((0,0,-.6),(0,0,1),.46,.35,24,I['blk']); a.box(-1.55,-.34,-.4,-.6,.34,.4,I['yel']); s.head = obj('rigH', a.fine('rigH', MT, .02, 2)); k = Mesh(); k.tube([(0,0,0),(0,0,13.)],.19,20,I['galv']); [k.box(.17,-.02,z,.215,.02,z+2.6,I['galv']) for z in (0,3,6,9)]
        n = 160; W = 4.2                                        # 나선 오거
        for q in range(n):
            a0, a1 = TAU*q/20, TAU*(q+1)/20; z0, z1 = -W+W*q/n, -W+W*(q+1)/n; p = lambda r, a, z: (r*math.cos(a), r*math.sin(a), z); k.face([p(.12,a0,z0),p(.62,a0,z0),p(.62,a1,z1),p(.12,a1,z1)],None,I['gry']); k.face([p(.12,a1,z1-.04),p(.62,a1,z1-.04),p(.62,a0,z0-.04),p(.12,a0,z0-.04)],None,I['gry']); k.face([p(.62,a0,z0-.04),p(.62,a1,z1-.04),p(.62,a1,z1),p(.62,a0,z0)],None,I['gry'])
        k.tube([(0,0,-W),(0,0,0)],.13,16,I['gry']); s.auger = obj('rigA', k.fine('rigA', MT, .0)); r = random.Random(3); s.mud = rocks([(q*math.cos(a), q*math.sin(a), z+.10, r.uniform(.05,.15), i) for i in range(620) for a, q, z in [(r.random()*TAU, r.uniform(.2,.58), 0)] for z in [-W+W*((i%8)+(a/TAU))/8.]], h['soil'], 'mud'); s.all = [s.under, s.body, s.head, s.auger, s.mud]; s.mx = mx+1.1
    def set(s, x, y, z, a, dz, spin):
        B = Matrix.Translation((x,y,z))@Matrix.Rotation(a,4,'Z'); s.under.matrix_world = s.body.matrix_world = B; s.head.matrix_world = B@Matrix.Translation((s.mx,0,8.4+dz*.5)); s.auger.matrix_world = s.mud.matrix_world = B@Matrix.Translation((s.mx,0,dz))@Matrix.Rotation(spin,4,'Z')
    def show(s, v):
        for o in s.all: o.hide_render = o.hide_viewport = not v

class Boom:
    """콘크리트 타설 붐: 관절 네 개, 배관, 끝 호스"""
    def __init__(s, h, L=(9.,8.,7.5,7.)):
        MT = mats(h); s.L = L; s.seg = []
        for i, l in enumerate(L):
            w = .30-.045*i; a = Mesh(); a.ext([(-.2,-w*.8),(l*.5,-w*1.05),(l+.15,-w*.55),(l+.15,w*.55),(l*.5,w*.9),(-.2,w*.8)],-w*.62,w*.62,I['wht']); [a.disc((x,0,0),(0,1,0),w*.85,w*2.0,20,I['red']) for x in (0,l)]; a.tube([(0,w*1.1,.0),(l,w*1.1,.0)],.075,14,I['gry']); [a.disc((x,w*1.1,0),(1,0,0),.10,.10,14,I['galv']) for x in np.arange(.8,l,2.6)]; [a.box(x,-.02,-w*.7,x+.08,w*1.2,-w*.3,I['blk']) for x in np.arange(1.4,l,2.6)]; a.rod((.5,-w*.2,w*1.2),(l*.45,-w*.2,w*1.25),.075,14,I['red']); a.rod((l*.45,-w*.2,w*1.25),(l*.72,-w*.2,w*.9),.04,12,I['chrome']); s.seg.append(obj('boom', a.fine('boom', MT, .012, 1)))
        m = Mesh(); m.box(-.5,-.5,-6,.5,.5,-.6,I['wht']); m.disc((0,0,-.4),(0,0,1),.62,.5,24,I['red']); m.truss((0,0,-14),(0,0,-6),1.1,1.2,.05,I['red']); s.base = obj('boomB', m.fine('boomB', MT, .015, 1)); s.ho = obj('hoseE', bpy.data.meshes.new('hoseE')); s.h = h; s.all = [*s.seg, s.base, s.ho]
    def set(s, x, y, z, a, A, hose):
        """A: 마디별 절대 각도. hose: 호스 끝점. 끝점은 마지막 마디 끝에서 늘어진다"""
        p = V3(x,y,z); s.base.location = p; s.base.rotation_euler = (0,0,a); ca, sa = math.cos(a), math.sin(a)
        for o, l, e in zip(s.seg, s.L, A): o.matrix_world = Matrix.Translation(p)@Matrix.Rotation(a,4,'Z')@Matrix.Rotation(-e,4,'Y'); p = p+V3(l*math.cos(e)*ca, l*math.cos(e)*sa, l*math.sin(e))
        s.tip = p; hose = V3(*hose); g = Mesh(); P = [(1-t)**3*p+3*t*(1-t)**2*(p+V3(0,0,-abs(p[2]-hose[2])*.5))+3*t*t*(1-t)*(hose+V3(0,0,1.5))+t**3*hose for t in np.linspace(0,1,24)]; s.path = P; g.tube(P,.082,14,0); s.ho.data = g.fine('hoseE',[s.h['hose']],0)
    def show(s, v):
        for o in s.all: o.hide_render = o.hide_viewport = not v
