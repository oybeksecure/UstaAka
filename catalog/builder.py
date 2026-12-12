"""Darvoza konstruktori: tanlanadigan qismlar va taxminiy narx hisobi.

Konstruktor faqat ustalar doim yasaydigan qismlardan iborat, shuning uchun
yig'ilgan darvozani har qanday usta yasay oladi. Narx katalogdagi eng
o'xshash darvozadan olinadi.
"""
from urllib.parse import urlencode

SHAPES = [
    ("ikki", "Ikki qanotli", "Ikki tomonga ochiladi"),
    ("bir", "Bir qanotli", "Tor kirish uchun"),
    ("surma", "Surma", "Yon tomonga suriladi"),
]
TOPS = [("tekis", "Tekis tepa"), ("arka", "Arkali tepa")]
FRAMES = [
    ("yupqa", "40×20 mm", "Yengil va arzon"),
    ("orta", "60×40 mm", "Eng ko'p ishlatiladi"),
    ("qalin", "80×40 mm", "Og'ir va uzoq xizmat qiladi"),
]
MATERIALS = [
    ("list2", "Profil truba, list 2 mm", "Standart lazer naqshli darvoza"),
    ("list3", "Profil truba, list 3 mm", "Qalinroq list, mustahkamroq"),
    ("truba", "Faqat profil truba", "Naqshsiz, vertikal chiziqli"),
]
PATTERNS = [
    ("tekis", "Tekis list"),
    ("chiziq", "Vertikal chiziq"),
    ("romb", "Romb"),
    ("doira", "Doira"),
    ("toolqin", "To'lqin"),
    ("gul", "Gul"),
    ("yulduz", "Sakkiz qirrali yulduz"),
]
COLORS = [
    ("qora", "Qora", "#1b1d20"),
    ("jigar", "To'q jigarrang", "#4a2f20"),
    ("yashil", "To'q yashil", "#1f4a3a"),
    ("kulrang", "Kulrang", "#6b737b"),
    ("oq", "Oq", "#f1f1ee"),
    ("oltin", "Oltin patina", "#a8802f"),
]
W_RANGE, H_RANGE = (2.5, 6.0), (1.6, 2.6)

# Narxga ta'siri (nisbiy). Faqat tanlangan va o'xshash darvoza farqini sozlash uchun.
MATERIAL_K = {"truba": 0.9, "list2": 1.0, "list3": 1.12}
PATTERN_K = {"tekis": 0.9, "chiziq": 0.95, "romb": 1.0, "doira": 1.0, "toolqin": 1.05, "gul": 1.15, "yulduz": 1.15}
FRAME_K = {"yupqa": 0.95, "orta": 1.0, "qalin": 1.1}
EXTRA_WICKET, EXTRA_ARCH, SLIDING_K = 0.08, 0.06, 1.10

PATTERN_CHOICES = [("", "Belgilanmagan")] + [(k, v) for k, v in PATTERNS]
MATERIAL_CHOICES = [("", "Belgilanmagan")] + [(k, t) for k, t, _ in MATERIALS]


def config():
    return {
        "shapes": [{"key": k, "title": t, "sub": s} for k, t, s in SHAPES],
        "tops": [{"key": k, "title": t} for k, t in TOPS],
        "frames": [{"key": k, "title": t, "sub": s} for k, t, s in FRAMES],
        "materials": [{"key": k, "title": t, "sub": s} for k, t, s in MATERIALS],
        "patterns": [{"key": k, "title": t} for k, t in PATTERNS],
        "colors": [{"key": k, "title": t, "hex": h} for k, t, h in COLORS],
        "w": list(W_RANGE),
        "h": list(H_RANGE),
    }


def _pick(value, options, default):
    keys = [o[0] for o in options]
    return value if value in keys else default


def _num(value, lo, hi, default):
    try:
        v = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return default
    return round(min(max(v, lo), hi), 1)


def normalize(raw):
    cfg = {
        "shape": _pick(raw.get("shape"), SHAPES, "ikki"),
        "top": _pick(raw.get("top"), TOPS, "tekis"),
        "frame": _pick(raw.get("frame"), FRAMES, "orta"),
        "material": _pick(raw.get("material"), MATERIALS, "list2"),
        "pattern": _pick(raw.get("pattern"), PATTERNS, "gul"),
        "color": _pick(raw.get("color"), COLORS, "qora"),
        "w": _num(raw.get("w"), *W_RANGE, 3.5),
        "h": _num(raw.get("h"), *H_RANGE, 2.0),
        "wicket": str(raw.get("wicket", "")).lower() in ("1", "true", "on", "yes"),
    }
    if cfg["material"] == "truba":
        cfg["pattern"] = "chiziq"  # list bo'lmasa lazer gul ham bo'lmaydi
    return cfg


