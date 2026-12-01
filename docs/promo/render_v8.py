#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Promo v8 — vertical 720x1280 @30fps : L'EVOLUTION de SmartDownload en 6
chapitres (V1 deux boutons -> bouton unique -> 4 plateformes -> PWA ->
chatbot -> finale). Durees pilotees par voice-plan-v8.json. Charte identique
au site (ivoire + or, ecran dark). Autonome : PIL / numpy / imageio-ffmpeg.
Sortie : /tmp/promo/promo-v8-video.mp4 (video seule, son ajoute par mix_v8.py).
"""
import json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import imageio

W, H = 720, 1280
FPS = 30
D = "/tmp/promo"
FONT_DIR = f"{D}/fonts"
SITE = "smartdoawnload.vercel.app"

SCR_BG = (10, 10, 11)
SCR_CARD = (28, 24, 19)
SCR_INK = (246, 241, 228)
SCR_MUTED = (150, 142, 126)
SCR_LINE = (46, 42, 36)
GOLD = (212, 168, 67)
IVORY = (250, 248, 243)
CORAIL = (232, 90, 70)

# ---------------- plan de montage (durees voix reelles) ----------------
plan = json.load(open(f"{D}/voice-plan-v8.json"))
TAILS = {"k1": 0.8, "k2": 0.7, "k3": 0.9, "k4": 0.8, "k5": 0.9, "k6": 2.2}
VOICE_LEAD = 0.6

SCENES = []
_vstart = 0.0
for k in ("k1", "k2", "k3", "k4", "k5", "k6"):
    vd = plan[k]["dur"]
    SCENES.append((k, round(VOICE_LEAD + vd + TAILS[k], 3), round(_vstart + VOICE_LEAD, 3)))
    _vstart += VOICE_LEAD + vd + TAILS[k]
TOTAL = round(_vstart, 3)
json.dump({"total": TOTAL, "scenes": [{"key": k, "dur": d, "voice_start": s} for k, d, s in SCENES]},
          open(f"{D}/scene-plan-v8.json", "w"), indent=1)
print("plan :")
for k, d, s in SCENES:
    print(f"  {k}  scene {d:6.2f}s  voix @{s:6.2f}s")
print("total :", round(TOTAL, 2), "s")

# ----------------------------- utilitaires -----------------------------

def clamp01(x): return max(0.0, min(1.0, x))
def ease_out(x): return 1 - (1 - clamp01(x)) ** 3
def ease_in(x): return clamp01(x) ** 2

_fonts = {}
def F(size, weight="Regular"):
    key = (size, weight)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(f"{FONT_DIR}/Poppins-{weight}.ttf", size)
    return _fonts[key]

def _norm(c):
    return c if len(c) == 4 else tuple(c) + (255,)

def text_layer(s, font, color):
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    box = d.textbbox((0, 0), s, font=font)
    img = Image.new("RGBA", (max(box[2] - box[0], 1), box[3] - box[1] + 8), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((0, 4 - box[1]), s, font=font, fill=_norm(color))
    return img

def text_w(s, font):
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    box = d.textbbox((0, 0), s, font=font)
    return box[2] - box[0]

def rounded(d, box, r, **kw):
    d.rounded_rectangle(box, radius=r, **kw)

# ----------------------------- fond de page -----------------------------

BLOB1 = Image.new("RGBA", (420, 420), (0, 0, 0, 0))
rounded(ImageDraw.Draw(BLOB1), [40, 40, 380, 380], 170, fill=GOLD + (255,))
BLOB1 = BLOB1.filter(ImageFilter.GaussianBlur(60))
BLOB2 = Image.new("RGBA", (380, 380), (0, 0, 0, 0))
rounded(ImageDraw.Draw(BLOB2), [30, 30, 350, 350], 160, fill=(196, 150, 84, 255))
BLOB2 = BLOB2.filter(ImageFilter.GaussianBlur(60))
BLOB3 = Image.new("RGBA", (340, 340), (0, 0, 0, 0))
rounded(ImageDraw.Draw(BLOB3), [30, 30, 310, 310], 150, fill=(178, 140, 70, 255))
BLOB3 = BLOB3.filter(ImageFilter.GaussianBlur(60))

def alpha_img(img, alpha):
    a = img.getchannel("A").point(lambda v: int(v * alpha))
    out = img.copy()
    out.putalpha(a)
    return out

def page(t):
    img = Image.new("RGBA", (W, H), IVORY + (255,))
    img.alpha_composite(alpha_img(BLOB1, 0.13), (int(-160 + 50 * math.sin(t * 0.21)), int(-180 + 40 * math.sin(t * 0.17 + 1))))
    img.alpha_composite(alpha_img(BLOB2, 0.10), (int(W - 220 + 40 * math.sin(t * 0.14 + 2)), int(H - 420 + 36 * math.sin(t * 0.22 + 0.5))))
    img.alpha_composite(alpha_img(BLOB3, 0.12), (int(120 + 46 * math.sin(t * 0.11 + 4)), int(H - 320 + 30 * math.sin(t * 0.19 + 3))))
    return img

# ----------------------------- chapitres -----------------------------

def chapter_badge(img, num, label, p):
    """Badge de chapitre en haut : 'Chapitre N — label'."""
    a = ease_out(clamp01(p / 0.15))
    if a <= 0:
        return
    f = F(24, "Bold")
    txt = text_layer(f"Chapitre {num}", f, GOLD)
    lbl = text_layer(label, F(20, "SemiBold"), (60, 52, 40))
    chip = Image.new("RGBA", (max(txt.width, lbl.width) + 56, 76), (0, 0, 0, 0))
    rounded(ImageDraw.Draw(chip), [0, 0, chip.width - 1, chip.height - 1], 38, fill=(255, 255, 255, int(200 * a)), outline=GOLD + (int(220 * a),), width=2)
    chip.alpha_composite(txt, ((chip.width - txt.width) // 2, 8))
    chip.alpha_composite(lbl, ((chip.width - lbl.width) // 2, 40))
    y = int(-80 + (44 + 80) * a)
    img.alpha_composite(chip, ((W - chip.width) // 2, y))

# ----------------------------- ecran du telephone -----------------------------

PHONE_X, PHONE_Y, PHONE_W, PHONE_H = 84, 170, 552, 1010
RAD = 44

def phone_frame(content):
    frame = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(frame)
    rounded(d, [PHONE_X - 12, PHONE_Y - 12, PHONE_X + PHONE_W + 12, PHONE_Y + PHONE_H + 12], RAD + 10, fill=(28, 24, 20, 255))
    mask = Image.new("L", (PHONE_W, PHONE_H), 0)
    rounded(ImageDraw.Draw(mask), [0, 0, PHONE_W - 1, PHONE_H - 1], RAD - 8, fill=255)
    frame.paste(content, (PHONE_X, PHONE_Y), mask)
    return frame

def screen_base():
    img = Image.new("RGBA", (PHONE_W, PHONE_H), SCR_BG + (255,))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([10, 14, 30, 60], 10, fill=(60, 55, 45, 255))
    d.text((28, 26), "23:37", font=F(18, "Medium"), fill=SCR_INK + (235,))
    return img, d

def app_icon(size=120):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rounded(d, [0, 0, size - 1, size - 1], int(size * 0.24), fill=SCR_BG + (255,), outline=GOLD + (255,), width=3)
    cx = cy = size // 2
    s = size * 0.28
    wd = int(size * 0.07)
    d.line([(cx, cy - s), (cx, cy + s * 0.45)], fill=GOLD + (255,), width=wd)
    d.line([(cx - s * 0.62, cy - s * 0.05), (cx, cy + s * 0.55)], fill=GOLD + (255,), width=wd)
    d.line([(cx + s * 0.62, cy - s * 0.05), (cx, cy + s * 0.55)], fill=GOLD + (255,), width=wd)
    d.line([(cx - s * 0.9, cy + s * 0.85), (cx + s * 0.9, cy + s * 0.85)], fill=GOLD + (255,), width=wd)
    return img

def paste_center(base, img, cy, cx=None):
    x = (base.width - img.width) // 2 if cx is None else cx - img.width // 2
    base.alpha_composite(img, (x, int(cy - img.height / 2)))

# ----------------------------- logos plateformes (flat) -----------------------------

def logo_yt(s=64):
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rounded(d, [0, int(s * 0.14), s - 1, int(s * 0.86)], int(s * 0.2), fill=(255, 60, 50, 255))
    d.polygon([(int(s * 0.4), int(s * 0.32)), (int(s * 0.4), int(s * 0.68)), (int(s * 0.68), int(s * 0.5))], fill=(255, 255, 255, 255))
    return img

def logo_fb(s=64):
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rounded(d, [0, 0, s - 1, s - 1], int(s * 0.22), fill=(36, 100, 220, 255))
    f = F(int(s * 0.6), "Bold")
    t = text_layer("f", f, (255, 255, 255, 255))
    img.alpha_composite(t, ((s - t.width) // 2 + int(s * 0.06), (s - t.height) // 2 - int(s * 0.04)))
    return img

def logo_ig(s=64):
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rounded(d, [0, 0, s - 1, s - 1], int(s * 0.24), fill=(210, 60, 130, 255))
    cx = cy = s // 2
    m = int(s * 0.26)
    rounded(d, [cx - m, cy - m, cx + m, cy + m], int(m * 0.62), outline=(255, 255, 255, 255), width=4)
    r = int(s * 0.09)
    d.ellipse([cx + int(s * 0.13) - r, cy - int(s * 0.13) - r, cx + int(s * 0.13) + r, cy - int(s * 0.13) + r], fill=(255, 255, 255, 255))
    return img

def logo_tt(s=64):
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rounded(d, [0, 0, s - 1, s - 1], int(s * 0.22), fill=(22, 22, 26, 255))
    wd = max(3, int(s * 0.09))
    cx = int(s * 0.5)
    d.line([(cx, int(s * 0.2)), (cx, int(s * 0.78))], fill=(240, 240, 245, 255), width=wd)
    d.arc([int(s * 0.22), int(s * 0.5), cx, int(s * 0.86)], 90, 300, fill=(240, 240, 245, 255), width=wd)
    d.line([(cx, int(s * 0.2)), (int(s * 0.74), int(s * 0.3))], fill=(40, 220, 200, 255), width=wd)
    return img

# ----------------------------- scenes -----------------------------

def big_button(label, w, h=88, selected=True, scale=1.0):
    img = Image.new("RGBA", (int(w * scale), int(h * scale)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = F(int(26 * scale), "Bold")
    t = text_layer(label, f, (18, 14, 8) if selected else SCR_INK)
    fill = GOLD if selected else SCR_CARD
    rounded(d, [0, 0, img.width - 1, img.height - 1], 20, fill=fill + (255,),
            outline=(GOLD if selected else SCR_LINE) + (255,), width=2)
    img.alpha_composite(t, ((img.width - t.width) // 2, (img.height - t.height) // 2))
    return img

def scene_k1(t, p):
    """Chapitre 1 : V1 — deux options + pub avec compte a rebours."""
    img, d = screen_base()
    # barre de recherche
    rounded(d, [40, 120, PHONE_W - 40, 190], 16, fill=SCR_CARD + (255,), outline=SCR_LINE + (255,), width=2)
    d.text((60, 140), "youtu.be/hozrRYVJIyA", font=F(19), fill=SCR_MUTED + (255,))
    thumb = Image.new("RGBA", (PHONE_W - 80, 180), (30, 28, 33, 255))
    rounded(ImageDraw.Draw(thumb), [0, 0, thumb.width - 1, thumb.height - 1], 14, fill=(30, 28, 33, 255), outline=SCR_LINE + (255,), width=2)
    bx, by, bw, bh = (PHONE_W - (PHONE_W - 80)) // 2 + (PHONE_W - 80) // 2 - 34, 60, 68, 48
    ImageDraw.Draw(thumb).rounded_rectangle([bx, by, bx + bw, by + bh], 12, fill=(255, 60, 50, 255))
    ImageDraw.Draw(thumb).polygon([(bx + 24, by + 12), (bx + 24, by + bh - 12), (bx + bw - 14, by + bh // 2)], fill=(255, 255, 255, 255))
    img.alpha_composite(thumb, (40, 220))

    # deux boutons (l'ancien monde)
    b1 = big_button("Standard", (PHONE_W - 100) // 2 - 12, 76, selected=False)
    b2 = big_button("Priorite", (PHONE_W - 100) // 2 - 12, 76, selected=True)
    wob = 1.5 * math.sin(t * 3)
    img.alpha_composite(b1, (50, int(440 + wob)))
    img.alpha_composite(b2, (PHONE_W - 50 - b2.width, int(440 - wob)))

    # pub avec compte a rebours (l'attente imposee)
    ad = Image.new("RGBA", (PHONE_W - 100, 190), (0, 0, 0, 0))
    rounded(ImageDraw.Draw(ad), [0, 0, ad.width - 1, ad.height - 1], 16, fill=(52, 46, 38, 255), outline=GOLD + (255,), width=2)
    t1 = text_layer("Publicite", F(22, "SemiBold"), GOLD)
    ad.alpha_composite(t1, (24, 22))
    t2 = text_layer("Patientez...", F(20), SCR_MUTED)
    ad.alpha_composite(t2, (24, 60))
    n = 5 - int(t) % 6
    cd = text_layer(str(max(n, 0)) + "s", F(56, "Bold"), SCR_INK)
    ad.alpha_composite(cd, (ad.width - cd.width - 30, 52))
    img.alpha_composite(ad, (50, 590))

    d.text((PHONE_W // 2 - text_w("V1", F(24, "Bold")) // 2, 860), "V1", font=F(24, "Bold"), fill=SCR_MUTED + (255,))
    d.text((PHONE_W // 2 - text_w("deux options, une attente", F(18)) // 2, 900), "deux options, une attente", font=F(18), fill=SCR_MUTED + (255,))
    return phone_frame(img)

def scene_k2(t, p):
    """Chapitre 2 : les deux boutons fusionnent, la pub s'envole."""
    img, d = screen_base()
    rounded(d, [40, 120, PHONE_W - 40, 190], 16, fill=SCR_CARD + (255,), outline=SCR_LINE + (255,), width=2)
    d.text((60, 140), "youtu.be/hozrRYVJIyA", font=F(19), fill=SCR_MUTED + (255,))

    bw = (PHONE_W - 100) // 2 - 12
    b1 = big_button("Standard", bw, 76, selected=False)
    b2 = big_button("Priorite", bw, 76, selected=True)
    one = big_button("Telecharger gratuitement", PHONE_W - 100, 92, selected=True)

    if p < 0.45:
        # les deux boutons glissent l'un vers l'autre
        m = ease_out(p / 0.45)
        gap = int((1 - m) * 8)
        x1 = int(50 + m * ((PHONE_W - 50 - one.width) / 2 - 50))
        x2 = int(PHONE_W - 50 - bw - m * ((PHONE_W - 50 - one.width) / 2 - 50))
        img.alpha_composite(b1, (x1, 440 + gap))
        img.alpha_composite(b2, (x2, 440 - gap))
        # la pub s'envole
        fly = ease_in(p / 0.45)
        ad = Image.new("RGBA", (PHONE_W - 100, 190), (0, 0, 0, 0))
        rounded(ImageDraw.Draw(ad), [0, 0, ad.width - 1, ad.height - 1], 16, fill=(52, 46, 38, 255), outline=GOLD + (255,), width=2)
        ad = ad.rotate(int(fly * 40), expand=True)
        img.alpha_composite(ad, (50 + int(fly * 700), int(590 - fly * 500)))
    else:
        # un seul gros bouton + messages de liberte
        m = ease_out((p - 0.45) / 0.2)
        glow = 0.06 * math.sin(t * 2.4)
        btn = big_button("Telecharger gratuitement", PHONE_W - 100, 92, selected=True, scale=1.0 + (glow if m >= 1 else 0))
        img.alpha_composite(btn, (50, int(470 - 40 * (1 - m))))
        if m > 0.6:
            a = ease_out((m - 0.6) / 0.4)
            for i, (txt, col) in enumerate([("Gratuit.", GOLD), ("Sans inscription.", GOLD), ("Sans attente.", GOLD)]):
                tl = text_layer(txt, F(24, "Bold"), col)
                tl.putalpha(int(255 * a))
                img.alpha_composite(tl, (60 + i * 200 if i == 0 else 60, 660 + i * 44))
        d.text((PHONE_W // 2 - text_w("V2 — la simplification", F(18)) // 2, 900), "V2 — la simplification", font=F(18), fill=SCR_MUTED + (255,))
    return phone_frame(img)

def scene_k3(t, p):
    """Chapitre 3 : 4 plateformes en cascade, formats MP4/MP3."""
    img, d = screen_base()
    logos = [(logo_yt(), "YouTube"), (logo_fb(), "Facebook"), (logo_ig(), "Instagram"), (logo_tt(), "TikTok")]
    cw = (PHONE_W - 80 - 3 * 14) // 4
    for i, (lg, name) in enumerate(logos):
        a = ease_out(clamp01((p - i * 0.08) / 0.25))
        if a <= 0:
            continue
        card = Image.new("RGBA", (cw, cw + 34), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        rounded(cd, [0, 0, card.width - 1, card.height - 1], 16, fill=SCR_CARD + (255,), outline=SCR_LINE + (255,), width=2)
        s = 1.0 + 0.08 * math.sin(t * 2.2 + i)
        lgs = lg.resize((int(56 * s), int(56 * s)), Image.LANCZOS)
        card.alpha_composite(lgs, ((cw - lgs.width) // 2, 16))
        nm = text_layer(name, F(13, "SemiBold"), SCR_INK)
        card.alpha_composite(nm, ((cw - nm.width) // 2, cw - 6))
        card.putalpha(int(255 * a))
        img.alpha_composite(card, (40 + i * (cw + 14), int(140 + (1 - a) * 40)))

    # miniature + formats
    if p > 0.35:
        m = ease_out((p - 0.35) / 0.2)
        thumb = Image.new("RGBA", (PHONE_W - 80, 200), (0, 0, 0, 0))
        td = ImageDraw.Draw(thumb)
        rounded(td, [0, 0, thumb.width - 1, thumb.height - 1], 14, fill=(30, 28, 33, 255), outline=SCR_LINE + (255,), width=2)
        bx, by, bw2, bh = thumb.width // 2 - 40, 52, 80, 56
        td.rounded_rectangle([bx, by, bx + bw2, by + bh], 14, fill=(255, 60, 50, 255))
        td.polygon([(bx + 28, by + 14), (bx + 28, by + bh - 14), (bx + bw2 - 16, by + bh // 2)], fill=(255, 255, 255, 255))
        tl = text_layer("MP4 1080p   MP4 720p   MP4 360p   MP3", F(17, "SemiBold"), GOLD)
        thumb.alpha_composite(tl, ((thumb.width - tl.width) // 2, 150))
        thumb.putalpha(int(255 * m))
        img.alpha_composite(thumb, (40, int(400 + (1 - m) * 50)))

    if p > 0.6:
        a = ease_out((p - 0.6) / 0.25)
        btn = big_button("Telecharger gratuitement", PHONE_W - 100, 92, scale=1.0 + (0.04 * math.sin(t * 2.6) if a >= 1 else 0))
        btn.putalpha(int(255 * a))
        img.alpha_composite(btn, (50, int(700 + (1 - a) * 40)))
        lbl = text_layer("video ou audio — c'est ton choix", F(17), SCR_MUTED)
        lbl.putalpha(int(255 * a))
        img.alpha_composite(lbl, ((PHONE_W - lbl.width) // 2, 820))
    return phone_frame(img)

def scene_k4(t, p):
    """Chapitre 4 : installation PWA — l'icone se pose sur l'ecran d'accueil."""
    img, d = screen_base()
    d.text((PHONE_W // 2 - 40, 90), "Accueil", font=F(22, "Medium"), fill=SCR_MUTED + (255,))
    for row in range(4):
        for col in range(4):
            x, y = 60 + col * 116, 160 + row * 150
            if (row, col) == (1, 1):
                continue
            d.rounded_rectangle([x, y, x + 84, y + 84], 20, fill=(30, 28, 33, 255))
    # l'icone tombe et se pose
    drop = ease_out(clamp01(p / 0.3))
    bounce = abs(math.sin(clamp01((p - 0.3) / 0.3) * math.pi)) * 14 if p > 0.3 else 0
    y = int(-140 + drop * (310 + 140) - bounce)
    ic = app_icon(96)
    s = 1.0 + 0.05 * math.sin(t * 2.2)
    ic = ic.resize((int(96 * s), int(96 * s)), Image.LANCZOS)
    img.alpha_composite(ic, (60 + 116 - 6, y))
    if p > 0.3:
        lbl = text_layer("SmartDownload", F(14, "Medium"), SCR_INK)
        lbl.putalpha(int(255 * ease_out((p - 0.3) / 0.2)))
        img.alpha_composite(lbl, (60 + 116 + 42 - lbl.width // 2, y + 104))
    if p > 0.55:
        a = ease_out((p - 0.55) / 0.25)
        toast = Image.new("RGBA", (PHONE_W - 100, 64), (0, 0, 0, 0))
        rounded(ImageDraw.Draw(toast), [0, 0, toast.width - 1, toast.height - 1], 14, fill=(235, 230, 220, 245))
        tl = text_layer("Ajoutée à l'écran d'accueil", F(19, "SemiBold"), (20, 18, 14))
        toast.alpha_composite(tl, ((toast.width - tl.width) // 2, (toast.height - tl.height) // 2))
        toast.putalpha(int(245 * a))
        img.alpha_composite(toast, (50, int(560 + (1 - a) * 30)))
        b = big_button("Ouvrir", 200, 70)
        b.putalpha(int(255 * a))
        img.alpha_composite(b, ((PHONE_W - 200) // 2, 680))
    d.text((PHONE_W // 2 - text_w("sans store, sans compte", F(18)) // 2, 900), "sans store, sans compte", font=F(18), fill=SCR_MUTED + (255,))
    return phone_frame(img)

def chat_bubble(text, from_user=False, max_w=330):
    f = F(18, "Medium" if from_user else "Regular")
    words = text.split()
    lines, cur = [], ""
    for wd in words:
        test = (cur + " " + wd).strip()
        if text_w(test, f) > max_w - 36:
            lines.append(cur)
            cur = wd
        else:
            cur = test
    lines.append(cur)
    h = 22 + len(lines) * 26
    img = Image.new("RGBA", (max_w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fill = GOLD if from_user else SCR_CARD
    ink = (18, 14, 8) if from_user else SCR_INK
    rounded(d, [0, 0, img.width - 1, img.height - 1], 18, fill=fill + (255,))
    y = 10
    for ln in lines:
        d.text((18, y), ln, font=f, fill=ink + (255,))
        y += 26
    return img

def scene_k5(t, p):
    """Chapitre 5 : le chatbot — badge, question, reponse, galerie."""
    img, d = screen_base()
    # mini page du site
    hero = text_layer("Telecharge,", F(30, "Bold"), SCR_INK)
    img.alpha_composite(hero, (44, 110))
    hero2 = text_layer("simplement.", F(30, "Bold"), GOLD)
    img.alpha_composite(hero2, (44, 156))
    rounded(d, [40, 230, PHONE_W - 40, 290], 16, fill=SCR_CARD + (255,), outline=SCR_LINE + (255,), width=2)
    d.text((60, 248), "Colle le lien de la video...", font=F(18), fill=SCR_MUTED + (255,))

    # conversation
    if p > 0.15:
        a = ease_out((p - 0.15) / 0.2)
        q = chat_bubble("Ou est mon fichier ?", from_user=True)
        q.putalpha(int(255 * a))
        img.alpha_composite(q, (PHONE_W - q.width - 30, int(360 + (1 - a) * 30)))
    if p > 0.45:
        a = ease_out((p - 0.45) / 0.25)
        r = chat_bubble("Dans ta galerie ! Les videos vont dans Photos, le son dans Fichiers.")
        r.putalpha(int(255 * a))
        img.alpha_composite(r, (30, 470))
    # mini galerie qui apparait
    if p > 0.65:
        a = ease_out((p - 0.65) / 0.25)
        gx, gy = 30, 620
        for i in range(6):
            col = [(60, 50, 40), (70, 60, 50), (52, 46, 38), (76, 64, 50), (58, 52, 44), (66, 56, 46)][i]
            x, y = gx + (i % 3) * 100, gy + (i // 3) * 100
            tile = Image.new("RGBA", (92, 92), (0, 0, 0, 0))
            td = ImageDraw.Draw(tile)
            rounded(td, [0, 0, 91, 91], 12, fill=col + (255,), outline=SCR_LINE + (255,), width=2)
            tile.putalpha(int(255 * a))
            img.alpha_composite(tile, (x, y))
        # fleche or vers la galerie
        fl = ease_out((p - 0.65) / 0.2)
        x0, y0 = PHONE_W // 2, 470
        x1, y1 = gx + 146, gy - 12
        xa, ya = int(x0 + (x1 - x0) * fl), int(y0 + (y1 - y0) * fl)
        d.line([(x0, y0), (xa, ya)], fill=GOLD + (int(255 * fl),), width=4)
        d.ellipse([xa - 6, ya - 6, xa + 6, ya + 6], fill=GOLD + (int(255 * fl),))
        g = text_layer("Ta video est ici", F(16, "SemiBold"), GOLD)
        g.putalpha(int(255 * a))
        img.alpha_composite(g, (gx + 60, gy + 196))

    # bulle chatbot flottante + badge
    bx, by = PHONE_W - 92, PHONE_H - 110
    pulse = 1.0 + 0.06 * math.sin(t * 3)
    bub = Image.new("RGBA", (76, 76), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bub)
    bd.ellipse([0, 0, 75, 75], fill=GOLD + (255,))
    bd.line([(26, 26), (26, 46)], fill=(18, 14, 8, 255), width=5)
    bd.line([(26, 26), (46, 26)], fill=(18, 14, 8, 255), width=5)
    bd.line([(46, 26), (46, 40)], fill=(18, 14, 8, 255), width=5)
    bd.line([(46, 40), (34, 40)], fill=(18, 14, 8, 255), width=5)
    bd.line([(34, 40), (34, 50)], fill=(18, 14, 8, 255), width=5)
    bub = bub.resize((int(76 * pulse), int(76 * pulse)), Image.LANCZOS)
    img.alpha_composite(bub, (bx, by))
    badge = Image.new("RGBA", (30, 30), (0, 0, 0, 0))
    ImageDraw.Draw(badge).ellipse([0, 0, 29, 29], fill=(230, 60, 50, 255))
    bt = text_layer("1", F(17, "Bold"), (255, 255, 255, 255))
    badge.alpha_composite(bt, ((30 - bt.width) // 2, 3))
    img.alpha_composite(badge, (bx + 52, by - 8))
    return phone_frame(img)

def scene_k6(t, p):
    """Chapitre 6 : finale — frise des chapitres + logo + site."""
    img = page(t)
    # frise 1..6
    cy = 300
    total_w = 5 * 90
    x0 = (W - total_w) // 2
    done = int(clamp01(p / 0.7) * 6)
    for i in range(6):
        cx = x0 + i * 90
        active = i < done
        r = 34 if active else 26
        ov = Image.new("RGBA", (r * 2 + 8, r * 2 + 8), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.ellipse([4, 4, 4 + r * 2, 4 + r * 2], fill=GOLD + (255,) if active else (200, 190, 170, 255))
        num = text_layer(str(i + 1), F(24, "Bold"), (18, 14, 8) if active else (120, 112, 100))
        ov.alpha_composite(num, ((ov.width - num.width) // 2, (ov.height - num.height) // 2 - 2))
        img.alpha_composite(ov, (cx - r - 4, cy - r - 4))
        if i < 5:
            d = ImageDraw.Draw(img)
            d.line([(cx + r + 10, cy), (cx + 90 - r - 10, cy)], fill=(200, 190, 170, 255), width=3)
    # logo central
    pop = 1.0 + 0.05 * math.sin(t * 1.8)
    ic = app_icon(150).resize((int(150 * pop), int(150 * pop)), Image.LANCZOS)
    paste_center(img, ic, 560)
    t1 = text_layer("SmartDownload", F(46, "Bold"), (50, 42, 30))
    paste_center(img, t1, 690)
    t2 = text_layer("Telecharge, simplement.", F(26, "SemiBold"), GOLD)
    paste_center(img, t2, 750)
    if p > 0.5:
        a = ease_out((p - 0.5) / 0.3)
        t3 = text_layer(SITE, F(24, "Medium"), (90, 82, 68))
        t3.putalpha(int(255 * a))
        paste_center(img, t3, 830)
    if p > 0.7:
        a = ease_out((p - 0.7) / 0.3)
        t4 = text_layer("L'evolution continue — et ce n'est que le debut.", F(17), (120, 112, 100))
        t4.putalpha(int(255 * a))
        paste_center(img, t4, 900)
    return img

SCENE_FN = {"k1": scene_k1, "k2": scene_k2, "k3": scene_k3, "k4": scene_k4, "k5": scene_k5, "k6": scene_k6}
CHAPTERS = {"k1": (1, "Le debut"), "k2": (2, "La simplification"), "k3": (3, "Plus de plateformes"),
            "k4": (4, "Une vraie app"), "k5": (5, "L'assistant"), "k6": (6, "Et maintenant")}

# ----------------------------- rendu -----------------------------

frames = []
si = 0
t_scene = 0.0
nframes = int(TOTAL * FPS)
print(f"rendu de {nframes} images...")

# transition : balayage doux entre les scenes de telephone, fondu vers la finale
writer = imageio.get_writer(f"{D}/promo-v8-video.mp4", fps=FPS, codec="libx264",
                            quality=8, macro_block_size=1, ffmpeg_params=["-pix_fmt", "yuv420p"])

for fi in range(nframes):
    t = fi / FPS
    # scene courante (scenes consecutives, durees cumulees)
    acc = 0.0
    idx = 0
    for j, (k, d, vs) in enumerate(SCENES):
        if t < acc + d or j == len(SCENES) - 1:
            idx = j
            break
        acc += d
    k, dur, vs = SCENES[idx]
    local = t - (SCENES[idx][2] - VOICE_LEAD)
    p = clamp01(local / dur)

    if k == "k6":
        frame = SCENE_FN[k](t, p)
    else:
        frame = page(t)
        phone = SCENE_FN[k](t, p)
        # entree du telephone : glissement vertical doux au debut de chaque scene
        enter = ease_out(clamp01(local / 0.5))
        if enter < 1:
            shift = int((1 - enter) * 60)
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ov.alpha_composite(phone, (0, shift))
            ov.putalpha(int(255 * (0.4 + 0.6 * enter)))
            frame.alpha_composite(ov)
        else:
            frame.alpha_composite(phone)
        chapter_badge(frame, CHAPTERS[k][0], CHAPTERS[k][1], local)

    writer.append_data(np.asarray(frame.convert("RGB")))
    if fi % 150 == 0:
        print(f"  {fi}/{nframes}")

writer.close()
print("video OK : /tmp/promo/promo-v8-video.mp4")
