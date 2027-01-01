"""Vidéo « Le clash CanFoot » (1080x1920) : les diapos de l'article au centre, et en petite annexe deux supporters
de deux nations qui se chambrent en bulles de BD : sur le foot (vrais faits : palmarès, duels, stars) ou, pour les clashs « fun »,
sur la fierté culturelle (cuisine, musique, ambiance des supporters…) avec affection et sans stéréotype.
Jamais de moquerie sur les origines, l'ethnie, la religion, la politique, le physique, la pauvreté ; on célèbre ce que chacun aime chez lui.
Pour les formats non-clash (légende, star, info, prono), on peut prendre la femme et l'homme d'une même nation (ex. "cote-divoire-f" et "cote-divoire-h").

Les supporters sont des personnages VIRTUELS (images IA, inventés) : la vidéo Instagram affiche discrètement « Contenu généré par IA » ; la version TikTok (<slug>-reel-tiktok.mp4) ne l'affiche pas, car l'étiquette IA de TikTok est activée à la publication.

  python3 video_clash.py <slug> <script.json>

script.json : {"a": "senegal-f", "b": "maroc-h",          # les deux supporters (nation-f = elle, nation-h = lui), voir NATIONS
               "moods": {"a": "moqueur", "b": "depite"},  # facultatif : UNE expression par supporter pour toute la vidéo
               "episode": "SÉNÉGAL–MAROC" (facultatif),
               "scenes": [{"slide": 1, "who": "a", "text": "…"}, {"slide": 2, "who": "b", "text": "…"}, …]}
Mode « diapos » (demande de Yann) : {"mode": "diapos", "slide_prefix": "r", "scenes": [{"slide": 1}, {"slide": 2}, …]} : seulement les diapos,
sans supporters ni bulles. À utiliser pour les formats informatifs (info, organisation, légende, star, stars-pays, pronos) ;
automatique si aucun des deux supporters n'a encore de visage dans personnages/bulles/. Les dialogues sont réservés aux clashs et débats.
"slide" = diapo static/social_special/<slug>-0N.jpg (ou, conseillé, <slug>-r0N.jpg avec "slide_prefix": "r" : diapos reel 1080x900, texte très gros, sans zone vide) ; "who" = "a" ou "b" ; "sec" facultatif (5 s par défaut, 4,5 s minimum).
Bulles : personnages/bulles/<nation>-<f|h>[_<mood>].png (carrés, visage centré). Si l'image manque : pastille aux couleurs du pays.
Texte des bulles : une réplique parlée qui COMPLÈTE la diapo, jamais la copie du texte de la diapo.
Sortie : static/social_special/<slug>-reel.mp4 (30 i/s, H.264, sans son), fondu enchaîné de 0,6 s entre les scènes.
Cadrage « zone sûre » TikTok/Reels : tout tient dans x 110-880 et y 130-1345 (bords rognés sur les téléphones allongés,
boutons J'aime/Commentaires à droite, légende et lieu en bas).
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
FD = os.path.join(ROOT, "fonts")
W0, H0 = 1080, 1920
BG, W, GOLD = (11, 37, 69), (255, 255, 255), (242, 193, 78)
# zone sûre : diapo reel 1080x900 affichée en 960x800 pleine largeur en haut (les boutons TikTok ne couvrent que la moitié basse à droite),
# les deux supporters de part et d'autre de la bulle juste dessous, rien d'important sous y=1345
SX, SY, SW, SH = 60, 220, 960, 800
D, CY = 160, 1175
AX, BX = 145, 795            # centres des deux cercles (a à gauche, b à droite)

# nation : (nom, prénom elle, prénom lui, couleurs du maillot)
NATIONS = {
    "senegal": ("Sénégal", "Ndèye", "Alioune", [(0, 133, 63), (253, 239, 66), (227, 27, 35)]),
    "maroc": ("Maroc", "Salma", "Youssef", [(193, 39, 45), (0, 98, 51)]),
    "egypte": ("Égypte", "Nour", "Karim", [(206, 17, 38), (255, 255, 255), (20, 20, 20)]),
    "nigeria": ("Nigeria", "Chioma", "Tunde", [(0, 135, 81), (255, 255, 255)]),
    "cote-divoire": ("Côte d'Ivoire", "Aya", "Serge", [(247, 127, 0), (255, 255, 255), (0, 158, 96)]),
    "cameroun": ("Cameroun", "Manuela", "Junior", [(0, 122, 94), (206, 17, 38), (252, 209, 22)]),
    "algerie": ("Algérie", "Amel", "Yacine", [(0, 98, 51), (255, 255, 255)]),
    "kenya": ("Kenya", "Wanjiru", "Otieno", [(187, 0, 0), (20, 20, 20), (0, 102, 0)]),
    "tunisie": ("Tunisie", "Yasmine", "Hamza", [(231, 0, 19), (255, 255, 255)]),
    "zambie": ("Zambie", "Bupe", "Mulenga", [(25, 138, 0), (239, 125, 0), (20, 20, 20)]),
    "tanzanie": ("Tanzanie", "Neema", "Juma", [(30, 181, 58), (252, 209, 22), (0, 163, 221)]),
    "ouganda": ("Ouganda", "Nakato", "Mukasa", [(252, 220, 4), (20, 20, 20), (217, 0, 0)]),
}


def font(w, s):
    f = {"b": "InterDisplay-Black.otf", "x": "Inter-ExtraBold.otf", "s": "Inter-SemiBold.otf"}[w]
    p = os.path.join(FD, f)
    return ImageFont.truetype(p if os.path.exists(p) else "/usr/share/fonts/opentype/inter/" + f, s)


def wrap(d, t, ft, mw):
    lines, cur = [], ""
    for w in t.split(" "):
        s = (cur + " " + w).strip()
        if d.textlength(s, font=ft) <= mw:
            cur = s
        else:
            lines.append(cur)
            cur = w
    return lines + [cur]


def who_info(key):
    nat, sx = key.rsplit("-", 1)
    name, fe, ho, cols = NATIONS[nat]
    return {"nation": name, "prenom": fe if sx == "f" else ho, "cols": cols, "key": key}


def face(key, mood, size=400):
    for m in ([mood] if mood else []) + [None]:
        p = os.path.join(ROOT, "personnages", "bulles", f"{key}{'_' + m if m else ''}.png")
        if os.path.exists(p):
            return Image.open(p).convert("RGB").resize((size, size), Image.LANCZOS)
    info = who_info(key)                          # pastille de secours aux couleurs du pays
    im = Image.new("RGB", (size, size), info["cols"][0])
    d = ImageDraw.Draw(im)
    n = len(info["cols"])
    for i, c in enumerate(info["cols"]):
        d.rectangle([i * size // n, 0, (i + 1) * size // n, size], fill=c)
    ft = font("b", size // 2)
    d.text((size / 2, size / 2), info["prenom"][0], font=ft, fill=W if info["cols"][0] != (255, 255, 255) else BG, anchor="mm",
           stroke_width=6, stroke_fill=BG)
    return im


def circle(im, img, cx, cy, dd, ring, dim=False):
    m = Image.new("L", (dd, dd), 0)
    ImageDraw.Draw(m).ellipse([0, 0, dd - 1, dd - 1], fill=255)
    f = img.resize((dd, dd), Image.LANCZOS)
    if dim:
        f = Image.blend(f, Image.new("RGB", f.size, BG), 0.55)
    im.paste(f, (cx - dd // 2, cy - dd // 2), m)
    ImageDraw.Draw(im).ellipse([cx - dd // 2 - 4, cy - dd // 2 - 4, cx + dd // 2 + 4, cy + dd // 2 + 4], outline=ring, width=6)


def has_face(key):
    return bool(key) and os.path.exists(os.path.join(ROOT, "personnages", "bulles", f"{key}.png"))


def main(slug, script_path):
    global SX, SY
    sc = json.load(open(script_path, encoding="utf-8"))
    # mode « diapos » (demande de Yann) : pas de dialogue pour les posts informatifs (info, organisation, légende, star, pronos…)
    # ni quand les supporters n'ont pas encore de visage : seulement les diapos, plus grandes, centrées dans la zone sûre.
    diapos = sc.get("mode") == "diapos" or not (has_face(sc.get("a")) or has_face(sc.get("b")))
    if diapos:
        SX, SY = 60, 330
        P = F = {}
    else:
        P = {s: who_info(sc[s]) for s in ("a", "b")}
        F = {s: face(sc[s], sc.get("moods", {}).get(s)) for s in ("a", "b")}
    tmp = tempfile.mkdtemp()
    n, prev, last, FADE = 0, None, None, 18
    pos = {"a": (AX, CY), "b": (BX, CY)}
    for s in sc["scenes"]:
        pre = sc.get("slide_prefix", "")                # ex. "r" : diapos spéciales reel <slug>-r0N.jpg, au texte plus gros
        slide = Image.open(os.path.join(ROOT, "static", "social_special", f"{slug}-{pre}{int(s['slide']):02d}.jpg")).convert("RGB")
        sl = slide.resize((SW, SH), Image.LANCZOS)
        who = s.get("who", "a")
        text = s.get("text", "").replace(" :", "\u00a0:").replace(" ?", "\u00a0?").replace(" !", "\u00a0!")
        tmpd = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        BW = (BX - D // 2 - 24) - (AX + D // 2 + 24) - 52       # largeur utile du texte dans la bulle
        ft = font("b", 36)
        lines = wrap(tmpd, text, ft, BW)
        if len(lines) > 4:
            ft = font("b", 31)
            lines = wrap(tmpd, text, ft, BW)
        lh = int(ft.size * 1.28)
        N = int(max(float(s.get("sec", 5)), 4.5) * 30)
        for i in range(N):
            t_ = i / 30.0
            im = Image.new("RGB", (W0, H0), BG)
            im.paste(sl, (SX, SY))
            d = ImageDraw.Draw(im)
            if sc.get("episode"):
                f2 = font("x", 28)
                tw = d.textlength(sc["episode"], font=f2)
                d.rounded_rectangle([SX + SW - tw - 30, SY - 52, SX + SW, SY - 8], 10, fill=GOLD)
                d.text((SX + SW - tw - 15, SY - 46), sc["episode"], font=f2, fill=BG)
            if diapos:
                if prev is not None and i < FADE:
                    im = Image.blend(prev, im, (i + 1) / (FADE + 1))
                im.save(f"{tmp}/f{n:04d}.jpg", quality=88)
                last = im
                n += 1
                continue
            # les deux supporters : celui qui parle « pop », l'autre reste en retrait
            k = min(1.0, t_ / 0.6)
            pop = 0.7 + 0.3 * k + 0.08 * math.sin(math.pi * k) if k < 1 else 1.0
            for sd in ("a", "b"):
                cx, cy = pos[sd]
                speak = sd == who
                dd = int(D * pop) if speak else int(D * 0.72)
                circle(im, F[sd], cx, cy, dd, GOLD if speak else (90, 110, 140), dim=not speak)
                f2 = font("x", 19)
                lab = f"{P[sd]['prenom']} · {P[sd]['nation']}"
                tw = d.textlength(lab, font=f2)
                c0 = P[sd]["cols"][0]
                tc = BG if sum(c0) > 600 else W
                d.rounded_rectangle([cx - tw / 2 - 12, cy + D // 2 - 4, cx + tw / 2 + 12, cy + D // 2 + 30], 10, fill=c0 if speak else (40, 60, 90))
                d.text((cx - tw / 2, cy + D // 2 - 1), lab, font=f2, fill=tc if speak else (170, 185, 205))
            # bulle de dialogue côté de celui qui parle
            k2 = min(1.0, max(0.0, (t_ - 0.25) / 0.5))
            off = int(40 * (1 - k2) ** 2)
            h = len(lines) * lh + 40
            cy = pos[who][1]
            y0 = cy - h // 2
            fill = W if who == "a" else GOLD
            if who == "a":
                x0, x1 = AX + D // 2 + 24 + off, BX - D // 2 - 24
                d.rounded_rectangle([x0, y0, x1, y0 + h], 26, fill=fill)
                d.polygon([(x0 + 2, cy - 18), (x0 + 2, cy + 18), (x0 - 28, cy + 4)], fill=fill)
            else:
                x0, x1 = AX + D // 2 + 24, BX - D // 2 - 24 - off
                d.rounded_rectangle([x0, y0, x1, y0 + h], 26, fill=fill)
                d.polygon([(x1 - 2, cy - 18), (x1 - 2, cy + 18), (x1 + 28, cy + 4)], fill=fill)
            y = y0 + 20
            for ln in lines:
                d.text((x0 + 26, y), ln, font=ft, fill=BG)
                y += lh
            if prev is not None and i < FADE:
                im = Image.blend(prev, im, (i + 1) / (FADE + 1))
            im.save(f"{tmp}/f{n:04d}.jpg", quality=88)
            last = im
            n += 1
        prev = last
    # deux versions (demande de Yann) : <slug>-reel.mp4 avec la mention « Contenu généré par IA » (Instagram/Facebook),
    # <slug>-reel-tiktok.mp4 sans la mention (sur TikTok, l'étiquette IA est activée à la publication) ; tiktok.py prend la seconde.
    base = os.path.join(ROOT, "static", "social_special", f"{slug}-reel")
    enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-an"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", f"{tmp}/f%04d.jpg"] + enc + [base + "-tiktok.mp4"], check=True)
    ov = Image.new("RGBA", (W0, H0), (0, 0, 0, 0))
    ImageDraw.Draw(ov).text((SX + 4, SY + SH + 6), "Contenu généré par IA", font=font("s", 19), fill=(120, 138, 160))
    ov.save(f"{tmp}/ia.png")
    out = base + ".mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", f"{tmp}/f%04d.jpg", "-i", f"{tmp}/ia.png",
                    "-filter_complex", "[0][1]overlay=0:0"] + enc + [out], check=True)
    shutil.rmtree(tmp)
    print(out, n / 30, "s")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
