"""简化星历：算太阳、月亮与五大行星的黄经，以及上升点与宫位。

诚实说明：
- 行星用 JPL 的近似开普勒根数（适用于 1800–2050），黄经误差约 1°；
- 月亮用 Meeus 的低精度项，误差约 0.3°；
- 上升点用数值求解（扫描黄道找升起点），不做近似；
- 宫位用等宫制（Equal House），即上升点起每 30° 一宫。

1° 的误差对「星座」判断基本无影响，但在星座交界日可能差一个星座。
界面上必须标注这一点，不能假装是专业星历。
"""

from __future__ import annotations

import math
from datetime import datetime, timezone

D2R = math.pi / 180.0
R2D = 180.0 / math.pi
OBLIQUITY = 23.4392911  # J2000 黄赤交角

SIGNS = [
    ("白羊", "Aries", "♈"), ("金牛", "Taurus", "♉"), ("双子", "Gemini", "♊"),
    ("巨蟹", "Cancer", "♋"), ("狮子", "Leo", "♌"), ("处女", "Virgo", "♍"),
    ("天秤", "Libra", "♎"), ("天蝎", "Scorpio", "♏"), ("射手", "Sagittarius", "♐"),
    ("摩羯", "Capricorn", "♑"), ("水瓶", "Aquarius", "♒"), ("双鱼", "Pisces", "♓"),
]

PLANET_GLYPHS = {
    "太阳": "☉", "月亮": "☽", "水星": "☿", "金星": "♀", "火星": "♂",
    "木星": "♃", "土星": "♄", "天王星": "♅", "海王星": "♆", "冥王星": "♇",
    "上升": "ASC", "天顶": "MC",
}

# JPL 近似根数（J2000 为历元），格式：a, e, I, L, long.peri, long.node 与每世纪的变率
_ELEMENTS = {
    "水星": ((0.38709927, 0.20563593, 7.00497902, 252.25032350, 77.45779628, 48.33076593),
             (0.00000037, 0.00001906, -0.00594749, 149472.67411175, 0.16047689, -0.12534081)),
    "金星": ((0.72333566, 0.00677672, 3.39467605, 181.97909950, 131.60246718, 76.67984255),
             (0.00000390, -0.00004107, -0.00078890, 58517.81538729, 0.00268329, -0.27769418)),
    "地球": ((1.00000261, 0.01671123, -0.00001531, 100.46457166, 102.93768193, 0.0),
             (0.00000562, -0.00004392, -0.01294668, 35999.37244981, 0.32327364, 0.0)),
    "火星": ((1.52371034, 0.09339410, 1.84969142, -4.55343205, -23.94362959, 49.55953891),
             (0.00001847, 0.00007882, -0.00813131, 19140.30268499, 0.44441088, -0.29257343)),
    "木星": ((5.20288700, 0.04838624, 1.30439695, 34.39644051, 14.72847983, 100.47390909),
             (-0.00011607, -0.00013253, -0.00183714, 3034.74612775, 0.21252668, 0.20469106)),
    "土星": ((9.53667594, 0.05386179, 2.48599187, 49.95424423, 92.59887831, 113.66242448),
             (-0.00125060, -0.00050991, 0.00193609, 1222.49362201, -0.41897216, -0.28867794)),
}

