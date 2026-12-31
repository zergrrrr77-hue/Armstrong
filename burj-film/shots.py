"""근접 컷 세트와 60초 편집표. 각 세트는 본 장면(도시·하늘·건물) 안의 실제 위치에 세운다."""
import scene as S
from machines import *
from detail import *
from detail import V3, unit
from shapely.geometry import Polygon, Point

from shapely.geometry import Point, Polygon, LineString
class Set:
    t = 1.; tod = None; dof = None
    def __init__(s, f):
        s.f, s.h, s.all, s.men, s.sub = f, f.hi, [], [], []; s.B = Matrix(); s.build()
    def o(s, x): s.all.append(x); return x
    def mesh(s, g, name, bev=.012, seg=1): return s.o(obj(name, g.fine(name, mats(s.h), bev, seg)))
    def crew(s, n, seed=0): s.men += [Human(s.h, seed*50+i) for i in range(n)]; [s.o(q.o) for q in s.men[-n:]]; return s.men[-n:]
    def show(s, v):
        for o in s.all: o.hide_render = o.hide_viewport = not v
        for q in s.sub: q.show(v)
    def W(s, p): return np.array(s.B@Vector(p))
    def base(s):
        for o in s.all:
            if not o.get('free'): o.matrix_world = s.B
    def cam(s, p, q, fov=46, focus=None, f=4.):
        c = s.f.cam; p, q = s.W(p), s.W(q); c.location = p; c.rotation_euler = Vector(q-p).to_track_quat('-Z', 'Y').to_euler(); c.data.sensor_fit = 'VERTICAL'; c.data.angle = math.radians(fov); c.data.clip_start = .1
        c.data.dof.use_dof = focus is not None
        if focus is not None: c.data.dof.focus_distance = float(np.linalg.norm(s.W(focus)-p)); c.data.dof.aperture_fstop = f
def sway(t, k=1., sd=0): return V3(math.sin(t*1.3+sd)+.5*math.sin(t*2.9+sd*2), math.sin(t*1.1+1+sd)+.5*math.sin(t*2.3+sd), math.sin(t*1.7+2+sd))*.02*k   # 손에 든 듯한 미세한 흔들림
def hidefilm(f, *names):
    for n in names:
        for o in (getattr(f, n) if isinstance(getattr(f, n), (list, tuple)) else [getattr(f, n)]):
            for q in (o.values() if isinstance(o, dict) else o if isinstance(o, (list, tuple)) else [o]):
                if hasattr(q, 'hide_render'): q.hide_render = q.hide_viewport = True

# ───── 1. 굴착과 상차 ─────
class Dig(Set):
    t, tod = 1.75, .352
    K = [(-.6,(1.55,6.2,-.6,.1)),(0.,(1.50,5.0,.2,-1.0)),(.55,(1.10,6.3,3.2,-1.25)),(1.15,(.10,7.4,3.75,-1.2)),(1.5,(.03,7.7,3.7,-.4)),(1.95,(.03,7.9,3.8,.75)),(2.45,(.08,7.7,3.8,.7)),(3.12,(1.45,7.7,1.5,.45)),(3.4,(1.58,7.5,-.15,.25)),(3.95,(1.56,5.0,-.25,-.75)),(4.35,(1.5,5.2,1.6,-1.2)),(5.0,(.55,7.0,3.8,-1.2)),(5.4,(.05,7.7,3.7,-.8))]
    def build(s):
        h = s.h; s.B = Matrix.Translation((4,-6,-23.2)); s.ex = Excavator(h); s.tr = Truck(h,'wht','yel'); s.tr2 = Truck(h,'red','red'); s.sub += [s.ex, s.tr, s.tr2]
        def z(X, Y):
            b = 2.55*(1-np.vectorize(lambda q: smooth(2.7,4.2,q))(X+.9*fbm(X,Y,.35,3,2)))*(1-np.clip((np.abs(Y-2)-13)/6,0,1)); d = np.hypot(X-.4,(Y-8.6)*.9); pile = 2.3*np.exp(-(d/3.4)**2)-1.5*np.exp(-(np.hypot(X-.2,Y-6.2)/1.9)**2)
            rut = sum(-.10*np.exp(-((np.abs(Y-y0+.25*np.sin(X*.13))-1.0)/.24)**2)*(X > 4.6) for y0 in (0.,6.4)); e = np.clip((np.hypot(X,Y)-36)/9,0,1); return b+pile*(X < 6)+rut+.20*fbm(X,Y,.35,6,1)+.10*fbm(X,Y,2.2,4,7)-3.4*e
        s.z = z; s.o(grid('digG', h['soil'], -44, 44, -44, 44, .11, z)); r = random.Random(1); L = []
        while len(L) < 7500:
            x, y = r.gauss(3,11), r.gauss(1,11); k = r.random()**9*.17+.012
            if (abs(y) < 1.7 and x > 4.5 and k > .05) or (abs(x) < 3.4 and abs(y) < 2.3): continue
            L.append((x, y, 0, k, r.randrange(12)))
        L += [(r.gauss(.6,2.0), r.gauss(8.2,2.0), 0, r.random()**3*.20+.03, r.randrange(12)) for _ in range(1800)]; A = np.array(L); A[:,2] = z(A[:,0],A[:,1])+A[:,3]*.25; s.o(rocks(A, h['soil'])); s.fall = s.o(rocks([(0,0,0,.1,0)], h['soil'], 'fall')); s.inb = s.o(rocks([(-.28+r.gauss(0,.22), r.uniform(-.6,.6), -.72+r.gauss(0,.22), r.random()**2*.20+.06, i) for i in range(420)], h['soil'], 'inb')); s.inb['free'] = 1
        s.pf = Puffs(h['dust'], 60); s.o(s.pf.o); s.crew(4, 1); r = random.Random(6); s.P = [(r.random(), r.gauss(0,.42), r.gauss(0,.5), r.random()**4*.105+.012, r.randrange(12), r.gauss(0,.5), r.gauss(0,.4)) for _ in range(3200)]
    def set(s, u):
        f = s.f; hidefilm(f, 'exc', 'trk', 'men'); s.base(); sw, r, z, bk = S.keys(s.K, u); b, st = s.ex.reach(r, z); O = s.B.translation; s.ex.set(O.x, O.y, O.z+2.55, 0., sw+.02*math.sin(u*9), b, st, bk); s.inb.matrix_world = s.ex.MK
        ld = smooth(3.45,3.95,u) if u > 2.6 else 1-smooth(1.5,2.1,u); s.inb.scale = (max(.01,ld),)*3; mv = 0.; s.tr.set(O.x+9.0, O.y+.05, O.z+.10, 0., mv); s.tr.level(lerp(.50,.80,smooth(1.7,2.4,u))); s.tr2.set(O.x+20, O.y+15., O.z+.05, 2.7, 0); s.tr2.level(.1)
        m = np.array(s.B.inverted()@Vector(s.ex.mouth)); L = []; dust = []
        for q, dx, dy, k, v, vx, vy in s.P:                      # 버킷에서 쏟아지는 흙
            a = u-(1.50+q*.62)
            if 0 < a < 1.: y = 5.35-.5*9.8*(a*1.35)**2; (y > 2.7+k) and L.append((7.65+dx+vx*a*.7, .05+dy*1.2+vy*a*.5, y, k, v))
        if not L: L = [(0,0,-9,.01,0)]
        rocks(L, s.h['soil'], o=s.fall); R = random.Random(9)
        for i in range(15): a = u-1.75-R.random()*.8; q = (R.gauss(8.2,.9), R.gauss(0,.9), 3.0); (0 < a < 2.6) and dust.append((q[0]+a*.9, q[1]-a*.5, q[2]+a*.75, .7+a*1.1, .20*smooth(0,.3,a)*(1-a/2.6), R.random()))
        for i in range(9): a = (u*.35+R.random()) % 1; dust.append((R.uniform(-5,3)+a*2, R.uniform(3,8), 2.6+a*1.3, 1.+a*1.6, .12*math.sin(math.pi*a), R.random()))
        s.f.sc.view_layers[0].update(); c = V3(24.5-.42*u, -6.2+.25*u, 2.35+.42*u)+sway(u); s.pf.set(dust, c); H = s.men; g = lambda x, y: float(s.z(np.array([[x]]), np.array([[y]]))[0,0])
        x, y = 13.2, -3.9; H[0].pose(x, y, g(x,y), 2.9, hl=(.34,.34+.05*math.sin(u*5),1.42+.10*math.sin(u*5)), hr=(.10,-.28,.90), look=-.25); walk(H[1], 17.8-u*.95, 3.9, g(17.8-u*.95,3.9), math.pi, u*1.5); x, y = 13.6, 4.4; H[2].pose(x, y, g(x,y), -2.4, hl=(.28,.10,1.12), hr=(.30,-.08,1.10), look=.25); walk(H[3], 3.0+u*.8, -8.6, g(3.0+u*.8,-8.6), 0., u*1.4+.3)
        s.cam(c, (4.2,.25,4.1), 44, (9.5,0,3.), 2.0)

