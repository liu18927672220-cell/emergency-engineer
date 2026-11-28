"""
نماذج هندسية مولّدة بالكود (بدل المكعبات البسيطة) حتى تطلع الأجهزة والأسلاك واقعية:
  - rounded_box: صندوق بحواف مدوّرة (أغلب الأجهزة الطبية حوافها مدوّرة)
  - cable: سلك ناعم بمقطع دائري يتدلّى بشكل طبيعي (منحنى سلسلة catenary) بين نقطتين أو أكثر
  - coil: سلك حلزوني (مثل سلك سماعة التلفون بأجهزة الـ ECG)
  - hose: خرطوم مضلّع (مثل خراطيم جهاز التنفس)
كلها تنحفظ بذاكرة مؤقتة حتى ما ننشئ نفس النموذج مرتين.
"""
import math
from ursina import Mesh, Vec3

_cache = {}


def _v(*a):
    return Vec3(*a)


# ------------------------------------------------------------------ صندوق مدوّر
def rounded_box(w, h, d, r=0.02, n=5):
    """صندوق أبعاده w×h×d بالمتر، وحوافه مدوّرة بنصف قطر r.
    الطريقة: نقسّم كل وجه من وجوه المكعب لشبكة، وكل نقطة نسحبها لأقرب نقطة على صندوق داخلي
    ونطلع منها بمسافة r باتجاه النقطة الأصلية. النتيجة حواف وزوايا مدوّرة ناعمة."""
    key = ("rb", round(w, 4), round(h, 4), round(d, 4), round(r, 4), n)
    if key in _cache:
        # نسخة جديدة من نفس البيانات (Mesh بـ Ursina عقدة وحدة ما تنشارك بين أكثر من شيء)
        v, t, n_, u = _cache[key]
        return Mesh(vertices=v, triangles=t, normals=n_, uvs=u, static=True)
    hx, hy, hz = w / 2, h / 2, d / 2
    r = min(r, hx * 0.99, hy * 0.99, hz * 0.99)
    ix, iy, iz = hx - r, hy - r, hz - r
    k = max(2, n // 2)
    verts, norms, tris, uvs = [], [], [], []
    faces = [((1, 0, 0), (0, 0, -1), (0, 1, 0)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
             ((0, 1, 0), (1, 0, 0), (0, 0, -1)), ((0, -1, 0), (1, 0, 0), (0, 0, 1)),
             ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (-1, 0, 0), (0, 1, 0))]
    H = (hx, hy, hz)
    I = (ix, iy, iz)

    for fn, fu, fv in faces:
        base = len(verts)
        # محاور الوجه: نختار تقسيم يركز على الحواف
        axes_u = [abs(c) for c in fu].index(1)
        axes_v = [abs(c) for c in fv].index(1)
        su = _edge_params(H[axes_u], r, k)
        sv = _edge_params(H[axes_v], r, k)
        cols = len(su)
        for b in sv:
            for a in su:
                p = [fn[i] * H[i] + fu[i] * a + fv[i] * b for i in range(3)]
                q = [max(-I[i], min(I[i], p[i])) for i in range(3)]
                dvec = [p[i] - q[i] for i in range(3)]
                L = math.sqrt(sum(c * c for c in dvec)) or 1.0
                nn = [c / L for c in dvec]
                verts.append(_v(*[q[i] + nn[i] * r for i in range(3)]))
                norms.append(_v(*nn))
                uvs.append((0.5 + a / (2 * H[axes_u]) * (1 if sum(fu) > 0 else -1) * 1.0, 0.5 + b / (2 * H[axes_v])))
        rows = len(sv)
        for j in range(rows - 1):
            for i in range(cols - 1):
                a0 = base + j * cols + i
                a1 = a0 + 1
                b0 = a0 + cols
                b1 = b0 + 1
                tris += [a0, b0, a1, a1, b0, b1]
    m = Mesh(vertices=verts, triangles=tris, normals=norms, uvs=uvs, static=True)
    _fix_winding(m, verts, norms, tris)
    _cache[key] = (verts, list(m.triangles), norms, uvs)
    return m


def _edge_params(half, r, k):
    """مواقع خطوط الشبكة على محور طوله 2*half: k خطوط بكل منطقة تدوير + خط بالنص."""
    inner = half - r
    out = []
    for i in range(k + 1):
        a = i / k
        out.append(-half + r * (1 - math.cos(a * math.pi / 2)))
    if inner > 1e-5:
        out.append(0.0) if inner > r else None
    for i in range(k, -1, -1):
        a = i / k
        out.append(half - r * (1 - math.cos(a * math.pi / 2)))
    # إزالة التكرار
    res = []
    for x in out:
        if not res or abs(x - res[-1]) > 1e-6:
            res.append(x)
    return res


def _fix_winding(m, verts, norms, tris):
    """نتأكد إن كل مثلث يواجه للخارج (حسب اتجاه الـ normal)."""
    fixed = []
    for i in range(0, len(tris), 3):
        a, b, c = tris[i], tris[i + 1], tris[i + 2]
        va, vb, vc = verts[a], verts[b], verts[c]
        n = (vb - va).cross(vc - va)
        avg = norms[a] + norms[b] + norms[c]
        if n.dot(avg) > 0:          # Ursina يستخدم نظام إحداثيات يسار-اليد، فالترتيب ينعكس
            fixed += [a, c, b]
        else:
            fixed += [a, b, c]
    m.triangles = fixed
    m.generate()


# ------------------------------------------------------------------ مسارات
def catmull(pts, per=6):
    """منحنى ناعم يمر بكل النقاط (Catmull-Rom)."""
    pts = [Vec3(*p) for p in pts]
    if len(pts) < 3:
        a, b = pts[0], pts[-1]
        return [a + (b - a) * (i / per) for i in range(per + 1)]
    P = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for s in range(per):
            t = s / per
            t2, t3 = t * t, t * t * t
            out.append((p1 * 2 + (p2 - p0) * t + (p0 * 2 - p1 * 5 + p2 * 4 - p3) * t2 + (p1 * 3 - p0 - p2 * 3 + p3) * t3) * 0.5)
    out.append(pts[-1])
    return out


def sag_path(pts, sag=0.12, per=10):
    """سلك يتدلّى بين نقاط تثبيت: بين كل نقطتين منحنى catenary تقريبي (قطع مكافئ) نازل بمقدار sag
    يتناسب مع طول المسافة، مثل السلك الحقيقي تحت وزنه."""
    pts = [Vec3(*p) for p in pts]
    out = []
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        L = (b - a).length()
        s = sag * L
        for k in range(per):
            t = k / per
            p = a + (b - a) * t
            p.y -= 4 * s * t * (1 - t)
            out.append(p)
    out.append(pts[-1])
    return out


def _frames(path):
    """إطارات موازية على طول المسار (حتى ما يلتوي المقطع)."""
    T = []
    for i in range(len(path)):
        a = path[max(0, i - 1)]
        b = path[min(len(path) - 1, i + 1)]
        t = (b - a)
        L = t.length() or 1.0
        T.append(t / L)
    up = Vec3(0, 1, 0) if abs(T[0].y) < 0.9 else Vec3(1, 0, 0)
    N = T[0].cross(up).normalized()
    out = []
    for i in range(len(path)):
        if i:
            N = N - T[i] * N.dot(T[i])
            if N.length() < 1e-5:
                N = T[i].cross(Vec3(0, 1, 0) if abs(T[i].y) < 0.9 else Vec3(1, 0, 0))
            N = N.normalized()
        B = T[i].cross(N).normalized()
        out.append((N, B))
    return out


def tube_mesh(path, radius=0.01, sides=8, radius_fn=None, caps=True):
    """أنبوب بمقطع دائري على طول مسار (مع normals ناعمة)."""
    fr = _frames(path)
    verts, norms, tris, uvs = [], [], [], []
    acc = 0.0
    for i, p in enumerate(path):
        if i:
            acc += (p - path[i - 1]).length()
        N, B = fr[i]
        r = radius_fn(i / max(1, len(path) - 1), acc) if radius_fn else radius
        for s in range(sides + 1):
            a = 2 * math.pi * s / sides
            n = N * math.cos(a) + B * math.sin(a)
            verts.append(p + n * r)
            norms.append(n)
            uvs.append((s / sides, acc * 4))
    cols = sides + 1
    for i in range(len(path) - 1):
        for s in range(sides):
            a0 = i * cols + s
            a1 = a0 + 1
            b0 = a0 + cols
            b1 = b0 + 1
            tris += [a0, a1, b0, a1, b1, b0]
    if caps:
        for end, sign in ((0, -1), (len(path) - 1, 1)):
            c = len(verts)
            a = path[min(end + 1, len(path) - 1)] - path[max(end - 1, 0)]
            t = a.normalized() * sign
            verts.append(path[end])
            norms.append(t)
            uvs.append((0, 0))
            for s in range(sides):
                i0 = end * cols + s
                tris += [c, i0, i0 + 1] if sign > 0 else [c, i0 + 1, i0]
    m = Mesh(vertices=verts, triangles=tris, normals=norms, uvs=uvs, static=True)
    _fix_winding_tube(m, verts, norms, tris)
    return m


def _fix_winding_tube(m, verts, norms, tris):
    _fix_winding(m, verts, norms, tris)


def cable(pts, radius=0.006, sag=0.1, sides=7, per=10):
    """سلك متدلّي ناعم بين نقاط التثبيت."""
    path = catmull(sag_path(pts, sag, per), 2)
    return tube_mesh(path, radius, sides)


def smooth_tube(pts, radius=0.01, sides=8, per=8):
    """أنبوب ناعم يمر بالنقاط بالضبط (بدون تدلّي إضافي)."""
    return tube_mesh(catmull(pts, per), radius, sides)


def coil(a, b, coil_r=0.018, wire_r=0.004, turns=28, sag=0.15):
    """سلك حلزوني (مثل سلك التلفون) بين نقطتين."""
    center = catmull(sag_path([a, b], sag, 12), 4)
    fr = _frames(center)
    n = len(center)
    path = []
    steps = turns * 10
    for k in range(steps + 1):
        u = k / steps * (n - 1)
        i = min(n - 2, int(u))
        f = u - i
        c = center[i] * (1 - f) + center[i + 1] * f
        N, B = fr[i]
        ang = 2 * math.pi * turns * k / steps
        path.append(c + (N * math.cos(ang) + B * math.sin(ang)) * coil_r)
    return tube_mesh(path, wire_r, 5, caps=False)


def hose(pts, radius=0.022, ribs_per_m=55, sides=12, per=10):
    """خرطوم مضلّع (Corrugated) مثل خراطيم جهاز التنفس."""
    path = catmull(pts, per * 3)

    def rf(t, s):
        return radius * (1.0 + 0.1 * math.cos(s * ribs_per_m * 2 * math.pi))
    return tube_mesh(path, radius, sides, rf)


def disc(radius=0.05, sides=24):
    """قرص مسطح (نستخدمه للظلال تحت الأشياء)."""
    verts = [Vec3(0, 0, 0)]
    uvs = [(0.5, 0.5)]
    for s in range(sides + 1):
        a = 2 * math.pi * s / sides
        verts.append(Vec3(math.cos(a) * radius, 0, math.sin(a) * radius))
        uvs.append((0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)))
    tris = []
    for s in range(sides):
        tris += [0, s + 2, s + 1]
    return Mesh(vertices=verts, triangles=tris, uvs=uvs, normals=[Vec3(0, 1, 0)] * len(verts), static=True)