# 常用城市经纬度（东经、北纬为正）
CITIES = {
    "北京": (39.9042, 116.4074), "上海": (31.2304, 121.4737), "广州": (23.1291, 113.2644),
    "深圳": (22.5431, 114.0579), "杭州": (30.2741, 120.1551), "南京": (32.0603, 118.7969),
    "成都": (30.5728, 104.0668), "重庆": (29.5630, 106.5516), "武汉": (30.5928, 114.3055),
    "西安": (34.3416, 108.9398), "苏州": (31.2989, 120.5853), "天津": (39.3434, 117.3616),
    "长沙": (28.2282, 112.9388), "郑州": (34.7466, 113.6254), "青岛": (36.0671, 120.3826),
    "沈阳": (41.8057, 123.4315), "大连": (38.9140, 121.6147), "厦门": (24.4798, 118.0894),
    "福州": (26.0745, 119.2965), "昆明": (25.0389, 102.7183), "合肥": (31.8206, 117.2272),
    "济南": (36.6512, 117.1201), "哈尔滨": (45.8038, 126.5349), "长春": (43.8171, 125.3235),
    "石家庄": (38.0428, 114.5149), "太原": (37.8706, 112.5489), "南昌": (28.6820, 115.8579),
    "贵阳": (26.6470, 106.6302), "南宁": (22.8170, 108.3665), "海口": (20.0444, 110.1999),
    "兰州": (36.0611, 103.8343), "乌鲁木齐": (43.8256, 87.6168), "呼和浩特": (40.8426, 111.7492),
    "银川": (38.4872, 106.2309), "西宁": (36.6171, 101.7782), "拉萨": (29.6520, 91.1721),
    "香港": (22.3193, 114.1694), "台北": (25.0330, 121.5654), "澳门": (22.1987, 113.5439),
    "东京": (35.6762, 139.6503), "首尔": (37.5665, 126.9780), "新加坡": (1.3521, 103.8198),
    "洛杉矶": (34.0522, -118.2437), "纽约": (40.7128, -74.0060), "伦敦": (51.5074, -0.1278),
    "巴黎": (48.8566, 2.3522), "悉尼": (-33.8688, 151.2093),
}


def julian_day(year: int, month: int, day: int, hour: float) -> float:
    """公历转儒略日（hour 为 UT 小时，可带小数）。"""
    if month <= 2:
        year -= 1
        month += 12
    a = year // 100
    b = 2 - a + a // 4
    return (
        math.floor(365.25 * (year + 4716))
        + math.floor(30.6001 * (month + 1))
        + day + b - 1524.5 + hour / 24.0
    )


def _normalize(deg: float) -> float:
    return deg % 360.0


def _kepler(m: float, e: float) -> float:
    """解开普勒方程 M = E - e sinE。"""
    e_deg = m * D2R
    e_a = e_deg
    for _ in range(12):
        delta = e_a - e * math.sin(e_a) - e_deg
        e_a -= delta / (1 - e * math.cos(e_a))
    return e_a


def _heliocentric(name: str, T: float) -> tuple[float, float, float]:
    (a0, e0, i0, l0, p0, n0), (ad, ed, idd, ld, pd, nd) = _ELEMENTS[name]
    a = a0 + ad * T
    e = e0 + ed * T
    inc = (i0 + idd * T) * D2R
    L = l0 + ld * T
    peri = p0 + pd * T
    node = n0 + nd * T

    m = _normalize(L - peri)
    E = _kepler(m, e)
    xv = a * (math.cos(E) - e)
    yv = a * math.sqrt(max(0.0, 1 - e * e)) * math.sin(E)
    v = math.atan2(yv, xv)
    r = math.hypot(xv, yv)

    w = (peri - node) * D2R
    node_r = node * D2R
    u = v + w
    x = r * (math.cos(node_r) * math.cos(u) - math.sin(node_r) * math.sin(u) * math.cos(inc))
    y = r * (math.sin(node_r) * math.cos(u) + math.cos(node_r) * math.sin(u) * math.cos(inc))
    z = r * math.sin(u) * math.sin(inc)
    return x, y, z


def _sun_longitude(T: float) -> float:
    x, y, _ = _heliocentric("地球", T)
    return _normalize(math.atan2(-y, -x) * R2D)