# ───── 2. 말뚝: 철근망을 구멍에 내린다 ─────
class Pile(Set):
    t, tod = 3.05, .655
    def build(s):
        h = s.h; s.B = Matrix.Translation((-6,4,-23.75)); s.rig = Rig(h); s.sub.append(s.rig)
        s.z = lambda X, Y: .26*fbm(X,Y,.30,6,3)+.10*fbm(X,Y,2.,4,8)-.13*np.exp(-((np.abs(np.hypot(X-20,Y+9)-24)-1.4)/.28)**2)-3.*np.clip((np.hypot(X,Y)-33)/8,0,1)-.25*np.exp(-(np.hypot(X,Y)/2.2)**4)
        s.g = lambda x, y: float(s.z(np.array([[x]]), np.array([[y]]))[0,0]); s.o(grid('pileG', h['soil'], -42, 42, -42, 42, .12, s.z))
        r = random.Random(2); L = [(x, y, .05+k*.2, k, r.randrange(12)) for _ in range(4200) for x, y, k in [(r.gauss(0,12), r.gauss(0,12), r.random()**9*.13+.011)] if math.hypot(x,y) > 1.3]; L += [(x, y, max(0, 1.1*math.exp(-((x+11)**2+(y-5.6)**2)/4.5))+.05, r.random()**3*.16+.03, r.randrange(12)) for _ in range(2600) for x, y in [(r.gauss(-11,1.6), r.gauss(5.6,1.6))]]; A = np.array(L); A[:,2] += s.z(A[:,0], A[:,1])-.05+A[:,3]*.05; s.o(rocks(A, h['soil']))
        g = Mesh()                                              # 강제 케이싱
        def ring(x, y, z0, z1, R=.86):
            g.tube([(x,y,z0),(x,y,z1)], R, 48, IX['gry'], caps=False); g.tube([(x,y,z1),(x,y,z0)], R-.03, 48, IX['blk'], caps=False); [g.tube([(x+(R+.02)*math.cos(TAU*k/48), y+(R+.02)*math.sin(TAU*k/48), z) for k in range(49)], .035, 8, IX['gry']) for z in (z1-.03, z0+.55)]
        ring(0,0,-2,.92); ring(-9.3,4.,-2,.55)
        done = [(-4.6,-3.6),(4.9,5.4),(-5.2,9.6),(9.6,1.2),(1.0,-8.5),(-12,-5),(6.5,-6.2),(-14.5,11.5),(1.2,13.2)]
        for x, y in done:                                       # 먼저 끝난 말뚝: 콘크리트 머리와 남은 철근
            g.tube([(x,y,-1),(x,y,.38)], .75, 40, IX['conc']); [g.tube([(x+.62*math.cos(a), y+.62*math.sin(a), .3), (x+.62*math.cos(a), y+.62*math.sin(a), 1.7+.06*r.random())], .021, 8, IX['rebar']) for a in np.linspace(0,TAU,21)[:-1]]; [g.tube([(x+.645*math.cos(TAU*k/28), y+.645*math.sin(TAU*k/28), z) for k in range(29)], .010, 6, IX['rebar']) for z in (.6,.9,1.2)]
        zb = max(s.g(4.4, y) for y in np.linspace(-13,-2,40))+.02
        for j in range(3): [g.tube([(4.+i*.09, -13, zb+j*.08), (4.+i*.09, -2., zb+j*.08)], .018, 7, IX['rebar']) for i in range(9)]
        for x, y in ((7.6,-2.6),(8.4,-2.9)): g.box(-.6,-.4,.0,.6,.4,.12, IX['wood'], at=(x,y,s.g(x,y)))
        s.zr = max(s.g(-13.1+dx, 4+dy) for dx in np.linspace(-2.2,2.2,12) for dy in (-1.6,-1.3,1.3,1.6))-.04; s.mesh(g, 'pileM', .006); c = Mesh(); H = 15.; s.H = H   # 철근망
        for k in range(22): a = TAU*k/22; c.tube([(.655*math.cos(a), .655*math.sin(a), z) for z in (0, H)], .020, 8, IX['rebar'])
        n = int(H/.16*22); c.tube([(.685*math.cos(TAU*i/22), .685*math.sin(TAU*i/22), .15+(H-.5)*i/n) for i in range(n)], .0095, 6, IX['rebar']); [c.tube([(.625*math.cos(TAU*k/32), .625*math.sin(TAU*k/32), z) for k in range(33)], .024, 8, IX['rebar']) for z in np.arange(.4,H,2.)]
        for z in np.arange(1.,H,2.): [c.disc((.74*math.cos(a), .74*math.sin(a), z), (math.sin(a),-math.cos(a),0), .085, .05, 16, IX['conc']) for a in (0,2.1,4.2)]
        for k in range(4): a = TAU*k/4+.3; c.tube([(.64*math.cos(a), .64*math.sin(a), H-.3), (0,0,H+2.6)], .013, 8, IX['cable'])
        c.box(-.14,-.10,H+2.5,.14,.10,H+3.2, IX['yel']); c.tube([(0,0,H+3.1),(0,0,H+60)], .017, 8, IX['cable']); s.cage = s.o(obj('cageH', c.fine('cageH', mats(h), 0))); s.cage['free'] = 1; s.crew(8, 2); s.pf = Puffs(h['dust'], 20); s.o(s.pf.o); s.drip = s.o(rocks([(0,0,0,.1,0)], h['soil'], 'drip'))
    def set(s, u):
        f = s.f; hidefilm(f, 'exc', 'men', 'rig'); O = s.B.translation; s.base(); G = s.g
        for o, p in f.piles:
            if math.hypot(p[0]-O.x, p[1]-O.y) < 24: o.hide_render = o.hide_viewport = True
        z = 1.5-1.02*u; sw = .035*math.sin(u*1.9); s.cage.matrix_world = s.B@Matrix.Translation((sw, .025*math.cos(u*1.6), z))@Matrix.Rotation(.10*math.sin(u*.8), 4, 'Z'); s.rig.set(O.x-13.1, O.y+4., O.z+s.zr, 0., 4.6+1.1*math.sin(u*.9-.4), u*7.); H = s.men
        for i, (a, d) in enumerate(((2.55,1.30),(-2.2,1.30),(.95,1.32),(-.75,1.34))):      # 네 사람이 둘러서서 철근망을 잡아 준다
            x, y = d*math.cos(a), d*math.sin(a); q = .5*(1+math.sin(u*2.6+i*1.7)); H[i].pose(x, y, G(x,y), a+math.pi+.1*math.sin(u+i), hip=.91, lean=.16+.05*q, hl=(.56,.20,1.24+.16*q), hr=(.55,-.18,1.40-.18*q), look=-.12+.2*q, fl=(.16,.15), fr=(-.14,-.15))
        H[4].pose(1.2, -3.9, G(1.2,-3.9), 1.9, hl=(.30,.30,1.55+.12*math.sin(u*4)), hr=(.25,-.30,1.62+.12*math.sin(u*4)), look=-.55); H[5].pose(-6.9, 2.2, G(-6.9,2.2), 2.6, hip=.90, hl=(.2,.3,1.0), hr=(.3,-.2,1.1)); walk(H[6], -4.2+u*.7, 7.2-u*.3, G(-4.2+u*.7,7.2-u*.3), -.4, u*1.4); H[7].pose(-3.6, -4.4, G(-3.6,-4.4), .5, hip=.60, lean=.7, hl=(.5,.12,.55), hr=(.52,-.1,.72+.05*math.sin(u*9)), fl=(.2,.2), fr=(-.15,-.2))
        R = random.Random(4); L = [(-9.4+R.gauss(0,.5), 4+R.gauss(0,.5), 4.4-((u*2.4+R.random()) % 1)**2*4.6, R.uniform(.02,.09), i) for i in range(90)]; rocks(L, s.h['soil'], o=s.drip)
        c = V3(8.6-.30*u, -3.9-.45*u, 1.35+.25*u)+sway(u); s.pf.set([(-9.3+R.gauss(0,1.2), 4+R.gauss(0,1), .8+R.random()*1.6, 1.3+R.random(), .20, R.random()) for _ in range(14)], c); s.cam(c, (-.7,.35,lerp(3.55,2.9,u/5)), 50, (0,0,1.6), 2.8)

# ───── 3. 기초판: 철근 결속과 콘크리트 타설 ─────
def grip(m, x, y, a, T, sd=0., w=0.):
    """세트 좌표의 물체 지점 T를 작업자 m의 손 목표로 바꾼다. sd*w: 물체 반지름만큼 옆으로"""
    d = V3(*T)-V3(x, y, 0); ca, sa = math.cos(a), math.sin(a); return V3(d[0]*ca+d[1]*sa, -d[0]*sa+d[1]*ca+sd*w, d[2])/m.k
