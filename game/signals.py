"""
توليد إشارات طبية حيّة (محاكاة) لكل جهاز.

كل دالة تأخذ الزمن t بالثواني وترجع قيمة الإشارة.
الأشكال مبنية على نماذج مبسطة لكنها قريبة من الواقع:
  - ECG  : مجموع منحنيات Gaussian تمثل موجات P و Q و R و S و T
  - Pleth: موجة النبض الضوئية لجهاز SpO2 مع الثلمة ثنائية الضربة (Dicrotic notch)
  - Ventilator: ضغط وجريان لوضع التحكم بالحجم (Volume Control)
"""
import math
import random

# مكونات النبضة الطبيعية: (الزمن نسبةً لقمة R بالثانية، السعة mV، العرض)
_PQRST = [
    (-0.20, 0.15, 0.025),   # P  : انقباض الأذينين
    (-0.035, -0.12, 0.010),  # Q
    (0.0, 1.10, 0.011),    # R  : انقباض البطينين
    (0.035, -0.28, 0.011),  # S
    (0.26, 0.32, 0.050),   # T  : عودة استقطاب البطينين
]


def _g(x, mu, sigma):
    return math.exp(-((x - mu) ** 2) / (2 * sigma * sigma))


def ecg(t, hr=75.0, amp=1.0, offset=0.3):
    """تخطيط قلب طبيعي (Normal Sinus Rhythm)."""
    T = 60.0 / hr
    tau = ((t - offset) + T / 2) % T - T / 2
    v = 0.0
    for k in (-1, 0, 1):
        x = tau + k * T
        for mu, a, s in _PQRST:
            v += a * _g(x, mu, s)
    return v * amp


def r_peak_phase(t, hr=75.0, offset=0.3):
    """زمن منذ آخر قمة R (يستخدم لصوت النبض)."""
    T = 60.0 / hr
    return (t - offset) % T


def vf(t):
    """رجفان بطيني (Ventricular Fibrillation): موجات فوضوية بدون QRS."""
    a = 0.55 + 0.25 * math.sin(2 * math.pi * 0.35 * t)
    return a * (0.6 * math.sin(2 * math.pi * 5.1 * t + 0.8 * math.sin(2 * math.pi * 0.7 * t))
                + 0.35 * math.sin(2 * math.pi * 3.3 * t + 1.3)
                + 0.2 * math.sin(2 * math.pi * 7.4 * t + 0.4 * math.sin(t))) + random.gauss(0, 0.03)


def mains(t, amp=0.25, f=50.0):
    """تداخل الشبكة الكهربائية (50 هرتز بالعراق)."""
    return amp * math.sin(2 * math.pi * f * t)


def baseline(t, rr=24.0, amp=0.7):
    """انحراف خط الأساس المتزامن مع التنفس."""
    f = rr / 60.0
    return amp * math.sin(2 * math.pi * f * t) + 0.25 * amp * math.sin(2 * math.pi * f * 0.37 * t + 1)


def noise(s=0.02):
    return random.gauss(0, s)


def pleth(t, hr=75.0, amp=1.0, offset=0.3):
    """موجة النبض الضوئية (Plethysmograph) تتأخر ~0.2 ثانية عن قمة R."""
    T = 60.0 / hr
    tau = ((t - offset - 0.18) + T / 2) % T - T / 2
    v = 0.0
    for k in (-1, 0, 1):
        x = tau + k * T
        v += 1.0 * _g(x, 0.08, 0.07) + 0.35 * _g(x, 0.32, 0.08)
    return v * amp


# ------------------------------------------------------------------ جهاز التنفس
def vent_cycle(t, rr=14):
    T = 60.0 / rr
    return t % T


def vent_pressure(t, rr=14, ppeak=22, pplat=17, peep=5, ti_flow=0.8, pause=0.2):
    """ضغط المجرى الهوائي Paw (سم ماء) لوضع التحكم بالحجم."""
    c = vent_cycle(t, rr)
    if c < ti_flow:
        res = (ppeak - pplat) * min(1.0, c / 0.06)
        el = (pplat - peep) * (c / ti_flow)
        return peep + res + el
    if c < ti_flow + pause:
        return pplat + (ppeak - pplat) * math.exp(-(c - ti_flow) / 0.03)
    return peep + (pplat - peep) * math.exp(-(c - ti_flow - pause) / 0.25)


def vent_flow(t, rr=14, flow=40, exp_factor=1.0, ti_flow=0.8, pause=0.2):
    """الجريان (لتر/دقيقة): موجب للشهيق، سالب للزفير."""
    c = vent_cycle(t, rr)
    if c < ti_flow:
        return flow * min(1.0, c / 0.04)
    if c < ti_flow + pause:
        return 0.0
    return -flow * 1.6 * exp_factor * math.exp(-(c - ti_flow - pause) / 0.35)