def _moon_longitude(T: float) -> float:
    """Meeus 低精度月亮黄经，误差约 0.3°。"""
    Lp = _normalize(218.316 + 481267.881 * T)
    Mp = _normalize(134.963 + 477198.867 * T) * D2R
    M = _normalize(357.529 + 35999.050 * T) * D2R
    Dd = _normalize(297.850 + 445267.112 * T) * D2R
    F = _normalize(93.272 + 483202.017 * T) * D2R

    lon = (
        Lp
        + 6.289 * math.sin(Mp)
        + 1.274 * math.sin(2 * Dd - Mp)
        + 0.658 * math.sin(2 * Dd)
        + 0.214 * math.sin(2 * Mp)
        - 0.186 * math.sin(M)
        - 0.114 * math.sin(2 * F)
    )
    return _normalize(lon)


def planet_longitudes(jd: float) -> dict[str, float]:
    """返回各行星的地心黄经（度）。"""
    T = (jd - 2451545.0) / 36525.0
    ex, ey, ez = _heliocentric("地球", T)

    result = {"太阳": _sun_longitude(T), "月亮": _moon_longitude(T)}
    for name in ("水星", "金星", "火星", "木星", "土星"):
        px, py, pz = _heliocentric(name, T)
        result[name] = _normalize(math.atan2(py - ey, px - ex) * R2D)
    return result


def _obliquity(T: float) -> float:
    return (23.43929111 - 0.0130042 * T - 1.64e-7 * T * T) * D2R


def _ecliptic_to_equatorial(lon_deg: float, eps: float) -> tuple[float, float]:
    lam = lon_deg * D2R
    ra = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))
    dec = math.asin(math.sin(eps) * math.sin(lam))
    return _normalize(ra * R2D), dec * R2D


def _altitude(lon_deg: float, lat: float, lst: float, eps: float) -> float:
    ra, dec = _ecliptic_to_equatorial(lon_deg, eps)
    hour_angle = (lst - ra) * D2R
    phi = lat * D2R
    delta = dec * D2R
    return math.sin(phi) * math.sin(delta) + math.cos(phi) * math.cos(delta) * math.cos(hour_angle)


def _local_sidereal_time(jd: float, lon: float) -> float:
    T = (jd - 2451545.0) / 36525.0
    gmst = 280.46061837 + 360.98564736629 * (jd - 2451545.0) + 0.000387933 * T * T - T ** 3 / 38710000.0
    return _normalize(gmst + lon)


def ascendant_and_mc(jd: float, lat: float, lon: float) -> tuple[float, float]:
    """数值求解上升点与天顶：扫描黄道，找地平线交点与子午线交点。

    比直接用 atan2 公式省事的地方是：不用纠结象限判断，也不怕极区退化。
    """
    T = (jd - 2451545.0) / 36525.0
    eps = _obliquity(T)
    lst = _local_sidereal_time(jd, lon)

    def rising(lon_deg: float) -> float:
        return _altitude(lon_deg, lat, lst, eps)

    asc = None
    step = 0.5
    prev = rising(0.0)
    lam = step
    while lam <= 360.0:
        cur = rising(lam)
        if prev <= 0.0 < cur:  # 从地平线下方升上来
            lo, hi = lam - step, lam
            for _ in range(30):
                mid = (lo + hi) / 2
                if rising(mid) < 0:
                    lo = mid
                else:
                    hi = mid
            asc = _normalize((lo + hi) / 2)
            break
        prev = cur
        lam += step

    if asc is None:  # 极端纬度兜底
        asc = _normalize(lst * 15 + 90)

    # 天顶：赤经等于恒星时的黄道点
    mc = None
    best = None
    for i in range(720):
        lon_i = i * 0.5
        ra, _ = _ecliptic_to_equatorial(lon_i, eps)
        diff = abs(((ra - lst + 180) % 360) - 180)
        if best is None or diff < best:
            best = diff
            mc = lon_i
    return asc, _normalize(mc or 0.0)