class Raft(Set):
    t, tod = 4.42, .425
    def build(s):
        h = s.h; s.B = Matrix.Translation((0,6,-20.35))@Matrix.Rotation(math.radians(100),4,'Z'); r = random.Random(5); g = Mesh(); X0, X1, Y = -20, 27, 12.; P = .20
        for z, off in ((0,0),(-.045,1),(-.42,0),(-.465,1),(-2.6,0),(-2.65,1)):       # 위 철근망 두 겹 + 아래 두 겹
            st = P if z > -.1 else P*2
            if off: [g.tube([(x+r.gauss(0,.006), -Y-r.random()*.5, z+r.gauss(0,.004)), (x+r.gauss(0,.006), 0, z), (x+r.gauss(0,.006), Y+r.random()*.5, z)], .0195, 7, IX['rebar']) for x in np.arange(X0,X1,st)]
            else: [g.tube([(X0-r.random()*.5, y+r.gauss(0,.006), z+r.gauss(0,.004)), (3, y+r.gauss(0,.006), z), (X1+r.random()*.5, y+r.gauss(0,.006), z)], .0195, 7, IX['rebar']) for y in np.arange(-Y,Y,st)]
        for x in np.arange(X0+.5,X1,1.6): [g.tube([(x,y-.25,-3.3),(x,y,-.07),(x,y+.7,-.07),(x,y+.95,-3.3)], .018, 6, IX['rebar']) for y in np.arange(-Y+.5,Y,1.6)]
        for x in np.arange(6.5,X1,5.2):                          # 기둥 자리에 솟은 철근
            for y in (-4.6,4.6): [g.tube([(x+dx,y+dy,-1),(x+dx+r.gauss(0,.01),y+dy+r.gauss(0,.01),2.9+r.choice((0,.7)))], .021, 8, IX['rebar']) for dx, dy in [(q,e) for q in np.linspace(-.42,.42,5) for e in (-.42,.42)]+[(e,q) for q in np.linspace(-.2,.2,3) for e in (-.42,.42)]]; [g.tube([(x+a,y+b,z) for a, b in ((-.45,-.45),(.45,-.45),(.45,.45),(-.45,.45),(-.45,-.45))], .010, 6, IX['rebar']) for z in np.arange(.3,2.3,.24)]
        for y in (-Y-.55, Y+.55):                               # 옆 거푸집과 난간
            sg = math.copysign(1,y); [g.box(x,-.03,-3.6,x+2.42,.03,.28, IX['form'], at=(0,y,0)) for x in np.arange(X0,X1,2.5)]; [g.box(x-.05,.03 if sg > 0 else -.15,-3.6,x+.05,.15 if sg > 0 else -.03,.28, IX['gry'], at=(0,y,0)) for x in np.arange(X0,X1,.62)]; [g.box(X0,.15 if sg > 0 else -.27,z,X1,.27 if sg > 0 else -.15,z+.14, IX['gry'], at=(0,y,0)) for z in (-.2,-1.4,-2.6)]; rail(g, [(X0,y+sg*.2,.28),(X1,y+sg*.2,.28)], h=1.0, m=IX['red'])
        for x, y in ((6.3,-.1),(3.6,-1.2),(12.,3.2)): g.box(-1.25,-.25,.03,1.25,.25,.07, IX['ply'], at=(x,y,0), rot=r.uniform(-.5,.5))     # 발판
        for i in range(26): g.tube([(9.6+.045*(i%9)+r.gauss(0,.01), -9.8, .05+.04*(i//9)), (10.1+.045*(i%9), -3.9, .05+.04*(i//9))], .0195, 7, IX['rebar'])
        s.mesh(g, 'raftM', .006); s.pit = s.o(grid('raftP', h['soil'], -40, 40, -40, 40, .5, lambda X, Y: -3.75+.2*fbm(X,Y,.3,5,3)-3*np.clip((np.hypot(X,Y)-32)/7,0,1))); s.boom = Boom(h); s.sub.append(s.boom); s.crew(12, 3); s.co = None; s.st = s.o(obj('stream', bpy.data.meshes.new('stream'))); s.vib = s.o(obj('vib', bpy.data.meshes.new('vib'))); s.sp = s.o(rocks([(0,0,0,.1,0)], h['wet'], 'splash'))
    def set(s, u):
        f = s.f; hidefilm(f, 'men', 'rig', 'cage', 'raft', 'piles', 'exc'); h = s.h; fr = -1.2+.62*u; hx, hy = fr-.35+.25*math.sin(u*1.1), 1.0+2.4*math.sin(u*.85-.8)
        def z(X, Y): e = fr+.9*fbm(X*0+3,Y,.22,3,5)*2+.35*fbm(X,Y,.9,3,2); d = X-e; q = np.where(d < 0, .085, .085-.42*d-.10*d*d); mound = .20*np.exp(-(np.hypot(X-hx,Y-hy)/.75)**2); tex = .055*fbm(X-u*.10,Y,1.7,5,3)*np.clip(1.6+d*.18,.25,1.4); return np.maximum(q+mound+tex, -3.7)
        s.co = grid('wet', h['wet'], -20.4, 9.6, -12.5, 12.5, .085, z, s.co)
        if s.co not in s.all: s.o(s.co)
        s.base(); O = s.B; hp = V3(hx, hy, .95+.05*math.sin(u*7)); s.boom.set(*O@Vector((-17.,-19.,8.)), math.radians(100)+.93, (1.25,.42,-.18,-.62), O@Vector(hp)); tip = s.boom.tip; G = Mesh(); R = random.Random(int(u*24)); P = [hp+V3(.05*k/9, 0, -.95*k/9*1.0+.02) for k in range(10)]; G.tube(P, [.078+.018*R.random()+.008*k for k in range(10)], 14, 0); s.st.data = G.fine('stream', [h['wet']], 0)
        rocks([(hx+q*math.cos(a)*b, hy+q*math.sin(a)*b, .12+max(0,.55*b-1.3*b*b)*2.2, R.uniform(.010,.034), i) for i in range(110) for a, q, b in [(R.random()*TAU, R.uniform(.25,.95), R.random())]], h['wet'], o=s.sp); H = s.men; gz = .05
        Q = [np.array(O.inverted()@Vector(q)) for q in s.boom.path][::-1]
        def at(zz): return V3(*[np.interp(zz, [q[2] for q in Q[:8]], [q[c] for q in Q[:8]]) for c in range(3)])       # 호스의 높이 zz 지점
        for m, dx, dy, z1, z2, lk in ((H[0],-.50,.25,1.22,1.05,.3), (H[1],-.45,-.62,1.50,1.32,.2)):       # 두 사람이 호스를 붙든다
            a = math.atan2(-dy, -dx); m.pose(hx+dx, hy+dy, .0, a, hip=.87, lean=.16, hl=grip(m,hx+dx,hy+dy,a,at(z1),1,.095), hr=grip(m,hx+dx,hy+dy,a,at(z2),-1,.095), fl=(.12,.20), fr=(-.22,-.18), look=lk)
        V = Mesh()                                              # 진동기 두 대
        for i, (x, y, a) in enumerate(((fr-1.6, -3.6, .3), (fr-1.2, 5.3, -.5))):
            q = .5+.5*math.sin(u*3.1+i*2); hh = V3(x+.55*math.cos(a), y+.55*math.sin(a), .95+.25*q); H[2+i].pose(x, y, .0, a, hip=.84, lean=.32, hl=grip(H[2+i],x,y,a,hh+V3(0,0,.02),1,.025), hr=grip(H[2+i],x,y,a,hh+V3(.03*math.cos(a),.03*math.sin(a),-.25),-1,.025), look=.35, fl=(.22,.17), fr=(-.2,-.17)); V.tube([hh+V3(.12*math.cos(a),.12*math.sin(a),-1.25), hh+V3(.06*math.cos(a),.06*math.sin(a),-.5), hh, hh+V3(-.4*math.cos(a),-.4*math.sin(a),.25), (x-1.3*math.cos(a), y-1.3*math.sin(a)+.3, .5), (x-2.6, y+.6, .16), (x-6, y+1.4*(1-2*i), .14)], [.034,.030,.022,.020,.020,.020,.020], 10, 0)
        for i, (x, y) in enumerate(((fr-3.6,-6.8),(fr-4.6,.6),(fr-3.9,7.6))):       # 고르기
            q = math.sin(u*3.4+i*1.9); a = math.pi*.03; ha, hb = V3(x+.25+.18*q, y-.12, 1.2), V3(x+1.75+.22*q, y+.06, .12); H[4+i].pose(x, y, .0, a, hip=.85, lean=.35, twist=.12*q, hl=grip(H[4+i],x,y,a,lerp(ha,hb,.24)), hr=grip(H[4+i],x,y,a,lerp(ha,hb,.04)), look=.25, fl=(.24,.17), fr=(-.22,-.17)); V.tube([ha, hb], .017, 8, 1); V.box(-.05,-.55,.05,.02,.55,.17, 1, at=(x+1.76+.22*q, y+.06, 0))
        s.vib.data = V.fine('vib', [h['hose'], h['alu']], 0)
        for i, (x, y, a) in enumerate(((6.1,-1.75,2.7),(4.3,1.0,-2.8),(3.6,-2.9,3.0),(5.3,2.7,-2.9),(3.4,4.4,2.6))):   # 철근 결속공
            q = u*5.2+i*1.3; k = .5+.5*math.sin(q); mv = .12*math.floor(u*1.1+i*.37); H[7+i].pose(x-mv, y, gz, a, hip=.40+.02*k, lean=.86, hl=(.60,.09+.03*math.sin(q*2),.13+.05*k), hr=(.60,-.05-.03*math.cos(q*2),.15+.08*(1-k)), fl=(.22,.21), fr=(-.12,-.22), look=.28)
        c = V3(9.6-.30*u, -3.3+.34*u, 3.05+.10*u)+sway(u); s.cam(c, (-1.4+.35*u,.9,.75), 50, (.5,.7,.8), 3.2)

# ───── 4. 고층 작업층: 배근, 갱폼, 자재 ─────
def winglocal(F):
    """날개 0의 평면을 x가 바깥을 향하는 좌표로"""
    rs = tuple(S.wing_r(w, F) for w in range(3)); return rs, [(y, -x) for x, y in S.outline(rs)]
def formwall(g, x0, x1, y, sg, z0=.05, H=3.9, ax=0):
    """갱폼 한 면: 거푸집 패널, 띠장, 타이볼트. sg: 바깥 방향. ax=1이면 y방향 벽"""
    q = Mesh(); L = x1-x0; n = max(1, round(L/2.4)); w = L/n
    for k in range(n):
        a = k*w; q.box(a+.012, 0, z0, a+w-.012, .06, z0+H, IX['form']); [q.box(a+w*(j+.5)/5-.035, .06, z0+.05, a+w*(j+.5)/5+.035, .22, z0+H-.05, IX['wood']) for j in range(5)]
        for z in (.45, 1.65, 2.95): [q.box(a+.04, .22+.0, z0+z+e, a+w-.04, .32, z0+z+e+.055, IX['red']) for e in (0,.10)]; [(q.rod((a+w*j, .1, z0+z+.078), (a+w*j, .50, z0+z+.078), .012, 6, IX['galv']), q.disc((a+w*j, .37, z0+z+.078), (0,1,0), .062, .03, 8, IX['galv'])) for j in (.22,.78)]
        q.rod((a+w*.5, .34, z0+2.6), (a+w*.5, 1.75, .06), .034, 10, IX['galv']); q.rod((a+w*.5, .9, z0+1.62), (a+w*.5, 1.45, z0+.62), .046, 10, IX['red']); q.box(a+w*.5-.09, 1.62, .0, a+w*.5+.09, 1.88, .035, IX['galv'])
        q.box(a+.02, .30, z0+H-.35, a+w-.02, 1.25, z0+H-.30, IX['ply']); [q.beam((a+e, .3, z0+H-.40), (a+e, 1.25, z0+H-.40), .035, IX['gry']) or q.beam((a+e, .3, z0+H-1.2), (a+e, 1.2, z0+H-.42), .03, IX['gry']) for e in (.15, w-.15)]
    rl = Mesh(); rail(rl, [(0,1.22,z0+H-.30),(L,1.22,z0+H-.30)])
    def put(mm):
        i = len(g.v)
        for px, py, pz in mm.v: g.v.append((x0+px, y+sg*py, pz) if not ax else (y+sg*py, x0+px, pz))
        flip = (sg < 0) != bool(ax); acc = 0
        for f in mm.f: k = tuple(v+i for v in f); u = mm.uv[acc:acc+len(f)]; acc += len(f); g.f.append(k[::-1] if flip else k); g.uv += u[::-1] if flip else u
        g.m += mm.m; g.c += mm.c
    put(q); put(rl)
class Deck(Set):
    F, tod = 26, .365
    @property
    def t(s): return s.t_
    def build(s):
        h, F = s.h, s.F; s.B = Matrix.Translation((0,0,F*S.FH+.45))@Matrix.Rotation(math.pi/2,4,'Z'); lo, hi = 5.8, 20.; 
        for _ in range(50): s.t_ = (lo+hi)/2; lo, hi = (s.t_, hi) if S.floors(s.t_) < F+.02 else (lo, s.t_)
        rs, P = winglocal(F); s.R = R = min(rs); pol = Polygon(P); r = random.Random(F); G = Mesh(); SC = Mesh(); SC.prism([(x,y) for x, y in P], -.30, -.02, IX['conc']); wp = Polygon([(y,-x) for x, y in S.outline((R,)*3)]); g = Mesh()
        s.ply = Mesh(); s.ply.cap([(x,y) for x, y in pol.buffer(-.1).exterior.coords[:-1]], .0, IX['ply']); inn = wp.buffer(-.45); mat = lambda x, y: inn.contains(Point(x, y)) and x > 9
        X0 = R-31
        for x in np.arange(X0, R, .2):                           # 슬래브 배근(양방향)
            ys = [y for y in np.arange(-11,11.01,.5) if mat(x, y) and abs(y) > 2.6]
            for A in ([y for y in ys if y > 0], [y for y in ys if y < 0]):
                if len(A) > 1: g.tube([(x+r.gauss(0,.008), A[0]-.2*r.random(), .085), (x+r.gauss(0,.008), (A[0]+A[-1])/2, .08), (x+r.gauss(0,.008), A[-1]+.2*r.random(), .085)], .0085, 6, IX['rebar'])
        for y in [q for q in np.arange(-10.8,10.9,.2) if abs(q) > 2.5]:
            xs = [x for x in np.arange(X0, R, .5) if mat(x, y)]
            if len(xs) > 2: g.tube([(xs[0], y, .10), (lerp(xs[0],xs[-1],.5), y+r.gauss(0,.01), .097), (xs[-1]+.2*r.random(), y, .10)], .0085, 6, IX['rebar'])
        per = wp.buffer(-1.5); L = per.exterior.length; n = int(L/6.2); s.cols = []
        for k in range(n):                                       # 외곽 기둥: 솟은 철근, 일부는 거푸집을 씌움
            q = per.exterior.interpolate(k*L/n); x, y = q.x, q.y
            if x < 14 or abs(y) > 11.5 or abs(y) < 3 and x < R-6: continue
            kind = r.random(); s.cols.append((x,y,kind)); hh = 2.9 if kind > .4 else 4.5
            for a, b in [(e,f_) for e in np.linspace(-.36,.36,4) for f_ in (-.36,.36)]+[(f_,e) for e in (-.12,.12) for f_ in (-.36,.36)]: g.tube([(x+a,y+b,-.1),(x+a+r.gauss(0,.012),y+b+r.gauss(0,.012),hh+r.choice((0,.6)))], .016, 7, IX['rebar'])
            for z in np.arange(.15, hh-.5, .17): g.tube([(x+a,y+b,z) for a, b in ((-.385,-.385),(.385,-.385),(.385,.385),(-.385,.385),(-.385,-.385))], .007, 5, IX['rebar'])
            if kind < .4:
                for a in range(4): c = Mesh(); c.box(-.47,.43,.0,.47,.49,3.2,IX['form']); [c.box(-.56,.49,z,.56,.58,z+.09,IX['gry']) for z in (.3,1.,1.8,2.7)]; c.rod((0,.55,2.2),(0,1.9,.05),.03,10,IX['galv']); c.box(-.08,1.8,.0,.08,2.,.03,IX['galv']); g.add(c, x, y, 0, a*math.pi/2)
        for x0 in np.arange(10, R-10, 9.):                       # 복도 벽과 직교 벽의 갱폼
            x1 = min(x0+8.6, R-9); 
            for sg in (1,-1): g.box(x0,sg*1.9-.3,-.1,x1,sg*1.9+.3,3.7,IX['conc']); formwall(g, x0, x1, sg*2.2, sg)
            for sg in (1,-1):
                for x in np.arange(x0,x1,.2): [g.tube([(x+r.gauss(0,.01), sg*1.9+e, 3.5), (x+r.gauss(0,.02), sg*1.9+e, 5.2+r.choice((0,.5)))], .011, 6, IX['rebar']) for e in (-.2,.2)]
                [g.tube([(x0,sg*1.9+e,z),(x1,sg*1.9+e,z)], .008, 6, IX['rebar']) for z in (3.95,4.2,4.45,4.7) for e in (-.2,.2)]
        for x in (18.6, 27.6):
            if x > R-16: continue
            for sg in (1,-1): y0, y1 = sorted((sg*3.7, sg*9.6)); g.box(x-.25,y0,-.1,x+.25,y1,3.7,IX['conc']); formwall(g, y0, y1, x+.25, 1, ax=1); [g.tube([(x+e, y, 3.5), (x+e+r.gauss(0,.02), y, 5.+r.choice((0,.5)))], .011, 6, IX['rebar']) for y in np.arange(y0,y1,.2) for e in (-.17,.17)]
        wing, g = g, G; hxg = [(8.6*math.cos(TAU*i/6), 8.6*math.sin(TAU*i/6)) for i in range(6)]; g.prism(hxg, -.1, 7.2, IX['conc'])       # 중앙 코어: 한 층 앞서 오른다
        for i in range(6):
            a, b = V3(*hxg[i],0), V3(*hxg[(i+1)%6],0); L = np.linalg.norm(b-a); c = Mesh(); formwall(c, 0, L, 0, 1, 3.4, 4.2); an = math.atan2(b[1]-a[1], b[0]-a[0]); cr, sr = math.cos(an), math.sin(an); j = len(g.v); g.v += [(a[0]+x*cr+y*sr, a[1]+x*sr-y*cr, z) for x, y, z in c.v]; g.f += [tuple(k+j for k in f_)[::-1] for f_ in c.f]; g.m += c.m; g.c += c.c; acc = 0
            for f_ in c.f: g.uv += c.uv[acc:acc+len(f_)][::-1]; acc += len(f_)
        o = list(pol.buffer(.75).simplify(.05).exterior.coords)  # 낙하물 방지 안전 스크린
        for a, b in zip(o, o[1:]):
            L = math.dist(a, b); n = max(1, round(L/1.5)); ux, uy = (b[0]-a[0])/L, (b[1]-a[1])/L; an = math.atan2(uy, ux)
            if (a[0]+b[0])/2 < 9: continue
            for k in range(n):
                w = L/n; c = Mesh(); top = 1.55; c.box(.02,-.02,-4.6,w-.02,.02,top,IX['yel']); [c.box(.02,-.05,z,w-.02,.05,z+.06,IX['gry']) for z in (-4.6,-3.4,-2.2,-1.,.2,top-.06)]; c.box(-.04,-.07,-4.8,.04,.07,top+.25,IX['gry']); [c.box(.12+.17*i,-.025,z+.12,.20+.17*i,.025,z+1.02,IX['blk']) for z in (.25,) for i in range(int((w-.2)/.17))]; SC.add(c, a[0]+ux*w*k, a[1]+uy*w*k, 0, an)
        # 흩어진 자재
        G, g = g, wing
        for i in range(9):
            x, y = r.uniform(12,R-8), r.choice((-1,1))*r.uniform(4.5,8.5); c = Mesh(); k = i % 4
            if k == 0: [c.tube([(-3+r.uniform(-.1,.1), -.3+.045*(j%12), .15+.035*(j//12)), (3+r.uniform(-.1,.1), -.3+.045*(j%12), .15+.035*(j//12))], .014, 6, IX['rebar']) for j in range(48)]
            elif k == 1: [c.box(-1.4,-.5+.21*(j%5),.12+.09*(j//5),1.4,-.32+.21*(j%5),.20+.09*(j//5),IX['form']) for j in range(20)]
            elif k == 2: [c.box(-1.25+r.uniform(-.03,.03),-.62,.12+.022*j,1.25,.62,.138+.022*j,IX['ply']) for j in range(16)]
            else: c.box(-.7,-.4,.1,.7,.4,.75,IX['blu']); c.box(-.75,-.45,.72,.75,.45,.80,IX['blu']); [c.tube([(1.1+.3*j,0,.08),(1.1+.3*j,0,1.2),(1.1+.3*j,0,1.35)],[.12,.12,.04],14,IX['red' if j else 'grn']) for j in range(2)]
            g.add(c, x, y, 0, r.choice((0,.1,1.57,1.5)))
        for x, y in ((R-12,-8.5),(14,8.8),(R-24,8.8)):           # 이동식 조명
            g.rod((x,y,.05),(x,y,4.6),.035,8,IX['yel']); [g.rod((x,y,1.2),(x+.8*math.cos(a),y+.8*math.sin(a),.05),.025,8,IX['yel']) for a in (0,2.1,4.2)]; [g.box(-.3,-.06,e,.3,.06,e+.32,IX['flood'],at=(x,y,4.2),rot=.6) for e in (0,.4)]
        for e in range(30): G.tube([(-7+.5*e,-6,7.2),(-7+.5*e,-6,8.6)],.012,6,IX['rebar']) if e < 28 and abs(-7+.5*e) < 4.2 else None
        for i in range(5): a = i*1.25; c = Mesh(); c.box(-1.1,-.5,0,1.1,.5,.9+.2*(i%3),IX[('blu','form','wht','red','ply')[i]]); G.add(c,5.2*math.cos(a),5.2*math.sin(a),7.2,a)
        rail(G, [(8.4*math.cos(TAU*i/6),8.4*math.sin(TAU*i/6),7.2) for i in range(7)]); s.boom = Boom(h,(11.,10.,9.,8.)); s.sub.append(s.boom)
        s.mesh(G, 'deckC', .006); s.mesh(SC, 'deckP', .006); wm = wing.fine('deckW', mats(h), .006, 1); s.wing = [s.o(obj('deckW', wm)) for _ in range(3)]; [w.__setitem__('free', 1) for w in s.wing]; s.o(obj('ply', s.ply.fine('ply', mats(h), 0))); s.crew(16, 4+F)
        c = Mesh(); q = random.Random(8); [c.tube([(R-30.3+q.uniform(-.12,.12), 5.40+a, 1.575+b-.05), (R-28.6, 5.40+a, 1.575+b), (R-26., 5.40+a, 1.575+b), (R-24.3+q.uniform(-.12,.12), 5.40+a, 1.575+b-.05)], .0125, 7, IX['rebar']) for a, b in [(.026*(k%4)-.04+.013*(k//4%2), .023*(k//4)-.02) for k in range(11)]]
        s.carry = s.o(obj('carry', c.fine('carry', mats(h), 0))); s.carry['free'] = 1; s.extra()
    def extra(s):
        c = Mesh(); c2 = c                                       # 크레인이 내려놓는 기둥 철근망
        for a, b in [(e,f_) for e in np.linspace(-.36,.36,4) for f_ in (-.36,.36)]+[(f_,e) for e in (-.12,.12) for f_ in (-.36,.36)]: c.tube([(a,b,0),(a,b,4.4)], .016, 7, IX['rebar'])
        for z in np.arange(.15,4.3,.16): c.tube([(a,b,z) for a, b in ((-.385,-.385),(.385,-.385),(.385,.385),(-.385,.385),(-.385,-.385))], .007, 5, IX['rebar'])
        [c.tube([(a*.36,b*.36,4.2),(0,0,6.2)], .010, 6, IX['cable']) for a in (-1,1) for b in (-1,1)]; hook(c, 6.2); c.tube([(-.10,0,7.5),(-.10,0,90)], .014, 6, IX['cable']); c.tube([(.10,0,7.5),(.10,0,90)], .014, 6, IX['cable']); s.lift = s.o(obj('lift', c.fine('lift', mats(s.h), 0))); s.lift['free'] = 1
    def people(s, u, lx=None, ly=None):
        H, R = s.men, s.R; i = 0; top = 3.67; s.carry.matrix_world = s.B@Matrix.Translation((u*.95,0,0))
        for (x, y, a) in ((R-15.8,4.9,2.5),(R-17.8,-6.6,2.9),(R-18.,4.4,-2.6),(R-24,7.2,3.),(R-14.2,3.6,-2.9)):      # 결속공
            q = u*5+i*1.7; k = .5+.5*math.sin(q); H[i].pose(x-.12*math.floor(u*1.1+i*.3), y, .10, a, hip=.40+.02*k, lean=.86, hl=(.60,.09+.03*math.sin(q*2),.13+.05*k), hr=(.60,-.05-.03*math.cos(q*2),.15+.08*(1-k)), fl=(.22,.21), fr=(-.12,-.22), look=.28); i += 1
        for j, (x0, y, d) in enumerate(((R-26,5.6,1),(R-28.6,5.6,1))):                                              # 둘이 철근을 어깨에 메고 걷는다
            walk(H[i], x0+u*.95, y, .10, 0., u*1.55+j*.1, hr=(.20,-.215/H[i].k,1.465/H[i].k), twist=0., lean=.05); i += 1
        for j, (x, sg) in enumerate(((13.5,1),(20.4,1),(24.6,1),(16.2,-1))):                                         # 갱폼 발판 위
            q = math.sin(u*4+j*2); H[i].pose(x, sg*2.95, top, -sg*math.pi/2+.2*j, hip=.90, lean=.18, hl=(.45,.12,1.15+.12*q), hr=(.45,-.12,1.1-.12*q), look=.1); i += 1
        for j, (x, y, a) in enumerate(((R-14.2,8.9,2.8),(15.,-6.2,-.4),(R-26,-4.4,.3))): q = math.sin(u*3+j); H[i].pose(x, y, .10, a, hl=(.3,.28,1.45+.15*q) if j == 0 else (.42,.12,1.1+.1*q), hr=(.12,-.3,.9) if j == 0 else (.42,-.12,1.1-.1*q), look=-.25 if j == 0 else .2); i += 1
        if lx is not None:
            for a in (2.4,-.9): q = math.sin(u*2+a); H[i].pose(lx+.95*math.cos(a), ly+.95*math.sin(a), .10, a+math.pi, lean=.14, hl=(.42,.16,1.35+.08*q), hr=(.42,-.16,1.15-.08*q), look=-.2); i += 1
        while i < len(H): H[i].show(False); i += 1
    def clear(s, up=9):
        f, F = s.f, s.F; hidefilm(f, 'scr', 'men')
        for L in (f.st[F:], f.co[F:], f.junk[F-1:]):
            for o in L: o.hide_render = o.hide_viewport = True
        for k, w in enumerate(s.wing): w.matrix_world = s.B@Matrix.Rotation(TAU*k/3, 4, 'Z')
        q = s.B@Vector((-1.5,2.,20.6)); e = s.B@Vector((-9.,s.R-22.,1.1)); s.boom.set(*q, math.radians(208), (.95,.10,-.42,-1.05), (s.boom.tip+V3(0,0,-5.)) if hasattr(s.boom,'tip') else tuple(e))
    def set(s, u):
        s.clear(); s.base(); R = s.R; lx, ly = R-16.4, -.0; 
        x, y, _ = min(s.cols, key=lambda c: math.hypot(c[0]-(R-18), c[1]-9.)); lx, ly = R-19.5, 8.; s.lift.matrix_world = s.B@Matrix.Translation((lx+.05*math.sin(u*1.7), ly+.04*math.cos(u*1.3), .12+max(0,2.3-.62*u)))@Matrix.Rotation(.25*math.sin(u*.7),4,'Z'); s.people(u, lx, ly)
        c = V3(R-5.6-.45*u, 8.6-.30*u, 4.5+.16*u)+sway(u); pan = smooth(1.4, 4.2, u); s.cam(c, (R-27,2.6+4.6*pan,3.0-.25*pan), 54, (R-17,6.,1.2), 3.2)   # 내려오는 기둥 철근을 따라 오른쪽으로 돈다
def hook(c, z):
    """후크 블록: 검정·노랑 줄무늬"""
    c.box(-.30,-.17,z+.45,.30,.17,z+1.25,IX['yel']); [c.ext([(-.30+.2*k,z+.45),(-.20+.2*k,z+.45),(-.0+.2*k,z+1.25),(-.10+.2*k,z+1.25)] if k < 2 else [(.1,z+.45),(.2,z+.45),(.3,z+.85),(.3,z+1.05)], sg*.172, sg*.176, IX['blk']) for k in range(3) for sg in (1,-1)]; [c.disc((x,0,z+1.25),(0,1,0),.21,.10,22,IX['blk']) for x in (-.1,.1)]; c.disc((0,0,z+.40),(0,0,1),.09,.16,14,IX['galv']); c.tube([(0,0,z+.34),(.0,0,z+.22),(.12,0,z+.10),(.10,0,z-.05),(-.03,0,z-.10),(-.13,0,z-.02)], [.05,.05,.055,.055,.045,.02], 12, IX['galv'])

def cranejib(h, L):
    g = Mesh()
    g.truss((4,0,0),(L-6,0,0),1.9,1.9,.075,IX['yel']); g.truss((L-6,0,0),(L,0,0),1.3,1.5,.065,IX['red']); g.truss((0,0,0),(4,0,0),1.5,1.4,.075,IX['yel']); [g.disc((L-.1+e,y,-.5),(0,1,0),.42,.07,26,IX['blk']) for e in (0,) for y in (-.18,.0,.18)]; g.box(L-.7,-.7,-.75,L+.25,-.55,.75,IX['red']); g.box(L-.7,.55,-.75,L+.25,.7,.75,IX['red']); g.disc((L-.1,0,-.5),(0,1,0),.07,1.5,12,IX['galv']); g.disc((L-.1,0,.95),(0,0,1),.10,.22,14,IX['hot'])
    for y in (-.15,.15): g.tube([(6,y,1.15),(L-.2,y,.35)], .014, 6, IX['cable']);
    [g.box(x,-.32,-.86,x+.93,.32,-.83,IX['galv']) for x in np.arange(3,L-6,.95)]; [g.rod((3,y,.12),(L-6,y,.12),.018,6,IX['yel']) for y in (-.34,.34)]; [g.box(x,-.16,-1.18,x+.5,.16,-1.0,IX['flood']) for x in (14,30,43)]
    return g.fine('jibH', mats(h), 0)
def cranebody(h, mast=52.):
    b = Mesh()
    if mast: b.truss((0,0,-mast),(0,0,-1.),2.4,2.2,.10,IX['red'])
    b.disc((0,0,-.5),(0,0,1),1.5,.9,32,IX['blk']); b.box(-9,-1.7,0,3.4,1.7,.5,IX['yel']); [b.box(-10.4+k*.8,-1.9,-1.5,-9.7+k*.8,1.9,2.2,IX['gry']) for k in range(5)]; b.box(-5.8,-1.3,.5,-2.8,1.3,2.5,IX['wht']); b.disc((-1.2,0,1.5),(0,1,0),.72,2.,28,IX['cable']); b.box(1.2,1.7,-.4,3.6,3.4,2.3,IX['wht']); b.box(1.5,1.66,.55,3.66,3.44,2.0,IX['dark']); rail(b,[(-9,-1.9,.5),(3.2,-1.9,.5)]); rail(b,[(-9,1.9,.5),(1.,1.9,.5)])
    for y in (-1.3,1.3): b.beam((1.6,y,.5),(-2.4,y*.4,11),.13,IX['yel']); b.beam((-7.6,y,.5),(-2.4,y*.4,11),.10,IX['yel'])
    return b.fine('bodH', mats(h), .012, 1)

# ───── 5. 크레인 양중: 지브 끝에서 내려다본다 ─────
class Lift(Deck):
    F, tod = 60, .40
    def extra(s):
        s.L = L = 50.; s.jib = s.o(obj('jibH', cranejib(s.h, L))); s.jib['free'] = 1; s.bod = s.o(obj('bodH', cranebody(s.h))); s.bod['free'] = 1; q = Mesh(); q.rod((0,0,0),(0,0,1),.024,8,IX['cable']); q = q.fine('penH', mats(s.h), 0); s.pen = [s.o(obj('penH', q)) for _ in range(2)]
        for o in s.pen: o['free'] = 1
        c = Mesh()
        for j in range(3):                                       # 철근 다발 셋을 한 번에
            for i in range(60): c.tube([(-5.8+random.Random(i+j*99).uniform(-.12,.12), -.7+j*.62+.036*(i%10), .04+.034*(i//10)), (0, -.7+j*.62+.036*(i%10), .0+.034*(i//10)), (5.8+random.Random(i*7+j).uniform(-.12,.12), -.7+j*.62+.036*(i%10), .04+.034*(i//10))], .0165, 6, IX['rebar'])
        for x in (-3.4,3.4): c.box(x-.05,-1.0,-.12,x+.05,1.05,-.03,IX['wood']); [c.tube([(x,y,-.1),(x,y*1.05,.25),(x*.03,0,4.1)], .016, 7, IX['cable']) for y in (-.95,1.)]
        hook(c, 4.1); [c.tube([(x,y,5.6),(x,y,100)], .013, 6, IX['cable']) for x in (-.12,.12) for y in (-.05,.05)]; s.load = s.o(obj('loadH', c.fine('loadH', mats(s.h), 0))); s.load['free'] = 1
    def set(s, u):
        s.clear(); hidefilm(s.f, 'cr'); s.base(); R = s.R; p = V3(-3.,-15.,33.); el = math.radians(38+.6*u); tx = V3(R-17,-1.0,0); yaw = math.atan2(tx[1]-p[1], tx[0]-p[0])+.03*math.sin(u*.8); M = s.B@Matrix.Translation(p)@Matrix.Rotation(yaw,4,'Z'); s.bod.matrix_world = M; J = M@Matrix.Translation((3.0,0,.8))@Matrix.Rotation(-el,4,'Y'); s.jib.matrix_world = J
        for o, y in zip(s.pen, (-.45,.45)): a = M@Vector((-2.4,y,11)); d = J@Vector((s.L-6,y,1.05))-a; o.matrix_world = Matrix.Translation(a)@d.to_track_quat('Z','Y').to_matrix().to_4x4()@Matrix.Diagonal((1,1,d.length,1))
        tip = np.array(s.B.inverted()@J@Vector((s.L+.3,0,-.5)))
        z = 25+5.6*u+.5*math.sin(u*.9); s.load.matrix_world = s.B@Matrix.Translation((tip[0]+.25*math.sin(u*.9), tip[1]+.2*math.sin(u*.7+1), z))@Matrix.Rotation(yaw+.9+.16*u,4,'Z'); s.people(u)
        d = V3(math.cos(yaw), math.sin(yaw), 0); n = V3(-d[1], d[0], 0); c = tip+d*3.2+n*(4.2-.25*u)+V3(0,0,3.6); s.cam(c, tuple(tip*V3(1,1,0)-d*9.+n*.5+V3(0,0,3+2.*u)), 62, tuple(tip*V3(1,1,0)+V3(0,0,z)), 5.6); s.f.cam.data.clip_start = .1

# ───── 6. 커튼월: 유리 패널을 끼운다 ─────
class Glass(Set):
    F, t, tod = 62, 14.82, .405
    def build(s):
        h, F = s.h, s.F; rs, P = winglocal(F); s.R = R = rs[0]; s.B = Matrix.Translation((0,0,F*S.FH+.42))@Matrix.Rotation(math.pi/2,4,'Z'); r = random.Random(3); g = Mesh(); FH = S.FH; X0, X1 = 8., R-9.5; Y = 11.2; s.xi = xi = X0+1.5*12; s.X = (X0,X1); W = 1.5
        for k in range(-3,4):
            z = k*FH; g.box(X0,-Y,z-.26,X1,Y+.12,z,IX['conc']); g.box(X0,Y-.75,z-.62,X1,Y-.45,z-.26,IX['conc'])
            for x in np.arange(X0+2.,X1,6.): g.box(-.42,-.42,z,.42,.42,z+FH-.26,IX['conc'],at=(x,Y-1.7,0)); g.box(-.42,-.42,z,.42,.42,z+FH-.26,IX['conc'],at=(x,3.6,0))
            g.box(X0,1.6,z,X1,2.2,z+FH-.26,IX['conc'])
            for y in (5.2,7.9): g.tube([(X0,y,z+FH-.62),(X1,y,z+FH-.62)], .17, 14, IX['galv']) if k < 2 else None; [g.rod((x,y,z+FH-.26),(x,y,z+FH-.62),.008,5,IX['cable']) for x in np.arange(X0+1,X1,2.4)] if k < 2 else None
            [g.box(x-.6,6.4,z+FH-.42,x+.6,6.52,z+FH-.37,IX['flood']) for x in np.arange(X0+2,X1,4.5)]
            for x in np.arange(X0,X1+.01,W): g.box(x-.09,Y-.18,z,x+.09,Y+.10,z+.035,IX['galv']); [g.disc((x+e,Y-.08,z+.05),(0,0,1),.02,.04,6,IX['galv']) for e in (-.05,.05)]
            if k >= 0:
                xs = xi+W if k == 0 else X0; rail(g, [(xs+.3,Y-.35,z),(X1,Y-.35,z)], m=IX['yel']); g.box(xs+.3,Y-.36,z,X1,Y-.33,z+.16,IX['wood'])
            for _ in range(5 if k >= 0 else 0):                  # 층마다 쌓인 자재
                x = r.uniform(X0+3,X1-3); c = Mesh(); q = r.randrange(3); [c.box(-1,-.5,.1+j*.06,1,.5,.15+j*.06,IX['ply']) for j in range(9)] if q == 0 else [c.box(-.3+.62*j,-.3,0,.3+.62*j,.3,.55,IX['form' if j else 'blu']) for j in range(2)] if q == 1 else [c.tube([(-1.5,.12*j,.1),(1.5,.12*j,.1)],.05,10,IX['galv']) for j in range(6)]; g.add(c, x, r.uniform(5.5,8.2), z, r.uniform(-.2,.2))
        for j in range(5): c = Mesh(); c.box(-.75,-.03,.25,.75,.03,3.8,IX['alu']); g.add(c, xi+7.5, 7.+j*.16, 0, .0)     # 대기 중인 패널
        g.box(xi+6.4,6.6,.0,xi+8.6,7.9,.22,IX['wood'])
        # 위층의 소형 크레인
        z = 2*FH; bx = xi+.75; g.box(bx-.6,Y-4.2,z+.35,bx+.6,Y-2.4,z+1.2,IX['red']); [g.beam((bx+sx*.5,Y-3.3+sy*.7,z+.6),(bx+sx*1.5,Y-3.3+sy*1.7,z+.05),.06,IX['red']) for sx in (-1,1) for sy in (-1,1)]; g.disc((bx,Y-3.,z+1.4),(0,0,1),.3,.5,18,IX['blk']); g.beam((bx,Y-3.,z+1.6),(bx,Y-.2,z+2.75),.13,IX['wht']); g.beam((bx,Y-.6,z+2.6),(bx,Y+1.5,z+3.35),.09,IX['galv']); g.disc((bx,Y+1.5,z+3.3),(1,0,0),.14,.08,18,IX['blk'])
        s.mesh(g, 'gM', .010); p = Mesh(); H = FH-.03            # 패널 한 장: 틀, 유리, 하부 불투명판, 세로 핀
        p.box(-W/2+.008,-.06,0,-W/2+.065,.06,H,IX['alu']); p.box(W/2-.065,-.06,0,W/2-.008,.06,H,IX['alu']); [p.box(-W/2+.06,-.055,z0,W/2-.06,.055,z0+.07,IX['alu']) for z0 in (0,.78,H-.07)]; p.box(-W/2+.06,.02,.07,W/2-.06,.045,.78,IX['blk']); [p.box(-W/2+.06,.045,z0,W/2-.06,.060,z0+.045,IX['alu']) for z0 in np.arange(.12,.76,.085)]; p.tube([(-W/2,.30,.0),(-W/2,.30,H)], .048, 18, IX['chrome']); [p.box(-W/2-.012,.05,z0,-W/2+.012,.28,z0+.12,IX['alu']) for z0 in (.4,1.8,3.1)]
        s.pan = p.fine('panel', mats(h), .006, 1); q = Mesh(); q.face([(-W/2+.06,.02,.85),(W/2-.06,.02,.85),(W/2-.06,.02,H-.07),(-W/2+.06,.02,H-.07)][::-1]); s.glm = q.build('panG', [h['cw']])
        for k in range(-3,1):
            for i in range(int((X1-X0)/W)):
                x = X0+W*(i+.5)
                if k == 0 and x > xi: continue
                a = s.o(obj('pan', s.pan)); b = s.o(obj('panG', s.glm)); a['loc'] = b['loc'] = (x, Y+.17, k*FH+.01); a['free'] = b['free'] = 1; tl = (r.gauss(0,.0035), r.gauss(0,.0035)); a['tl'] = b['tl'] = tl
        s.fly = (s.o(obj('pan', s.pan)), s.o(obj('panG', s.glm))); [o.__setitem__('free', 1) for o in s.fly]; k = Mesh()
        [k.box(x-.16,.07,z0-.16,x+.16,.13,z0+.16,IX['blk']) for x in (-.35,.35) for z0 in (1.6,2.7)]; k.box(-.417,.132,1.5,-.30,.188,2.80,IX['yel']); k.box(.30,.132,1.5,.417,.188,2.80,IX['yel']); k.box(-.42,.13,2.75,.42,.19,2.87,IX['yel']); k.tube([(0,.16,2.87),(0,.16,3.3)], .02, 8, IX['cable']); k.box(-.07,.10,3.25,.07,.22,3.5,IX['yel']); s.cup = s.o(obj('cup', k.fine('cup', mats(h), .008, 1))); s.cup['free'] = 1; s.rope = s.o(obj('rope', bpy.data.meshes.new('rope')))
        c = Mesh()                                               # 달비계
        c.box(-2.4,-.38,0,2.4,.38,.06,IX['galv']); [rail(c, [(-2.4,y,.06),(2.4,y,.06)], m=IX['blu'], h=1.05) for y in (-.38,.38)]; [rail(c, [(x,-.38,.06),(x,.38,.06)], m=IX['blu'], h=1.05) for x in (-2.4,2.4)]; c.box(-2.38,.36,.06,2.38,.39,.30,IX['blu']); [c.box(x-.18,-.2,.1,x+.18,.2,.75,IX['red']) for x in (-2.1,2.1)]; [c.tube([(x,0,.7),(x,0,75)], .009, 6, IX['cable']) for x in (-2.1,2.1)]; s.gon = s.o(obj('gondola', c.fine('gondola', mats(h), .008, 1))); s.gon['free'] = 1; s.crew(8, 9); s.gun = []
        for _ in range(2): c = Mesh(); c.rod((0,0,0),(.24,0,0),.027,12,IX['yel']); c.tube([(.24,0,0),(.27,0,0),(.36,0,0)],[.020,.012,.006],10,IX['wht']); c.box(-.02,-.012,-.12,.015,.012,-.02,IX['blk']); c.rod((-.16,0,0),(0,0,0),.007,8,IX['galv']); q = s.o(obj('gun', c.fine('gun', mats(h), .002, 1))); q['free'] = 1; s.gun.append(q)
    def set(s, u):
        f, F = s.f, s.F; s.base(); FH = S.FH; Y = 11.2; xi = s.xi; H = s.men
        for L in (f.st[F-3:F+4], f.co[F-3:F+4], f.gl[F-3:], f.junk[F-4:F+4]):
            for o in L: o.hide_render = o.hide_viewport = True
        for o in s.all:
            if o.get('loc'): o.matrix_world = s.B@Matrix.Translation(o['loc'])@Matrix.Rotation(o['tl'][0],4,'X')@Matrix.Rotation(o['tl'][1],4,'Z')
        e = smooth(0,3.5,u); px = xi+.75+.55*(1-smooth(0,2.6,u)); py = Y+.17+2.0*(1-smooth(.4,3.4,u)); pz = .02+1.15*(1-smooth(.8,3.9,u)); rz = .42*(1-smooth(0,3.0,u))*math.cos(u*1.1); M = s.B@Matrix.Translation((px,py,pz))@Matrix.Rotation(rz,4,'Z')@Matrix.Rotation(-.04*(1-e),4,'X')
        for o in (*s.fly, s.cup): o.matrix_world = M
        a = np.array(s.B.inverted()@M@Vector((0,.16,3.5))); g = Mesh(); g.tube([a, (xi+.75,Y+1.5,2*FH+3.3)], .011, 8, 0); s.rope.data = g.fine('rope',[s.h['cable']],0); inv = s.B.inverted()@M
        for i, sg in enumerate((-1,1)):                          # 층 안에서 틀을 잡아당기는 두 사람
            x, y = xi+.75+sg*1.02, Y-.80; an = math.pi/2+sg*.35; q = []
            for zz in (1.55,1.05): w = np.array(inv@Vector((sg*.72,-.05,zz-pz*.6))); d = w-V3(x,y,0); d[:2] *= min(1,.62/max(1e-6,np.hypot(d[0],d[1]))); q.append((d[0]*math.cos(an)+d[1]*math.sin(an), -d[0]*math.sin(an)+d[1]*math.cos(an), d[2]))
            H[i].pose(x, y, 0, an, hip=.88, lean=.24-.10*e, hl=q[0] if sg < 0 else q[1], hr=q[1] if sg < 0 else q[0], look=-.05, fl=(.22,.16), fr=(-.2,-.16))
        H[2].pose(xi+2.9, Y-1.1, 0, 2.7, hl=(.25,.32,1.5+.12*math.sin(u*4)), hr=(.15,-.28,1.0), look=-.2); H[3].pose(xi+1.6, Y-.72, 2*FH, 1.9, lean=.22, hl=(.42,.10,1.1), hr=(.42,-.1,1.08), look=.5); H[4].pose(xi-1.4, Y-1.0, FH, 1.4, hip=.45, lean=.7, hl=(.55,.1,.22+.05*math.sin(u*8)), hr=(.55,-.1,.3), fl=(.2,.2), fr=(-.12,-.2)); walk(H[5], xi+8-u*.8, Y-4.5, 0, math.pi, u*1.4)
        gz = -FH*.75+.10*u; gx = xi+5.4; s.gon.matrix_world = s.B@Matrix.Translation((gx,Y+.92,gz))
        for i, (x, ph) in enumerate(((-1.0,0),(1.1,1.6))):
            q = math.sin(u*2.6+ph); m = H[6+i]; X, a = gx+x, -math.pi/2; z0 = gz+.06; g0 = V3(X-.13, Y+.57, 1.32+.16*q)
            m.pose(X, Y+.92, z0, a, lean=.15, hl=grip(m,X,Y+.92,a,(X+.24,Y+.235,1.46+.05*q)), hr=grip(m,X,Y+.92,a,g0+V3(0,0,-.05)), look=.05, fl=(.10,.14), fr=(-.12,-.14)); s.gun[i].matrix_world = s.B@Matrix.Translation((g0[0],g0[1],g0[2]+z0))@Matrix.Rotation(a,4,'Z')
        c = V3(xi-6.2+.42*u, Y+8.8-.22*u, -.55+.10*u)+sway(u); s.cam(c, (xi+2.6,Y+.5,1.75), 54, (xi+.7,Y+.2,1.4), 3.2)

# ───── 7. 첨탑: 강관 용접과 인상 ─────
class Weld(Set):
    t, tod = 21.7, .764
    def build(s):
        h = s.h; s.B = Matrix.Translation((0,0,627)); g = Mesh(); r = random.Random(7); s.T = [(4.3*math.cos(a), 4.3*math.sin(a)) for a in (math.radians(-35), math.radians(85), math.radians(205))]
        def pipe(g, x, y, R, z0, z1, seg=3.6, mt='galv'):
            g.tube([(x,y,z0),(x,y,z1)], R, 56, IX[mt])
            for z in np.arange(math.ceil(z0/seg)*seg, z1, seg): g.tube([(x,y,z-.09),(x,y,z+.09)], R+.13, 56, IX['gry']); [g.disc((x+(R+.075)*math.cos(TAU*k/36), y+(R+.075)*math.sin(TAU*k/36), z), (0,0,1), .035, .30, 6, IX['galv']) for k in range(36)]
            for k in range(8): a = TAU*(k+.5)/8; g.box(R-.01,-.02,z0,R+.10,.02,z1,IX[mt],at=(x,y,0),rot=a)
        for x, y in s.T: pipe(g, x, y, 2.05, -40, 5.4)
        for x, y in s.T: [g.tube([(x+(2.05-.35*k/3)*math.cos(TAU*i/40), y+(2.05-.35*k/3)*math.sin(TAU*i/40), 5.4+.02*k) for i in range(41)], .05, 8, IX['gry']) for k in range(3)]
        s.G = [math.radians(q) for q in (25,145,265)]; rot2 = lambda x, y, a, z: (x*math.cos(a)-y*math.sin(a), x*math.sin(a)+y*math.cos(a), z)
        for a in s.G:                                            # 기둥 사이를 메우는 격자 발판(기둥에 닿는 곳에서 잘라 낸다)
            zone = Point(0,0).buffer(6.56,64).difference(Point(0,0).buffer(2.84,48)).intersection(Polygon([(0,0),(12,-12*math.tan(1.04)),(12,12*math.tan(1.04))]))
            for tx, ty in s.T: zone = zone.difference(Point(tx*math.cos(a)+ty*math.sin(a), -tx*math.sin(a)+ty*math.cos(a)).buffer(2.19,48))
            zone = max(getattr(zone,'geoms',[zone]), key=lambda q: q.area)
            def cut(L, r0, m):
                for q in getattr(zone.intersection(L),'geoms',[zone.intersection(L)]):
                    if q.length > .05: A, B = q.coords[0], q.coords[-1]; g.rod(rot2(*A,a,0), rot2(*B,a,0), r0, 5, m)
            for y in np.arange(-3.5,3.5,.10): cut(LineString([(0,y),(9,y)]), .011, IX['galv'])
            for x in np.arange(2.9,6.6,.24): cut(LineString([(x,-6),(x,6)]), .008, IX['galv'])
            E = list(zone.exterior.coords); [g.rod(rot2(*A,a,.01), rot2(*B,a,.01), .028, 6, IX['gry']) for A, B in zip(E,E[1:])]
            g.box(2.76,-2.05,1.62,3.24,2.05,2.2,IX['red'],at=(0,0,0),rot=a); [g.box(2.74,y,1.60,3.26,y+.05,2.22,IX['red'],at=(0,0,0),rot=a) for y in (-1.2,-.4,.36,1.16)]; g.box(2.70,-.5,2.2,3.30,.5,2.26,IX['gry'],at=(0,0,0),rot=a)     # 유압 잭을 받치는 보
        def ring(z, r0, r1):                                     # 원형 작업 발판
            N = 72
            for k in range(N):
                a = TAU*k/N; b = TAU*(k+1)/N; [g.rod((q*math.cos(a),q*math.sin(a),z),(q*math.cos(b),q*math.sin(b),z),.030,6,IX['gry']) for q in (r0,r1)]; [g.beam((r0*math.cos(e),r0*math.sin(e),z),(r1*math.cos(e),r1*math.sin(e),z),.012,IX['galv']) for e in np.linspace(a,b,5)[:-1]]
                g.box(-.01,-(r1*math.pi/N),z,.01,r1*math.pi/N,z+.17,IX['yel'],at=(r1*math.cos((a+b)/2),r1*math.sin((a+b)/2),0),rot=(a+b)/2)
            for q in np.linspace(r0+.12,r1-.1,9): g.tube([(q*math.cos(TAU*k/N),q*math.sin(TAU*k/N),z) for k in range(N+1)], .008, 5, IX['galv'])
            rail(g, [(r1*math.cos(TAU*k/30),r1*math.sin(TAU*k/30),z) for k in range(31)])
            for x, y in s.T:                                     # 까치발: 기둥 벽에서 발판 바깥 테두리까지
                for da in (-.44,-.22,0,.22,.44):
                    a = math.atan2(y, x)+da; q = 4.3*math.cos(da)+math.sqrt(2.05**2-(4.3*math.sin(da))**2)-.04; c, e = math.cos(a), math.sin(a)
                    g.beam((q*c,q*e,z-2.3),(r1*c,r1*e,z-.07),.06,IX['red']); g.beam((q*c,q*e,z-.07),(r1*c,r1*e,z-.07),.055,IX['red']); g.box(-.03,-.16,-2.55,.05,.16,-2.05,IX['gry'],at=(q*c,q*e,z),rot=a); g.box(-.13,-.095,-.175,.085,.095,-.012,IX['gry'],at=(r1*c,r1*e,z),rot=a)     # 끝은 강판으로 막는다
            for a in s.G:                                        # 기둥 사이: 가로보와 장선
                g.box(2.86,-2.0,-.34,3.10,2.0,-.10,IX['red'],at=(0,0,z),rot=a)
                for y in (-1.1,-.37,.37,1.1): g.beam(rot2(3.0,y,a,z-.07), rot2(math.sqrt(r1*r1-y*y),y,a,z-.07), .055, IX['red']); g.box(-.04,-.075,-.145,.02,.075,-.012,IX['gry'],at=rot2(math.sqrt(r1*r1-y*y),y,a,z),rot=a)
        ring(0,6.55,8.7); ring(-9,6.55,8.4); ring(-18,6.55,8.4); [g.rod((8.35*math.cos(a+e),8.35*math.sin(a+e),-18),(8.35*math.cos(a+e),8.35*math.sin(a+e),1.1),.03,8,IX['yel']) for a in (1.1,3.6) for e in (-.03,.03)]; [g.rod((8.35*math.cos(a-.03),8.35*math.sin(a-.03),z),(8.35*math.cos(a+.03),8.35*math.sin(a+.03),z),.014,6,IX['yel']) for a in (1.1,3.6) for z in np.arange(-17.8,1,.3)]
        for a in (.44,2.53,4.63):                                # 유압 잭
            x, y = 3.0*math.cos(a), 3.0*math.sin(a); g.tube([(x,y,2.2),(x,y,4.9)],.34,24,IX['red']); g.tube([(x,y,4.9),(x,y,7.6)],.19,24,IX['chrome']); g.box(-.6,-.6,7.6,.6,.6,7.9,IX['yel'],at=(x,y,0),rot=a); g.tube([(x+.34,y,2.6),(x+.9,y+.2,2.3),(x*1.6,y*1.6,.6),(x*2.3,y*2.3,.15)],.03,8,IX['hose'])
        for a, k in ((-.05,0),(.18,1),(2.9,0),(-1.35,1)):
            x, y = 7.9*math.cos(a), 7.9*math.sin(a); c = Mesh(); c.box(-.35,-.28,.03,.35,.28,.68,IX['red' if k else 'blu']); c.box(-.36,-.29,.5,.36,.29,.56,IX['blk']); [c.disc((.355,y0,.35),(1,0,0),.05,.03,14,IX['blk']) for y0 in (-.12,.12)]; c.tube([(-.3,-.2,.68),(-.3,-.2,.82),(-.3,.2,.82),(-.3,.2,.68)],.015,8,IX['blk']); g.add(c,x,y,0,a+.3); [g.tube([(x+.5+.27*j,y+.3,.03),(x+.5+.27*j,y+.3,1.2),(x+.5+.27*j,y+.3,1.4)],[.11,.11,.04],14,IX['grn' if j else 'blk']) for j in range(2) if k]
        for a in (-.98,.75,2.2): x, y = 8.5*math.cos(a), 8.5*math.sin(a); g.rod((x,y,0),(x,y,3.1),.03,8,IX['yel']); g.box(-.12,-.28,2.85,.10,.28,3.2,IX['flood'],at=(x,y,0),rot=a)
        a = .60; x, y = 7.5*math.cos(a), 7.5*math.sin(a); c = Mesh(); c.box(.31,-.15,1.10,.49,.15,1.18,IX['yel']); [c.disc((.36+.07*(j%2),-.09+.06*j,1.19),(0,0,1),.016,.025,12,IX[('red','grn','blk','blk')[j]]) for j in range(4)]; c.tube([(.47,0,1.12),(.56,.03,.95),(.60,.12,.45),(.58,.30,.06),(.30,.62,.03),(-.2,.85,.03)],.012,8,IX['hose']); g.add(c,x,y,.02,a+math.pi)     # 유압 조종반
        s.mesh(g, 'spM', .010); c = Mesh(); pipe(c, 0, 0, 2.55, -46, 34, 4.4, 'alu'); c.tube([(0,0,34),(0,0,60)], [2.55,.9], 40, IX['alu']); s.core = s.o(obj('spC', c.fine('spC', mats(h), .010, 1))); s.core['free'] = 1; s.crew(7, 12); s.fire = s.o(obj('fire', bpy.data.meshes.new('fire'))); s.L = []
        for i in range(2): l = bpy.data.lights.new('Arc','POINT'); l.color = (.62,.80,1.); l.shadow_soft_size = .05; s.L.append(s.o(obj('Arc', l))); s.L[-1]['free'] = 1
        for a in (-.98,.75,2.2): l = bpy.data.lights.new('Fl','SPOT'); l.color = (1.,.82,.58); l.energy = 95; l.spot_size = 1.9; l.spot_blend = .8; l.shadow_soft_size = .15; o = s.o(obj('Fl', l)); o['free'] = 1; o.location = s.W((8.3*math.cos(a),8.3*math.sin(a),3.)); o.rotation_euler = Vector((-math.cos(a),-math.sin(a),-.32)).to_track_quat('-Z','Y').to_euler()
        s.pf = Puffs(h['smoke'], 20); s.o(s.pf.o)
    def set(s, u):
        f = s.f; hidefilm(f, 'sp', 'tip', 'cr'); s.base(); s.core.matrix_world = s.B@Matrix.Translation((0,0,-2.2+.62*u)); H = s.men; g = Mesh(); smoke = []
        x0, y0 = s.T[0]; J = []
        for i, (a, z) in enumerate(((-.20,1.02),(.95,1.18))):  # 용접공 둘
            w = V3(x0+2.10*math.cos(a+.05*math.sin(u*.5)), y0+2.10*math.sin(a+.05*math.sin(u*.5)), z+.02*u); d = V3(math.cos(a),math.sin(a),0); p = w+d*.74; an = a+math.pi; on = (math.sin(u*2.1+i*2.4) > -.75); H[i].pose(p[0], p[1], .02, an, hip=.80 if i else .74, lean=.42, hl=(.55,.12,z-.12), hr=(.62,-.04,z+.02), look=.12, fl=(.20,.17), fr=(-.2,-.17)); fl = random.Random(int(u*24)*3+i).uniform(.55,1.25)*on; s.L[i].location = s.W(w+d*.14); s.L[i].data.energy = 95*fl; J.append((w+d*.05,d,on))
            if on: g.disc(w+d*.03, d, .028, .03, 10, 1)
            R = random.Random(11+i)
            for k in range(420):                                 # 불티: 짧은 궤적
                per = R.uniform(.35,1.); a0 = (u/per+R.random()) % 1*per; bt = u-a0; v = V3(d[0]*R.uniform(.3,2.6)-d[1]*R.gauss(0,1.1), d[1]*R.uniform(.3,2.6)+d[0]*R.gauss(0,1.1), R.uniform(-.6,2.6))
                if math.sin(bt*2.1+i*2.4) < -.75: continue
                q = lambda T: w+d*.05+v*T+V3(0,0,-4.9*T*T); A, B = q(a0), q(max(0,a0-.028)); 
                if A[2] < .03: continue
                g.rod(A, B, .0035+.003*R.random(), 4, 0)
            for k in range(7): e = (u*.55+k/7) % 1; smoke.append((w[0]+d[0]*.2+e*.5, w[1]+d[1]*.2+.2*math.sin(k), w[2]+.15+e*1.9, .25+e*.85, .34*math.sin(math.pi*min(1,e+.12))*on, k/7+.03*i))
        s.fire.data = g.fine('fire', [s.h['spark'], s.h['arc']], 0) if g.v else s.fire.data; q = math.sin(u*3.5)
        a = .60; k = H[2].k; H[2].pose(7.5*math.cos(a), 7.5*math.sin(a), .02, a+math.pi, lean=.06, hl=(.40/k,.17/k,1.12/k), hr=(.40/k,-.17/k,(1.12+.012*q)/k), look=.05+.18*q); a = -.90; H[3].pose(7.9*math.cos(a), 7.9*math.sin(a), .02, 2.0, hl=(.28,.30,1.52+.1*q), hr=(.1,-.3,.9), look=-.45); a = 1.6+u*.09; walk(H[4], 7.7*math.cos(a), 7.7*math.sin(a), .02, a+math.pi/2, u*1.2); a = -.1; H[5].pose(7.6*math.cos(a), 7.6*math.sin(a), -8.98, a+math.pi, hl=(.4,.12,1.2-.1*q), hr=(.4,-.12,1.2+.1*q)); H[6].show(False)
        an = -.62+.075*u; c = V3(19.5*math.cos(an), 19.5*math.sin(an), 4.6+.30*u)+sway(u); s.pf.set(smoke, c); s.cam(c, (3.4,.9,.35), 50, (6.4,-2.6,1.2), 2.8)

# ───── 전경에도 같은 모델을 쓴다 ─────
def bake(objs, name, h, k=1., off=(0,0,0)):
    """여러 물체를 현재 자세 그대로 한 메시로"""
    bpy.context.view_layer.update(); b = bmesh.new(); M0 = Matrix.Translation(Vector(off))
    lst = []
    for o in objs:
        me = o.data.copy(); me.transform(M0@o.matrix_world); rem = []
        for m in me.materials:
            if m not in lst: lst.append(m)
            rem.append(lst.index(m))
        ix = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', ix); me.polygons.foreach_set('material_index', np.array(rem, np.int32)[ix]); b.from_mesh(me); bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name); b.to_mesh(me); b.free(); [me.materials.append(m) for m in lst]; return me
def drop(objs):
    for o in objs: bpy.data.objects.remove(o)
def poses(H, i, r):
    q = r.random; k = i % 6
    if k == 0: H.pose(0,0,0,0)
    elif k == 1: walk(H,0,0,0,0,q())
    elif k == 2: H.pose(0,0,0,0,hip=.42,lean=.8,hl=(.55,.1,.2),hr=(.55,-.1,.25),fl=(.2,.2),fr=(-.12,-.2))
    elif k == 3: H.pose(0,0,0,0,hip=.80,lean=.5,hl=(.55,.15,.6),hr=(.5,-.15,.8),fl=(.22,.16),fr=(-.2,-.16))
    elif k == 4: H.pose(0,0,0,0,hl=(.3,.3,1.55),hr=(.1,-.28,.9),look=-.2)
    else: walk(H,0,0,0,0,q(),hr=(.12,-.26,1.46))
class Hero:
    def __init__(s, f):
        h = f.hi; s.f = f; r = random.Random(31); e = Excavator(h); b, st = e.reach(6.6, 1.1); e.set(0,0,0,0.,0.,b,st,-.6); f_b = bake([e.under, e.house, e.glass, e.op.o], 'exbH', h); f_a = bake([e.boom, e.stick, e.bucket, *e.link, *[o for c in e.cy for o in c]], 'exaH', h, off=(-1.32,0,-2.02)); drop(e.all); f.exk = (1.2, 1.32*1.2, 0., 2.02*1.2)
        for q in f.exc: q[0].data, q[1].data = f_b, f_a
        T = []
        for c, d in (('wht','yel'),('red','red'),('wht','blu'),('yel','gry')): t = Truck(h, c, d); t.level(.75); t.set(0,0,0,0); T.append(bake([t.body, t.heap, *[w[0] for w in t.wheels]], 'trH', h, off=(-2.,0,0))); drop([t.body, t.heap, *[w[0] for w in t.wheels]])
        for i, q in enumerate(f.trk): q[0].data = T[i % 4]
        f.trs = 1.18; g = Rig(h); g.set(0,0,0,0,1.5,.4); gm = bake(g.all, 'rgH', h); drop(g.all)
        for o in f.rig: o.data = gm
        f.rgs = 1.08; J, B, M = cranejib(h, 54.), cranebody(h, 0), Mesh(); M.truss((0,0,-46),(0,0,-.6),2.4,2.3,.12,IX['red']); M = M.fine('msH', mats(h), 0)
        for c in f.cr: c['jib'].data, c['body'].data, c['mast'].data = J, B, M
        H = [Human(h, 300+i) for i in range(18)]; [poses(q, i, r) for i, q in enumerate(H)]; s.men(f, H)
        s.W = {}; s.C = None; s.tops(f); drop([q.o for q in H])
    def men(s, f, H):
        """구덩이 작업자 110명씩 6벌을 관절 모델로 바꾼다"""
        A = []
        for q in H: v = np.empty(len(q.o.data.vertices)*3, np.float32); q.o.data.vertices.foreach_get('co', v); A.append(v.reshape(-1,3))
        me0 = H[0].o.data; nl = len(me0.loops); li = np.empty(nl, np.int32); me0.loops.foreach_get('vertex_index', li); ls = np.empty(len(me0.polygons), np.int32); me0.polygons.foreach_get('loop_start', ls); mi = np.empty(len(ls), np.int32); me0.polygons.foreach_get('material_index', mi); uv = np.empty(nl*2, np.float32); me0.uv_layers[0].data.foreach_get('uv', uv); n = len(A[0]); r = random.Random(8)
        def crowd(P, name):
            """P: (x, y, z, 방향)"""
            K = len(P); V = np.empty((K,n,3), np.float32); rn = np.empty((K,n), np.float32)
            for k, (x,y,z,a) in enumerate(P): q = A[r.randrange(len(A))]; c, d = math.cos(a), math.sin(a); V[k,:,0] = x+q[:,0]*c-q[:,1]*d; V[k,:,1] = y+q[:,0]*d+q[:,1]*c; V[k,:,2] = z+q[:,2]; rn[k] = r.random()
            me = bpy.data.meshes.new(name); me.vertices.add(K*n); me.vertices.foreach_set('co', V.ravel()); me.loops.add(K*nl); me.loops.foreach_set('vertex_index', (li[None]+np.arange(K)[:,None]*n).astype(np.int32).ravel()); me.polygons.add(K*len(ls)); me.polygons.foreach_set('loop_start', (ls[None]+np.arange(K)[:,None]*nl).astype(np.int32).ravel()); me.update(calc_edges=True); me.polygons.foreach_set('material_index', np.tile(mi, K)); me.polygons.foreach_set('use_smooth', np.ones(K*len(ls), bool)); me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.tile(uv, K)); me.attributes.new('rnd','FLOAT','POINT').data.foreach_set('value', rn.ravel()); [me.materials.append(m) for m in me0.materials]; return me, V.reshape(-1,3)
        s.crowd = crowd
        for i, o in enumerate(f.men): me, v = crowd([(x,y,0,r.random()*TAU) for x, y in f.menp[i]], 'menH'); o.data = me; f.menv[i] = v
    def tops(s, f):
        """건물 꼭대기 작업층: 날개 길이별 갱폼·배근·작업자"""
        class D0(Deck):
            F = 26
            def extra(q): pass
        r = random.Random(5); fl = {}
        for F in range(NF_):
            fl.setdefault(min(S.wing_r(w, F) for w in range(3)), F)
        for R, F in fl.items():
            if R < 26: continue
            D0.F = F; q = D0(f); s.W[R] = [q.wing[0].data, [obj('topm', s.crowd([(x,y,.1,r.random()*TAU) for x, y in [(r.uniform(12,R-4), r.choice((-1,1))*r.uniform(4.2,9.6)) for _ in range(14)]]+[(r.uniform(12,R-10), r.choice((-1,1))*2.95, 3.67, r.random()*TAU) for _ in range(5)], 'topm')[0]) for _ in range(3)]]
            if s.C is None: s.C = obj('topC', q.all[0].data); s.bm = q.boom
            else: drop(q.boom.all)
            drop([o for o in q.all if o is not None])
        s.top = [obj('topW', bpy.data.meshes.new('x')) for _ in range(3)]
        s.J = []                                                 # 밀어 올리는 첨탑 단의 꼭대기: 난간과 작업자
        for i, R in enumerate((7.13, 5.45, 3.97, 2.73, 1.67)):
            g = Mesh(); P = [((R-.18)*math.cos(TAU*k/20), (R-.18)*math.sin(TAU*k/20), .02) for k in range(21)]; rail(g, P); q = R*.45
            for a in range(3):
                x, y = q*math.cos(a*2.1), q*math.sin(a*2.1)
                if i < 3: g.box(-.5,-.35,.02,.5,.35,.75,IX[('blu','red','form')[a]],at=(x,y,0),rot=a*1.3)
            m = [obj('topJ', s.crowd([((R-.9)*q_*math.cos(e), (R-.9)*q_*math.sin(e), .03, r.random()*TAU) for e, q_ in [(TAU*(j+r.uniform(-.2,.2))/N, r.uniform(.7,1.)) for j in range(N)]], 'topJ')[0]) for N in [(9,7,5,3,2)[i]] for _ in range(3)]; s.J.append((obj('topJr', g.fine('topJr', mats(f.hi), 0)), m))
        s.K = {rs: s.narrow(f, rs, i) for i, rs in enumerate(dict.fromkeys(q for q in f.rs if min(q) <= 26))}
    def narrow(s, f, rs, sd):
        """날개가 26m 이하로 줄어든 층의 작업층: 실제 기둥 자리의 철근망·거푸집, 복도 벽 갱폼, 자재, 작업자"""
        r = random.Random(900+sd); g = Mesh(); q = S.outline(rs, -1.6); ref = [math.radians(120*w+90) for w in range(3)]; cols = []; per = 0.
        wing = lambda x, y: min(range(3), key=lambda w: -math.cos(math.atan2(y, x)-ref[w]))
        for i in range(len(q)):                                  # scene.py의 외곽 기둥과 같은 간격
            a, b = q[i], q[(i+1) % len(q)]; l = math.dist(a, b); k = -per % 6.5
            while k < l: cols.append((lerp(a[0],b[0],k/l), lerp(a[1],b[1],k/l))); k += 6.5
            per += l
        for x, y in cols:
            if rs[wing(x, y)] > 26: continue
            frm = r.random() < .35; hh = 4.6 if frm else r.choice((2.4,3.,3.6))
            for a, b in [(e,f_) for e in np.linspace(-.38,.38,4) for f_ in (-.38,.38)]+[(f_,e) for e in (-.13,.13) for f_ in (-.38,.38)]: g.tube([(x+a,y+b,-.1),(x+a+r.gauss(0,.015),y+b+r.gauss(0,.015),hh+r.choice((0,.5)))], .018, 6, IX['rebar'])
            for z in np.arange(.2, hh-.4, .2): g.tube([(x+a,y+b,z) for a, b in ((-.40,-.40),(.40,-.40),(.40,.40),(-.40,.40),(-.40,-.40))], .008, 5, IX['rebar'])
            if frm:
                for a in range(4): c = Mesh(); c.box(-.55,.50,.0,.55,.56,3.5,IX['form']); [c.box(-.64,.56,z,.64,.65,z+.09,IX['gry']) for z in (.3,1.1,1.9,2.9)]; g.add(c, x, y, 0, a*math.pi/2)
        for w, R in enumerate(rs):                               # 복도 벽
            if R != 26: continue
            c = Mesh()
            for sg in (1,-1):
                c.box(9.6,sg*1.9-.3,-.1,17.4,sg*1.9+.3,3.7,IX['conc']); formwall(c, 9.8, 17.4, sg*2.2, sg)
                for x in np.arange(9.8,17.4,.2): [c.tube([(x+r.gauss(0,.01), sg*1.9+e, 3.5),(x+r.gauss(0,.02), sg*1.9+e, 5.2+r.choice((0,.5)))], .011, 6, IX['rebar']) for e in (-.2,.2)]
            g.add(c, 0, 0, 0, ref[w])
        pol = Polygon(S.outline(rs)).buffer(-1.2); used = [(x, y, 1.) for x, y in cols]
        def spot(w, d):
            for _ in range(400):
                e = max(rs[w], 16.); u, v = r.uniform(9.5, e-1.5), r.uniform(-9.5, 9.5); c, k = math.cos(ref[w]), math.sin(ref[w]); x, y = u*c-v*k, u*k+v*c
                if math.hypot(x, y) < 10.6+d or not pol.contains(Point(x, y)) or abs(math.atan2(v, u)) > .82 or rs[w] == 26 and u < 18.6+d and abs(v) < 3.7+d: continue
                if all(math.hypot(x-a, y-b) > d+o for a, b, o in used): used.append((x, y, d)); return x, y
        for w in range(3):
            if rs[w] > 26: continue
            for k in range(4):
                p = spot(w, 1.5 if k != 3 else .6)
                if not p: continue
                c = Mesh()
                if k == 0: [c.tube([(-2.2+r.uniform(-.1,.1), -.3+.05*(j%12), .15+.04*(j//12)),(2.2+r.uniform(-.1,.1), -.3+.05*(j%12), .15+.04*(j//12))], .016, 6, IX['rebar']) for j in range(48)]
                elif k == 1: [c.box(-1.25+r.uniform(-.03,.03),-.62,.12+.03*j,1.25,.62,.145+.03*j,IX['ply']) for j in range(18)]
                elif k == 2: c.box(-.8,-.45,.1,.8,.45,.95,IX[r.choice(('blu','red','wht'))])
                else: c.rod((0,0,.05),(0,0,4.6),.04,8,IX['yel']); [c.rod((0,0,1.2),(.8*math.cos(a),.8*math.sin(a),.05),.03,8,IX['yel']) for a in (0,2.1,4.2)]; [c.box(-.3,-.06,e,.3,.06,e+.32,IX['flood'],at=(0,0,4.2)) for e in (0,.4)]
                g.add(c, *p, 0, r.random()*3)
        me = g.fine('topN', mats(f.hi), 0); keep = len(used); M = []
        for _ in range(3):                                       # 자리가 다른 작업자 세 벌
            del used[keep:]; P = [(*p, .1, r.random()*TAU) for w in range(3) if rs[w] <= 26 for p in [spot(w, .45) for _ in range(11)] if p]
            P += [(7.0*math.cos(a), 7.0*math.sin(a), 7.2, r.random()*TAU) for a in [r.random()*TAU for _ in range(4)]]; M.append(s.crowd(P, 'topm')[0])
        o = obj('topN', me); m = [obj('topNm', k) for k in M]; [s.f.show(k, False) for k in (o, *m)]; return o, m
    def spread(s):
        """굴착기·천공기가 서로, 또 트럭과 겹치지 않게 밀어낸다"""
        f = s.f; vis = lambda o: not o.hide_render
        T = [(q[0], 3.2) for q in f.trk if vis(q[0])]; E = [([b, a], 7.6) for b, a, *_ in f.exc]
        s.push(E, T); s.push([([o], 7.2) for o in f.rig if vis(o)], T+[(o[0], k) for o, k in E])     # 천공기가 굴착기를 피한다
    def push(s, G, T):
        n = len(G)
        if not n: return
        P = np.array([o[0].location[:2] for o, _ in G]+[o.location[:2] for o, _ in T]); R = np.array([r for _, r in G]+[k for _, k in T]); P0 = P.copy()
        for _ in range(80):
            D = P[:n,None]-P[None]; L = np.hypot(D[...,0], D[...,1])+1e-6; L[np.arange(n),np.arange(n)] = 1e6; o = np.clip(R[:n,None]+R[None]-L, 0, None)
            if o.max() < .05: break
            P[:n] += (D/L[...,None]*o[...,None]*np.where(np.arange(len(P)) < n, .5, 1.)[None,:,None]).sum(1)*.7
        for (O, _), d in zip(G, P[:n]-P0[:n]):
            for o in O: o.location.x += d[0]; o.location.y += d[1]
        s.gap = float((L-R[:n,None]-R[None]).min())
    def __call__(s, t):
        f = s.f; F = S.floors(t); s.spread(); n = min(int(F), S.NF-1); T1 = S.T_TOP+.42; on = t > S.T_UP and t < T1; e = S.smooth(S.T_TOP, T1, t); dn = lambda a, b: max(.02, 1-S.smooth(a, b, e))   # e: 골조가 끝난 뒤 작업층을 걷어 내는 정도
        V = f.show; z = n*S.FH+.45; v = int(t*8) % 3; g = lambda d: max(.02, S.smooth(S.T_UP+d, S.T_UP+d+.36, t)); [V(o, False) for q in s.W.values() for o in q[1]]; [V(o, False) for q, m in s.K.values() for o in (q, *m)]
        for i, (o, m) in enumerate(s.J):
            for k, p in enumerate((o, *m)): V(p, i == f.itip and t > S.T_TOP and k in (0, v+1)); p.location = (0, 0, f.ztip)
        for w, o in enumerate(s.top):
            R = S.wing_r(w, min(n, S.NF-1)); k = [x for x in s.W if x <= R+.01]; vis = on and bool(k) and R >= 26; V(o, vis)
            if vis: K = max(k); o.data = s.W[K][0]; M = Matrix.Translation((0,0,z))@Matrix.Rotation(math.radians(120*w+90),4,'Z'); k = g(.08*(w+1))*dn(.1, .7); o.matrix_world = M@Matrix.Scale(k, 4, V3(0,0,1)); q = s.W[K][1][(v+w) % 3]; V(q, k > .99); q.matrix_world = M      # 첫 층은 코어부터 날개까지 차례로 자란다
        V(s.C, on); s.C.matrix_world = Matrix.Translation((0,0,z))@Matrix.Rotation(math.pi/2,4,'Z')@Matrix.Scale(g(0.)*dn(.1, .9), 4, V3(0,0,1)); s.up = clamp((t-S.T_UP-.12)/.6)*(1-clamp(e/.8)); s.bm.show(on and s.up > 0)
        if on:
            for i in range(n, S.NF): V(f.co[i], e > 0)           # 코어는 거푸집을 두른 topC가 대신한다
            q = s.K.get(f.rs[min(n,S.NF-1)])
            if q:
                for o in (q[0], q[1][v]): V(o, e < .85 if o is q[0] else e < .35); o.location = (0, 0, z); o.scale = (1, 1, dn(.2, .85) if o is q[0] else 1)
            for i, o in enumerate(f.scr): k = dn(0, 1); o.location.z = (n-3+i*k)*S.FH+.5; e > 0 and (V(o, k > .03), setattr(o, 'scale', (1, 1, k)))   # 막은 한 장으로 이어진 채 내려간다
            a = 1.2+.55*math.sin(t*1.3); s.place(a, z)
    def place(s, a, z): k = S.smooth(.45, 1, s.up); A = tuple(lerp(p, q, k) for p, q in zip((1.53,-1.53,1.53,-1.53), (.95,.12,-.38,-1.02))); z -= 24*(1-S.smooth(0, .5, s.up)); s.bm.set(1.5, 0, z+20.5, a, A, V3(1.5,0,z+20.5)+sum((V3(l*math.cos(e)*math.cos(a), l*math.cos(e)*math.sin(a), l*math.sin(e)) for l, e in zip(s.bm.L, A)), V3(0,0,-6.)))
NF_ = 110
def upgrade(f): f.hero = Hero(f)

# ───── 60초 편집표: (이름, 길이, 전경이면 시공 시각 시작·끝) ─────
EDIT = [('wide',4.0,(0.,2.3)),('dig',4.6),('pile',4.6),('raft',4.6),('wide',4.8,(4.75,9.1)),('deck',5.0),('lift',4.4),('wide',4.4,(12.05,14.8)),('glass',5.0),('wide',5.4,(14.9,21.0)),('weld',4.6),('wide',8.625,(22.7,30.))]
FRAMES = sum(round(e[1]*S.FPS) for e in EDIT); DUR = FRAMES/S.FPS
def locate(i):
    """프레임 → (컷 번호, 이름, 컷 안의 시각, 시공 시각 또는 None)"""
    a = 0
    for k, e in enumerate(EDIT):
        n = round(e[1]*S.FPS)
        if i < a+n: u = (i-a)/S.FPS; return k, e[0], u, (lerp(*e[2], (i-a)/n) if e[0] == 'wide' else None)
        a += n
SETS = {'dig': Dig, 'pile': Pile, 'raft': Raft, 'deck': Deck, 'lift': Lift, 'glass': Glass, 'weld': Weld}
DAY0 = list(S.DAY)
class Movie:
    def __init__(s, wide=True):
        s.f = S.Film(); s.f.hi = materials(s.f.M, s.f.m); s.sets = {}
        if wide: upgrade(s.f)
    def frame(s, i):
        k, name, u, t = locate(i); f = s.f
        if name != 'wide' and name not in s.sets: s.sets[name] = SETS[name](f)
        for n, q in s.sets.items(): q.show(n == name)
        if name == 'wide': S.DAY[:] = DAY0; f.set(t); f.cam.data.dof.use_dof = False; f.cam.data.clip_start = 1
        else:
            q = s.sets[name]; hero, f.hero = f.hero, None; S.DAY[:] = [(-9,q.tod),(99,q.tod)]; f.set(q.t+u*.02); f.hero = hero
            if hero: [f.show(o, False) for o in hero.top]; [f.show(o, False) for w in hero.W.values() for o in w[1]]; [f.show(o, False) for q, m in (*hero.K.values(), *hero.J) for o in (q, *m)]; hero.bm.show(False); f.show(hero.C, False)
            q.set(u)
        S.DAY[:] = DAY0; el = f.sky.el; return name, S.lerp(1.5, .12, smooth(-.12, .25, el))