# ------------------------------------------------------------------ مضخة التسريب
def pump_ripple(t, rate=1.0):
    """تموج الضغط الناتج عن الأصابع التمعجية (Peristaltic) للمضخة."""
    return 4 * max(0.0, math.sin(2 * math.pi * 1.2 * rate * t)) ** 3


def drop_sensor(t, period=1.6):
    """حساس القطرات: نبضة عند سقوط كل قطرة."""
    c = t % period
    return 1.0 if c < 0.06 else 0.0


def ultrasonic(t, bubbles=False):
    """حساس الهواء فوق الصوتي: سائل = إشارة عالية، هواء = هبوط."""
    v = 1.0 + noise(0.015)
    if bubbles:
        c = t % 3.0
        if 0.4 < c < 0.55 or 1.1 < c < 1.15 or 2.0 < c < 2.6:
            v = 0.15 + noise(0.02)
    return v


# ------------------------------------------------------------------ جهاز الصدمات
def defib_charge(t, tau=1.6, period=9.0, vmax=1.0):
    """جهد مكثف جهاز الصدمات أثناء الشحن: V = Vmax(1 − e^(−t/τ)) ثم تفريغ ويعيد الفحص."""
    c = t % period
    if c > period - 1.0:
        return vmax * (1 - math.exp(-(period - 1.0) / tau)) * math.exp(-(c - (period - 1.0)) / 0.05)
    return vmax * (1 - math.exp(-c / tau))


def battery_v(t, sag=0.0, period=9.0):
    """جهد البطارية: ينزل وقت الشحن، والبطارية التالفة (مقاومتها الداخلية عالية) تنزل أكثر."""
    c = t % period
    load = 1.0 if c < period - 1.0 else 0.0
    return 12.0 - load * (0.4 + sag) + noise(0.03)


def leakage(t, amp=1.0):
    """تيار التسريب (50 هرتز) المقاس بجهاز فحص السلامة الكهربائية."""
    return amp * math.sin(2 * math.pi * 50 * t) + noise(0.03 * max(amp, 0.2))


# ------------------------------------------------------------------ جهاز الضغط (NIBP)
def nibp_cuff(t, period=14.0, sys_=120.0, dia=78.0, hr=76.0):
    """ضغط الكفة بطريقة التذبذب (Oscillometric): تنتفخ فوق الانقباضي، وبعدين تفرّغ ببطء،
    والتذبذبات تكبر لحد أعلى قيمة عند الضغط المتوسط (MAP) وبعدين تصغر."""
    c = t % period
    top = sys_ + 35
    if c < 2.0:
        return top * c / 2.0
    if c > period - 1.5:
        return max(0.0, (dia - 25) * (1 - (c - (period - 1.5)) / 0.4))
    p = top - (top - (dia - 25)) * (c - 2.0) / (period - 3.5)
    mean = dia + (sys_ - dia) / 3.0
    w = (sys_ - dia) * 0.75
    amp = 5.0 * math.exp(-((p - mean) / w) ** 2)
    beat = (t % (60.0 / hr)) / (60.0 / hr)
    return p + amp * math.exp(-((beat - 0.15) / 0.07) ** 2)


# ------------------------------------------------------------------ الصدمة المتزامنة
def sync_marker(t, hr=75.0, offset=0.3):
    """علامة التزامن اللي يحطها جهاز الصدمات على كل قمة R حتى يطلق الصدمة عليها بالضبط."""
    return 1.0 if r_peak_phase(t, hr, offset) < 0.035 else 0.0


# ------------------------------------------------------------------ الكهرباء والحرارة
def mains_rms(t, outage=False):
    """جهد الكهرباء (RMS) على مأخذ الجهاز: 220 فولت، أو صفر وقت انقطاع الوطنية."""
    if outage:
        return 0.0 + noise(1.5)
    return 220 + 6 * math.sin(t * 0.7) + noise(2.0)


def device_temp(t, hot=False):
    """حرارة داخل الجهاز: طبيعية ~42، ومن ينسد الفلتر بالتراب تصعد لحد الإطفاء الحراري (80) وترجع."""
    if not hot:
        return 42 + noise(0.3)
    c = t % 24.0
    return 60 + 20 * min(1.0, c / 20.0) - (18 * (c - 20.0) / 4.0 if c > 20 else 0) + noise(0.4)


def reboot_blank(t, period=24.0):
    """الجهاز يطفي ويشتغل (Thermal Shutdown) آخر 4 ثواني من كل دورة."""
    return (t % period) > period - 4.0