def _label(options, key):
    return next((o[1] for o in options if o[0] == key), key)


def summary(cfg):
    parts = [
        _label(SHAPES, cfg["shape"]),
        _label(TOPS, cfg["top"]).lower(),
        f"{cfg['w']:g}×{cfg['h']:g} m",
        f"ramka {_label(FRAMES, cfg['frame'])}",
        _label(MATERIALS, cfg["material"]).lower(),
        f"naqsh: {_label(PATTERNS, cfg['pattern']).lower()}",
        f"rang: {_label([(k, t) for k, t, _ in COLORS], cfg['color']).lower()}",
    ]
    if cfg["wicket"]:
        parts.append("kalitka bor")
    return ", ".join(parts)


def similarity(cfg, design):
    """0..100: lazer gul eng muhim, keyin material."""
    score = 0
    if design.build_pattern and design.build_pattern == cfg["pattern"]:
        score += 4
    if design.build_material and design.build_material == cfg["material"]:
        score += 2
    return round(score / 6 * 100)


def _round(n, up=False):
    step = 10000
    return int((-(-n // step) if up else n // step) * step)


def _design_prices(design):
    """Ustalar narxi bor bo'lsa shundan, aks holda katalog narxidan."""
    lows, highs = [], []
    for sd in design.shopdesign_set.filter(is_active=True, shop__is_active=True):
        if sd.price_from:
            lows.append(sd.price_from)
            highs.append(sd.price_to or sd.price_from)
    if lows:
        return min(lows), max(highs)
    if design.price_min:
        return design.price_min, design.price_max or design.price_min
    return None


def estimate(raw, designs):
    """designs: darvoza kategoriyasidagi nashr etilgan mahsulotlar (queryset)."""
    from django.urls import reverse

    cfg = normalize(raw)
    text = summary(cfg)
    ranked = sorted(
        ((similarity(cfg, d), d) for d in designs if (d.build_pattern or d.build_material)),
        key=lambda t: (-t[0], -(getattr(t[1], "shop_count", 0) or 0), -t[1].pk),
    )
    match, sim = (ranked[0][1], ranked[0][0]) if ranked and ranked[0][0] > 0 else (None, 0)
    out = {"ok": False, "summary": text, "cfg": cfg}

    area = round(cfg["w"] * cfg["h"], 2)
    if match:
        prices = _design_prices(match)
        base = match
    else:
        # o'xshashi yo'q: narxi bor darvozalarning o'rtachasi
        priced = [(d, p) for d in designs if (p := _design_prices(d)) and d.unit == "m2"]
        if not priced:
            out["message"] = "Narxni hisoblash uchun katalogda yetarli ma'lumot yo'q."
            return out
        prices = (
            sum(p[0] for _, p in priced) // len(priced),
            sum(p[1] for _, p in priced) // len(priced),
        )
        base = None
    if not prices:
        out["message"] = "Eng o'xshash darvozaning narxi hali kiritilmagan."
        return out

    low, high = prices
    unit_m2 = (base is None) or base.unit == "m2"
    if unit_m2:
        low, high = low * area, high * area
    k = 1.0
    ref_mat = (base.build_material if base and base.build_material else "list2")
    ref_pat = (base.build_pattern if base and base.build_pattern else None)
    k *= MATERIAL_K[cfg["material"]] / MATERIAL_K.get(ref_mat, 1.0)
    if ref_pat:
        k *= PATTERN_K[cfg["pattern"]] / PATTERN_K.get(ref_pat, 1.0)
    k *= FRAME_K[cfg["frame"]]
    if cfg["wicket"]:
        k *= 1 + EXTRA_WICKET
    if cfg["top"] == "arka":
        k *= 1 + EXTRA_ARCH
    if cfg["shape"] == "surma":
        k *= SLIDING_K
    low, high = _round(low * k), _round(high * k, up=True)
    out.update(ok=True, low=low, high=high, area=area, similarity=sim, fallback=base is None)

    design_for_order = match or (designs[0] if designs else None)
    if match:
        out["match"] = {
            "title": match.title,
            "url": reverse("design", args=[match.slug]),
            "photo": match.photo.url if match.photo else "",
            "category": match.category.slug,
            "per_piece": match.unit != "m2",
        }
    if design_for_order is not None:
        out["order_url"] = (
            reverse("design", args=[design_for_order.slug])
            + "?"
            + urlencode({"custom": text})
            + "#ustalar"
        )
    return out
