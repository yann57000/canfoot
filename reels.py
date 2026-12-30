"""Reels « qui accrochent » (1080x1920, 12 à 20 s) : écran choc dans les 2 premières secondes, coupes de 1 à 2 s,
barres qui se remplissent, question débat, rappel discret du lien en bio, dernière image = première (incite à revoir).
Marges libres à droite (boutons Instagram) et en bas (légende). Tout est tiré des chiffres : l'accroche est forte, jamais fausse."""
import os
import shutil
import subprocess
import tempfile

import social
from social import _font

W, H = 1080, 1920
BG, BG2, ACC = social.BG, social.BG2, social.ACC
STRIPE = social.STRIPE
PALE = (214, 224, 238)
GREEN = (30, 154, 76)
RED = (214, 40, 40)
SAFE_R = 150          # boutons j'aime / commentaires d'Instagram
SAFE_B = 330          # légende et nom du compte


def _canvas(bg=BG):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    n = len(STRIPE)
    for i, c in enumerate(STRIPE):
        d.rectangle((i * W // n, 0, (i + 1) * W // n, 16), fill=c)
    a, b = social.CFG.get("logo_txt", [social.CFG["name"], ""])
    f = _font("ExtraBold", 46)
    x = W / 2 - d.textlength(a + b, font=f) / 2
    d.text((x, 74), a, font=f, fill="white")
    d.text((x + d.textlength(a, font=f), 74), b, font=f, fill=ACC)
    return im, d


def _lines(d, text, font, width):
    words = text.replace(" %", "\u00a0%").replace(" ?", "\u00a0?").replace(" !", "\u00a0!").replace(" :", "\u00a0:").split(" ")
    out, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= width or not cur:
            cur = t
        else:
            out.append(cur)
            cur = w
    out.append(cur)
    return out


def _fit(d, text, weight, size, width, max_lines, disp=True, mini=40):
    while size > mini:
        f = _font(weight, size, disp=disp)
        ls = _lines(d, text, f, width)
        if len(ls) <= max_lines and all(d.textlength(l, font=f) <= width for l in ls):
            return f, ls
        size -= 6
    f = _font(weight, mini, disp=disp)
    return f, _lines(d, text, f, width)


def _center(d, lines, font, y, fill, lh=1.12, width=W):
    for l in lines:
        d.text((width / 2 - d.textlength(l, font=font) / 2, y), l, font=font, fill=fill)
        y += int(font.size * lh)
    return y


AREA = W - SAFE_R          # zone utile : on centre dans la partie gauche, la droite reste libre


def card(top, big, bottom="", big_col=ACC, bg=BG):
    """Écran texte plein cadre : petite ligne, énorme phrase, ligne d'explication."""
    im, d = _canvas(bg)
    wid = AREA - 120
    fb, lb = _fit(d, big, "Black", 140, wid, 4)
    ft = _font("ExtraBold", 48)
    lt = _lines(d, top, ft, wid) if top else []
    fs = _font("SemiBold", 48)
    ls = _lines(d, bottom, fs, wid) if bottom else []
    hb = len(lb) * int(fb.size * 1.12)
    tot = len(lt) * 60 + (40 if lt else 0) + hb + (50 if ls else 0) + len(ls) * 60
    y = max(220, (H - SAFE_B - tot) // 2 + 60)
    y = _center(d, lt, ft, y, PALE, 1.24, AREA) + (40 if lt else 0)
    y = _center(d, lb, fb, y, big_col, 1.12, AREA) + (50 if ls else 0)
    _center(d, ls, fs, y, "white", 1.24, AREA)
    return im


def bars(title, sub, rows, col, frac=1.0, unit=" %", vmax=100):
    """Classement en barres ; frac < 1 pour l'animation de remplissage."""
    im, d = _canvas()
    ft, lt = _fit(d, title, "Black", 96, AREA - 120, 2)
    y = _center(d, lt, ft, 220, "white", 1.12, AREA)
    fs = _font("SemiBold", 38)
    y = _center(d, _lines(d, sub, fs, AREA - 140), fs, y + 14, PALE, 1.24, AREA) + 36
    fn, fv = _font("ExtraBold", 44), _font("Black", 52, disp=True)
    R_ = W - SAFE_R
    step = 180
    y = max(y, (H - SAFE_B - step * len(rows)) // 2 + 110)
    for i, (name, v) in enumerate(rows):
        top = i == 0
        d.rounded_rectangle((60, y, R_, y + step - 22), 28, fill=ACC if top else "white")
        shown = v * frac
        t = f"{round(shown)}{unit}" if (shown >= 1 or v == 0) else ("< 1" + unit if v > 0 else "0" + unit)
        if unit == " %" and v < 100 and round(shown) >= 100:
            t = "> 99 %"
        tw = d.textlength(t, font=fv)
        nm = name
        while d.textlength(nm, font=fn) > R_ - 140 - tw - 40 and len(nm) > 4:
            nm = nm[:-2].rstrip() + "…"
        d.text((100, y + 22), nm, font=fn, fill=BG)
        d.text((R_ - 40 - tw, y + 16), t, font=fv, fill=BG if top else col)
        bw = R_ - 140
        d.rounded_rectangle((100, y + step - 70, 100 + bw, y + step - 46), 12, fill=(232, 236, 242) if not top else (248, 220, 150))
        if shown > 0:
            d.rounded_rectangle((100, y + step - 70, 100 + max(24, bw * min(shown, vmax) / vmax), y + step - 46), 12, fill=BG if top else col)
        y += step
    return im


def cta(question, link="Tous les chiffres : lien en bio", answer="Réponds en commentaire"):
    im, d = _canvas(BG2)
    fq, lq = _fit(d, question, "Black", 112, AREA - 120, 5)
    y = _center(d, lq, fq, 520, "white", 1.12, AREA) + 60
    _center(d, [answer], _font("ExtraBold", 52), y, ACC, 1.2, AREA)
    fl = _font("SemiBold", 36)
    _center(d, [link], fl, H - SAFE_B - 120, PALE, 1.2, AREA)
    return im


def animate(make, n=5, step=0.12, hold=1.8):
    """Remplissage des barres en n étapes, puis pause."""
    out = [(make(frac=(k + 1) / n), step) for k in range(n - 1)]
    return out + [(make(frac=1.0), hold)]


def render(frames, mp4):
    """frames : [(image PIL, durée en s)] -> MP4 H.264 (piste audio silencieuse, exigée par certains lecteurs)."""
    if not shutil.which("ffmpeg"):
        return False
    tmp = tempfile.mkdtemp(prefix="reel-")
    try:
        lst = []
        for i, (im, du) in enumerate(frames):
            p = os.path.join(tmp, f"{i:03d}.png")
            im.save(p)
            lst.append(f"file '{p}'\nduration {du:.3f}")
        lst.append(f"file '{os.path.join(tmp, f'{len(frames) - 1:03d}.png')}'")   # dernière image : durée prise en compte
        with open(os.path.join(tmp, "list.txt"), "w") as f:
            f.write("\n".join(lst))
        total = sum(du for _, du in frames)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(tmp, "list.txt"),
                        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-map", "0:v", "-map", "1:a", "-t", f"{total:.2f}",
                        "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                        "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", mp4], check=True, timeout=300)
        return os.path.exists(mp4)
    except Exception as ex:
        print("   reel impossible :", ex)
        return False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