def sign_of(deg: float) -> dict:
    index = int(_normalize(deg) // 30)
    name, en, glyph = SIGNS[index]
    return {
        "index": index,
        "name": name,
        "en": en,
        "glyph": glyph,
        "degree": round(_normalize(deg) - index * 30, 1),
    }


def houses(asc: float) -> list[float]:
    """等宫制：上升点起，每 30° 一宫。"""
    return [_normalize(asc + i * 30) for i in range(12)]


def house_of(lon: float, cusps: list[float]) -> int:
    for i in range(12):
        start = cusps[i]
        end = cusps[(i + 1) % 12]
        span = (end - start) % 360
        if (lon - start) % 360 < span:
            return i + 1
    return 1


ASPECTS = [
    ("合相", 0, 8, 3),
    ("六合", 60, 5, 2),
    ("刑相", 90, 6, -2),
    ("三合", 120, 7, 3),
    ("对分", 180, 8, -3),
]


def find_aspects(points_a: dict[str, float], points_b: dict[str, float], same: bool = False) -> list[dict]:
    """计算两组点之间的相位。same=True 时是同一张盘内部（跳过自比与重复对）。"""
    names_a = list(points_a)
    names_b = list(points_b)
    out: list[dict] = []

    for i, na in enumerate(names_a):
        start = i + 1 if same else 0
        for nb in names_b[start:]:
            if na == nb:
                continue
            diff = abs(((points_a[na] - points_b[nb] + 180) % 360) - 180)
            for label, angle, orb, weight in ASPECTS:
                delta = abs(diff - angle)
                if delta <= orb:
                    out.append(
                        {
                            "a": na,
                            "b": nb,
                            "type": label,
                            "angle": angle,
                            "orb": round(delta, 1),
                            "weight": weight,
                            "strength": round(1 - delta / orb, 2),
                        }
                    )
                    break

    out.sort(key=lambda item: item["orb"])
    return out


def build_chart(
    year: int, month: int, day: int, hour: float, minute: float, tz: float, city: str
) -> dict:
    """按当地时区组装一张星盘。"""
    if city not in CITIES:
        raise KeyError(f"没有收录城市：{city}")
    lat, lon = CITIES[city]

    ut_hour = hour + minute / 60.0 - tz
    jd = julian_day(year, month, day, ut_hour)
    T = (jd - 2451545.0) / 36525.0

    planets = planet_longitudes(jd)
    asc, mc = ascendant_and_mc(jd, lat, lon)
    cusps = houses(asc)

    bodies = dict(planets)
    bodies["上升"] = asc
    bodies["天顶"] = mc

    detail = []
    for name, lon_deg in bodies.items():
        sign = sign_of(lon_deg)
        detail.append(
            {
                "name": name,
                "glyph": PLANET_GLYPHS.get(name, "?"),
                "lon": round(lon_deg, 2),
                "sign": sign["name"],
                "sign_en": sign["en"],
                "sign_glyph": sign["glyph"],
                "degree": sign["degree"],
                "house": house_of(lon_deg, cusps),
            }
        )

    return {
        "city": city,
        "lat": lat,
        "lon": lon,
        "jd": round(jd, 5),
        "bodies": {k: round(v, 2) for k, v in bodies.items()},
        "asc": round(asc, 2),
        "mc": round(mc, 2),
        "cusps": [round(c, 2) for c in cusps],
        "detail": detail,
        "big_three": {
            "sun": sign_of(planets["太阳"]),
            "moon": sign_of(planets["月亮"]),
            "rising": sign_of(asc),
        },
        "aspects": find_aspects(planets, planets, same=True),
    }


def synastry(chart_a: dict, chart_b: dict) -> dict:
    """双人合盘：交叉相位 + 一个粗略的亲密关系评分。"""
    cross = find_aspects(chart_a["bodies"], chart_b["bodies"])
    score = 50
    for item in cross:
        score += item["weight"] * item["strength"] * 2.2
    score = max(0, min(100, round(score)))

    key_pairs = ("太阳", "月亮", "金星", "火星", "上升")
    highlights = [c for c in cross if c["a"] in key_pairs and c["b"] in key_pairs][:8]

    return {
        "aspects": cross[:24],
        "highlights": highlights,
        "score": score,
        "count": len(cross),
    }
