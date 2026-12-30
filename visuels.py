"""Visuels réseaux (carrousel 1080x1350, story 1080x1920, reel) : « Qui ira à la CAN ? » et Buzz-o-mètre.
Tous les textes sont générés à partir des chiffres ; langue des réseaux de CanFoot : français (site.json, social.lang).
Test :  python visuels.py <dossier>   (dessine un exemple de chaque visuel à partir des données de data/)"""
import json
import os

import quals
import qualsim as Q
import reels
import social
from social import _font

W, H = 1080, 1350
BG, BG2, ACC = social.BG, social.BG2, social.ACC
PALE = (214, 224, 238)
GREEN = (30, 154, 76)
RED = (214, 40, 40)
CARD = (17, 52, 96)
TOP, BOTTOM = 250, H - 160        # zone de contenu entre la pastille du format et le bandeau du bas
HOST = social.SITE.split("//")[1].strip("/")


def nm(t):
    return quals.name(t, "fr")


def titles(t):
    try:
        T = json.load(open(os.path.join(social.ROOT, "teams.json"), encoding="utf-8"))
    except Exception:
        return 0
    return len((T.get(Q.key(t)) or {}).get("titles") or [])


def plural(n, one, many):
    return one if n == 1 else many


# ---------------------------------------------------------------- dessin
def lines(d, text, font, width):
    return reels._lines(d, text, font, width)


def fit(d, text, weight, size, width, maxh, disp=False, lh=1.2, mini=28):
    """Plus grande taille qui tient dans la largeur ET la hauteur."""
    while size >= mini:
        f = _font(weight, size, disp)
        ls = lines(d, text, f, width)
        if len(ls) * size * lh <= maxh and all(d.textlength(l, font=f) <= width for l in ls):
            return f, ls
        size -= 4
    f = _font(weight, mini, disp)
    return f, lines(d, text, f, width)


def text(d, x, y, ls, font, fill, lh=1.2):
    for l in ls:
        d.text((x, y), l, font=font, fill=fill)
        y += int(font.size * lh)
    return y


def para(d, s, weight, size, y, maxh, fill="white", x=70, width=W - 140, disp=False, lh=1.22):
    f, ls = fit(d, s, weight, size, width, maxh, disp, lh)
    return text(d, x, y, ls, f, fill, lh)


def bar_rows(d, rows, col, y, unit=" %", vmax=100, first_gold=False):
    """rows : [(libellé, valeur)] ; jusqu'à 6 lignes de 124 px."""
    fn, fv = _font("ExtraBold", 38), _font("Black", 42, True)
    for i, (lab, v) in enumerate(rows):
        gold = first_gold and i == 0
        d.rounded_rectangle((70, y, W - 70, y + 112), 22, fill=ACC if gold else "white")
        t = Q.pct_txt(v) if unit == " %" else f"{v}{unit}"
        tw = d.textlength(t, font=fv)
        s = lab
        while d.textlength(s, font=fn) > W - 240 - tw and len(s) > 4:
            s = s[:-2].rstrip() + "…"
        d.text((100, y + 14), s, font=fn, fill=BG)
        d.text((W - 100 - tw, y + 10), t, font=fv, fill=BG if gold else col)
        d.rounded_rectangle((100, y + 72, W - 100, y + 92), 10, fill=(232, 236, 242) if not gold else (248, 220, 150))
        if v > 0:
            d.rounded_rectangle((100, y + 72, 100 + max(20, (W - 200) * min(v, vmax) / vmax), y + 92), 10, fill=BG if gold else col)
        y += 126
    return y


def bullets(d, items, y, maxh, size=44):
    for s in range(size, 26, -2):
        f = _font("SemiBold", s)
        need = sum(len(lines(d, b, f, W - 200)) * s * 1.24 + 26 for b in items)
        if need <= maxh:
            break
    for b in items:
        ls = lines(d, b, f, W - 200)
        d.ellipse((76, y + f.size * 0.36, 96, y + f.size * 0.36 + 20), fill=ACC)
        y = text(d, 120, y, ls, f, "white", 1.24) + 26
    return y


def cta_box(d, label, y=860):
    d.rounded_rectangle((70, y, W - 70, y + 150), 40, fill=ACC)
    f, ls = fit(d, label, "Black", 54, W - 220, 70, True)
    d.text((W / 2 - d.textlength(ls[0], font=f) / 2, y + 75 - f.size * 0.62), ls[0], font=f, fill=BG)


def story(src, dst):
    from PIL import Image, ImageFilter
    im = Image.open(src)
    bw = 1920 * W // H
    b = im.resize((bw, 1920)).crop(((bw - 1080) // 2, 0, (bw - 1080) // 2 + 1080, 1920)).filter(ImageFilter.GaussianBlur(40))
    b.paste(im, (0, (1920 - H) // 2))
    b.save(dst, quality=88)
    return dst


# ---------------------------------------------------------------- « Qui ira à la CAN ? » : chiffres utiles
def facts(S, mv=None):
    race = Q.in_race(S)
    danger = sorted([r for r in race if titles(r["team"]) >= 1 and r["pct"] < 50], key=lambda r: (-titles(r["team"]), r["pct"]))
    nq = len(Q.qualified(S))
    # groupe le plus serré : le plus d'incertitude cumulée
    best, gbest = -1, None
    for g, v in S["groups"].items():
        u = sum(min(r["pct"], 100 - r["pct"]) for r in v["rows"] if not r["status"])
        if u > best:
            best, gbest = u, g
    tg = S["groups"].get(gbest) if gbest else None
    places = 0
    if tg:
        places = tg["spots"] - sum(1 for r in tg["rows"] if r["status"] == "q")
    risers = [m for m in (mv or []) if m[2] > m[1]]
    return {"race": race, "danger": danger, "nq": nq, "tg": gbest, "tg_rows": [r for r in tg["rows"] if not r["status"]] if tg else [],
            "tg_places": places, "risers": risers}


def hook(S, F):
    """L'accroche la plus forte possible, mais exacte : (étiquette, équipe, phrase)."""
    if F["danger"]:
        r = F["danger"][0]
        n = titles(r["team"])
        return ("GROS NOM EN DANGER", r["team"], f"{n} {plural(n, 'CAN gagnée', 'CAN gagnées')}… mais à la CAN 2027 seulement {Q.sur100(r['pct'])}.")
    if F["race"]:
        r = F["race"][0]
        return ("LE PLUS INDÉCIS", r["team"], f"à la CAN 2027 {Q.sur100(r['pct'])}. Et les autres ?")
    if F["risers"]:
        t, a, b = F["risers"][0]
        return ("LE GRAND GAGNANT", t, f"n'y allait que {Q.sur100(a)} avant la dernière journée. Qualifié !")
    return ("C'EST FINI", None, "Les 24 qualifiés sont connus.")


def qualif(S, j, nj, out, prev=None, jprev=None, mv=None, ex=None, reel=True):
    """Écrit qualif-j<N>-01..NN.jpg, -story.jpg et -reel.mp4 dans out ; renvoie la liste des fichiers."""
    slug = f"qualif-j{j}"
    os.makedirs(out, exist_ok=True)
    for f_ in os.listdir(out):
        if f_.startswith(slug + "-"):
            os.remove(os.path.join(out, f_))
    files = []
    F = facts(S, mv)
    left, n = S["left"], "10 000"
    sub = f"Éliminatoires · après la J{j}"
    jl = nj - j

    def save(im):
        p = os.path.join(out, f"{slug}-{len(files) + 1:02d}.jpg")
        im.convert("RGB").save(p, quality=88)
        files.append(p)

    # 1. couverture
    im, d = social._frame("QUI IRA À LA CAN ?", sub)
    head = (f"On a fait jouer les {left} matchs restants {n} fois par ordinateur." if left else "Les éliminatoires sont terminés : voici le bilan.")
    para(d, head, "ExtraBold", 62, TOP + 10, 240, fill=ACC)
    lab, team, phr = hook(S, F)
    d.rounded_rectangle((70, 560, W - 70, 1010), 34, fill=CARD)
    d.text((110, 595), lab, font=_font("ExtraBold", 32), fill=ACC)
    if team:
        fb, lb = fit(d, nm(team), "Black", 104, W - 220, 130, True, 1.1)
        text(d, 110, 650, lb[:1], fb, "white")
        para(d, phr, "SemiBold", 46, 800, 190, fill=PALE, x=110, width=W - 220)
    else:
        para(d, phr, "Black", 80, 660, 300, fill="white", x=110, width=W - 220, disp=True)
    d.text((70, 1080), "Glisse pour tout voir  →", font=_font("ExtraBold", 44), fill=ACC)
    save(im)

    if ex:                                     # l'exploit, d'après nos chances calculées AVANT le match
        im, d = social._frame(f"L'EXPLOIT DE LA J{j}", sub)
        d.text((70, TOP + 10), "Personne n'y croyait…", font=_font("Black", 72, True), fill=ACC)
        y = para(d, Q.exploit_txt(ex, "fr"), "SemiBold", 50, TOP + 120, 330)
        d.rounded_rectangle((70, y + 40, W - 70, y + 330), 34, fill=CARD)
        d.text((110, y + 50), f"{ex['p']} %", font=_font("Black", 180, True), fill=ACC)
        para(d, "de chances avant le coup d'envoi", "SemiBold", 40, y + 262, 60, fill=PALE, x=110, width=W - 220)
        d.text((70, BOTTOM - 40), "Chances calculées par CanFoot avant le match.", font=_font("SemiBold", 30), fill=PALE)
        save(im)

    if F["race"]:
        # 2. les duels à suivre
        im, d = social._frame("LES DUELS À SUIVRE", sub)
        d.text((70, TOP + 10), "Sur 100 fins d'éliminatoires :", font=_font("SemiBold", 40), fill=PALE)
        d.text((70, TOP + 60), "combien de billets pour la CAN ?", font=_font("SemiBold", 40), fill=PALE)
        rows = sorted(F["race"][:6], key=lambda r: -r["pct"])
        bar_rows(d, [(f"{nm(r['team'])} (gr. {r['group']})", r["pct"]) for r in rows], BG2, TOP + 140)
        save(im)

    # 3. faits clés
    im, d = social._frame("LES FAITS CLÉS", sub)
    it = [f"{F['nq']} pays qualifiés sur 24, dont les 3 pays hôtes (Kenya, Tanzanie, Ouganda)."]
    if left:
        it.append(f"{24 - F['nq']} billets encore à prendre, {left} matchs à jouer.")
    if F["tg_rows"]:
        it.append(f"Groupe le plus serré : le groupe {F['tg']}, " + ", ".join(f"{nm(r['team'])} ({Q.pct_txt(r['pct'])})" for r in sorted(F["tg_rows"], key=lambda r: -r["pct"])) + ".")
    if F["danger"]:
        it.append("Champions d'Afrique en danger : " + ", ".join(f"{nm(r['team'])} ({Q.pct_txt(r['pct'])})" for r in F["danger"][:3]) + ".")
    safe = [r for r in F["race"] if r["pct"] >= 90]
    if safe:
        it.append("Presque au bout : " + ", ".join(f"{nm(r['team'])} ({Q.pct_txt(r['pct'])})" for r in sorted(safe, key=lambda r: -r["pct"])[:3]) + ".")
    bullets(d, it, TOP + 20, BOTTOM - TOP - 30)
    save(im)

    if mv:                                     # qui monte, qui descend
        im, d = social._frame("ÇA BOUGE !", sub)
        d.text((70, TOP + 10), f"Depuis la J{jprev}, sur 100 fins d'éliminatoires", font=_font("SemiBold", 38), fill=PALE)
        y, fn, fv = TOP + 80, _font("ExtraBold", 38), _font("Black", 42, True)
        for t, a, b in mv[:6]:
            col = GREEN if b > a else RED
            d.rounded_rectangle((70, y, W - 70, y + 112), 22, fill="white")
            s = ("▲ +" if b > a else "▼ −") + str(abs(round(b - a)))
            tw = d.textlength(s, font=fv)
            d.text((100, y + 12), nm(t), font=fn, fill=BG)
            d.text((100, y + 62), f"{round(a)} → {round(b)} fois sur 100", font=_font("SemiBold", 30), fill=(75, 86, 100))
            d.text((W - 100 - tw, y + 32), s, font=fv, fill=col)
            y += 126
        save(im)

    # 4. notre avis
    im, d = social._frame("NOTRE AVIS", sub)
    av = avis(S, F, jl)
    y = TOP + 20
    for i, s in enumerate(av):
        y = para(d, s, "SemiBold", 54, y, (BOTTOM - TOP - 60) // len(av), fill=ACC if i == 1 else "white") + 34
    save(im)

    # 5. débat
    im, d = social._frame("À TOI DE JUGER", sub)
    d.text((70, TOP + 90), "Dis-nous en", font=_font("Black", 100, True), fill="white")
    d.text((70, TOP + 200), "commentaire", font=_font("Black", 100, True), fill=ACC)
    para(d, question(F), "SemiBold", 50, TOP + 380, BOTTOM - TOP - 420)
    save(im)

    # 6. lien
    im, d = social._frame("TOUS LES PAYS", sub)
    k = len(F["race"])
    msg = (f"Les chances des {k} pays encore en course, groupe par groupe, mises à jour après chaque match." if k
           else "Les 24 qualifiés, les exploits et le bilan de notre modèle, groupe par groupe.")
    para(d, msg, "ExtraBold", 56, TOP + 60, 420)
    cta_box(d, "Tous les chiffres : lien en bio")
    save(im)

    st = story(files[0], os.path.join(out, f"{slug}-story.jpg"))
    res = files + [st]
    if reel:
        mp4 = os.path.join(out, f"{slug}-reel.mp4")
        if reels.render(qualif_frames(S, j, F, ex), mp4):
            res.append(mp4)
    return res


def avis(S, F, jl):
    out = []
    if F["tg_rows"]:
        rs = sorted(F["tg_rows"], key=lambda r: -r["pct"])
        pl = {1: "une seule place", 2: "deux places"}.get(F["tg_places"], f"{F['tg_places']} places")
        out.append(f"Pour nous, le vrai suspense est dans le groupe {F['tg']} : " + ", ".join(f"{nm(r['team'])} ({Q.pct_txt(r['pct'])})" for r in rs[:-1])
                   + f" et {nm(rs[-1]['team'])} ({Q.pct_txt(rs[-1]['pct'])}) pour {pl}." if len(rs) > 1 else
                   f"Pour nous, le vrai suspense est dans le groupe {F['tg']} : {nm(rs[0]['team'])} ({Q.pct_txt(rs[0]['pct'])}).")
    if F["danger"]:
        r = F["danger"][0]
        n = titles(r["team"])
        out.append(f"{nm(r['team'])} a gagné {n} CAN, mais ne va à la CAN 2027 que {Q.sur100(r['pct'])} : il faudra un exploit.")
    elif F["race"]:
        r = F["race"][0]
        out.append(f"{nm(r['team'])} est à pile ou face : à la CAN {Q.sur100(r['pct'])}.")
    if jl > 0:
        out.append(f"Il reste {jl} {plural(jl, 'journée', 'journées')} : rien n'est encore joué.")
    elif F["risers"]:
        t, a, b = F["risers"][0]
        out.append(f"Le grand gagnant : {nm(t)}, qui n'y allait que {Q.sur100(a)} avant la dernière journée.")
    return out or ["Les 24 qualifiés sont connus. Place à la CAN !"]


def question(F):
    if F["danger"]:
        ts = [nm(r["team"]) for r in F["danger"][:3]]
        return f"Qui va craquer ? {', '.join(ts)}… ou une surprise que notre modèle n'a pas vue venir ?"
    if F["race"]:
        ts = [nm(r["team"]) for r in F["race"][:3]]
        return f"Qui ira à la CAN ? {', '.join(ts)}… ou une surprise que notre modèle n'a pas vue venir ?"
    return "Quel qualifié peut aller au bout de la CAN 2027 ?"


def qualif_frames(S, j, F, ex=None):
    left = S["left"]
    lab, team, _ = hook(S, F)
    fr = []
    if F["danger"]:
        r = F["danger"][0]
        n = titles(r["team"])
        h1 = reels.card("", f"{nm(r['team'])} absent de la CAN 2027 ?", "")
        h2 = reels.card(f"On a joué les {left} matchs restants 10 000 fois", f"Absent {Q.sur100(100 - r['pct'])}",
                        f"malgré {n} {plural(n, 'CAN gagnée', 'CAN gagnées')}", big_col="white")
    elif F["race"]:
        r = F["race"][0]
        h1 = reels.card("", f"{nm(r['team'])} : CAN ou pas CAN ?", "")
        h2 = reels.card(f"On a joué les {left} matchs restants 10 000 fois", f"À la CAN {Q.sur100(r['pct'])}", "Et les autres ?", big_col="white")
    else:
        t = F["risers"][0][0] if F["risers"] else None
        h1 = reels.card("", "Les 24 qualifiés sont connus", "")
        h2 = reels.card("Le grand gagnant", nm(t), f"n'y allait que {Q.sur100(F['risers'][0][1])} avant la dernière journée", big_col="white") if t else None
    fr = [(h1, 1.2)] + ([(h2, 2.0)] if h2 else [])
    if F["race"]:
        rows = sorted(F["race"][:5], key=lambda r: -r["pct"])
        fr += reels.animate(lambda frac: reels.bars("QUI IRA À LA CAN ?", "Sur 100 fins d'éliminatoires : combien de billets",
                                                     [(nm(r["team"]), r["pct"]) for r in rows], reels.BG2, frac), hold=2.6)
    if ex:
        fr += [(reels.card("L'exploit de la journée", f"{ex['p']} %", "de chances avant le match…", bg=reels.BG2), 1.2),
               (reels.card("", "…et pourtant :", Q.exploit_txt(ex, "fr", short=True), big_col=ACC), 2.0)]
    if F["danger"] and len(F["danger"]) > 1:
        fr += reels.animate(lambda frac: reels.bars("CHAMPIONS EN DANGER", "Anciens vainqueurs de la CAN : chances d'y aller",
                                                     [(f"{nm(r['team'])} ({titles(r['team'])} CAN)", r["pct"]) for r in F["danger"][:5]], RED, frac))
    fr += [(reels.cta(question(F)), 2.8), (h1, 0.6)]
    return fr


def qualif_captions(S, j, nj, url, ex=None):
    """Légendes Instagram / Facebook et premier commentaire, uniquement à partir des chiffres."""
    F = facts(S)
    left, jl = S["left"], nj - j
    p = Q.pct_txt
    L = [f"🔮 QUI IRA À LA CAN 2027 ? APRÈS LA J{j} DES ÉLIMINATOIRES, ON A FAIT JOUER LES {left} MATCHS RESTANTS 10 000 FOIS PAR ORDINATEUR 🌍"
         if left else f"🔮 ÉLIMINATOIRES DE LA CAN 2027 : C'EST FINI, LES 24 QUALIFIÉS SONT CONNUS 🌍", ""]
    if left:
        L.append(f"🧮 Chaque match restant rejoué 10 000 fois selon la forme des équipes. On a compté combien de fois chaque pays décroche son billet.")
        L.append("")
    L.append(f"✅ {F['nq']} pays qualifiés sur 24" + (f", {24 - F['nq']} billets encore à prendre" if left else ""))
    if F["race"]:
        r = F["race"][0]
        L.append(f"⚖️ Le plus indécis : {nm(r['team'])}, à la CAN {Q.sur100(r['pct'])}")
    if F["danger"]:
        L.append("🚨 Champions d'Afrique en danger : " + ", ".join(f"{nm(r['team'])} ({p(r['pct'])})" for r in F["danger"][:3]))
    if F["tg_rows"] and left:
        L.append(f"🔥 Groupe le plus serré : groupe {F['tg']}")
    if ex:
        L.append(f"💥 L'exploit de la J{j} : {Q.exploit_txt(ex, 'fr', short=True)} (chances calculées avant le match)")
    if jl > 0:
        L.append(f"⏳ {jl} {plural(jl, 'journée', 'journées')} à jouer : rien n'est encore fait")
    body = "\n".join(L) + f"\n\n{question(F)} Dis-nous en commentaire 👇\n\n"
    tag = lambda t: "#" + "".join(ch for ch in nm(t).replace("-", " ").title() if ch.isalnum())
    tops = [r["team"] for r in (F["danger"][:2] + F["race"][:2])][:3]
    tags = "\n\n" + " ".join(["#CAN2027", "#AFCON2027", "#EliminatoiresCAN"] + [tag(t) for t in dict.fromkeys(tops)] + ["#FootballAfricain", "#CanFoot"])
    ig = body + f"Les chances de chaque pays sur {HOST} (lien en bio) 👆" + tags
    fb = body + "👉 Les chances de chaque pays : " + url + tags
    av = avis(S, F, jl)
    return ig, fb, av[0] + " Et toi, qui vois-tu à la CAN ? 👇"


# ---------------------------------------------------------------- Buzz-o-mètre
def buzz(tp, period, out, slug, reel=True):
    os.makedirs(out, exist_ok=True)
    files = []
    sub = "Semaine " + period
    mx = max(t["sources"] for t in tp)

    def save(im):
        p = os.path.join(out, f"{slug}-{len(files) + 1:02d}.jpg")
        im.convert("RGB").save(p, quality=88)
        files.append(p)

    im, d = social._frame("BUZZ-O-MÈTRE", sub)
    para(d, "De quoi a parlé la CAN 2027 cette semaine ?", "ExtraBold", 62, TOP + 10, 240, fill=ACC)
    d.rounded_rectangle((70, 560, W - 70, 1010), 34, fill=CARD)
    d.text((110, 595), "N°1 DE LA SEMAINE", font=_font("ExtraBold", 32), fill=ACC)
    fb, lb = fit(d, tp[0]["label_fr"], "Black", 100, W - 220, 230, True, 1.08)
    y = text(d, 110, 650, lb[:2], fb, "white", 1.08)
    para(d, f"repris par {tp[0]['sources']} médias différents. Et derrière ?", "SemiBold", 44, max(y + 20, 800), 1000 - max(y + 20, 800), fill=PALE, x=110, width=W - 220)
    d.text((70, 1080), "Glisse pour le top  →", font=_font("ExtraBold", 44), fill=ACC)
    save(im)

    for part, title in ((tp[:5], "LE TOP 5"), (tp[5:10], "DE 6 À 10")):
        if len(part) < 3:
            continue
        im, d = social._frame(title, sub)
        d.text((70, TOP + 10), "Nombre de médias qui en ont parlé", font=_font("SemiBold", 40), fill=PALE)
        fn, fv = _font("ExtraBold", 38), _font("Black", 40, True)
        y = TOP + 90
        for t in part:
            gold = t is tp[0]
            d.rounded_rectangle((70, y, W - 70, y + 112), 22, fill=ACC if gold else "white")
            v = f"{t['sources']} médias"
            tw = d.textlength(v, font=fv)
            s = t["label_fr"]
            while d.textlength(s, font=fn) > W - 240 - tw and len(s) > 4:
                s = s[:-2].rstrip() + "…"
            d.text((100, y + 14), s, font=fn, fill=BG)
            d.text((W - 100 - tw, y + 12), v, font=fv, fill=BG if gold else BG2)
            d.rounded_rectangle((100, y + 72, W - 100, y + 92), 10, fill=(232, 236, 242) if not gold else (248, 220, 150))
            d.rounded_rectangle((100, y + 72, 100 + (W - 200) * t["sources"] / mx, y + 92), 10, fill=BG if gold else BG2)
            y += 126
        save(im)

    im, d = social._frame("NOTRE AVIS", sub)
    y = para(d, f"Pour nous, la vraie info de la semaine : {tp[0]['label_fr']} est le sujet le plus repris, par {tp[0]['sources']} médias différents.",
             "SemiBold", 50, TOP + 20, 420)
    if len(tp) > 2:
        para(d, f"Derrière : {tp[1]['label_fr']} ({tp[1]['sources']} médias) et {tp[2]['label_fr']} ({tp[2]['sources']}).", "SemiBold", 50, y + 40,
             BOTTOM - y - 80, fill=ACC)
    save(im)

    im, d = social._frame("À TOI DE JUGER", sub)
    d.text((70, TOP + 90), "Dis-nous en", font=_font("Black", 100, True), fill="white")
    d.text((70, TOP + 200), "commentaire", font=_font("Black", 100, True), fill=ACC)
    para(d, f"Le sujet qui t'a le plus marqué cette semaine ? {tp[0]['label_fr']}, {tp[1]['label_fr']}… ou un autre que les médias ont oublié ?",
         "SemiBold", 50, TOP + 380, BOTTOM - TOP - 420)
    save(im)

    im, d = social._frame("LE CLASSEMENT", sub)
    para(d, "Les 10 sujets de la semaine, avec les articles de chaque média, mis à jour en continu.", "ExtraBold", 56, TOP + 60, 420)
    cta_box(d, "Tout le classement : lien en bio")
    save(im)

    st = story(files[0], os.path.join(out, f"{slug}-story.jpg"))
    res = files + [st]
    if reel:
        mp4 = os.path.join(out, f"{slug}-reel.mp4")
        if reels.render(buzz_frames(tp, period), mp4):
            res.append(mp4)
    return res


def buzz_frames(tp, period):
    t0 = tp[0]
    h1 = reels.card("", f"{t0['sources']} médias. Un seul sujet.", "")
    fr = [(h1, 1.2), (reels.card(f"La CAN 2027, semaine {period}", t0["label_fr"], "a fait parler plus que tout le reste", big_col=ACC), 1.7)]
    fr += reels.animate(lambda frac: reels.bars("LE TOP 5 DE LA SEMAINE", "Nombre de médias qui en ont parlé", [(t["label_fr"], t["sources"]) for t in tp[:5]],
                                                reels.BG2, frac, unit="", vmax=max(t["sources"] for t in tp)), hold=2.4)
    fr += [(reels.cta("Le sujet qui t'a le plus marqué ?", "Tout le classement : lien en bio"), 2.6), (h1, 0.6)]
    return fr


def buzz_captions(tp, period, url):
    med = ["🥇", "🥈", "🥉"]
    ls = "\n".join(f"{med[i]} {t['label_fr']} ({t['sources']} médias)" for i, t in enumerate(tp[:3]))
    body = (f"📡 LE BUZZ-O-MÈTRE DE LA CAN 2027 ({period.upper()}) 🌍\n\n"
            "On a compté combien de médias différents ont parlé de chaque sujet de la CAN 2027 cette semaine. Le podium :\n\n"
            f"{ls}\n\n"
            f"Le sujet qui t'a le plus marqué ? {tp[0]['label_fr']}, {tp[1]['label_fr']}… ou un autre que les médias ont oublié ? Dis-nous en commentaire 👇\n\n")
    tags = "\n\n#CAN2027 #AFCON2027 #FootballAfricain #Pamoja #CanFoot"
    return (body + f"Tout le classement sur {HOST} (lien en bio) 👆" + tags,
            body + "👉 Tout le classement : " + url + tags,
            f"Pour nous, la vraie info de la semaine, c'est {tp[0]['label_fr']} : {tp[0]['sources']} médias différents en ont parlé 🔥 "
            "Et toi, quel sujet a manqué dans ce top ? 👇")


# ---------------------------------------------------------------- test
if __name__ == "__main__":
    import datetime as dt
    import sys
    import buzz as BZ
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(social.ROOT, "_site", "social_special", "demo")
    G = json.load(open(os.path.join(social.ROOT, "data", "quals.json"), encoding="utf-8"))["groups"]
    S = Q.simulate(G)
    j, nj = Q.last_complete_journee(G), Q.n_journees(G)
    # exemple « avec tout » : faux exploit et faux mouvements, uniquement pour vérifier la mise en page (jamais publié)
    demo_ex = None
    if "--demo-ex" in sys.argv:
        for gname, jj, m in Q.all_matches(G):
            if Q.played(m) and m["hs"] > m["as"]:
                demo_ex = {"m": m, "g": gname, "j": jj, "r": 0, "p": 18, "pp": [18, 27, 55]}
                break
    mv = [(r["team"], max(0, r["pct"] - 12), r["pct"]) for r in Q.in_race(S)[:3]] + [(r["team"], min(100, r["pct"] + 9), r["pct"]) for r in Q.in_race(S)[3:5]] if "--demo-ex" in sys.argv else None
    for f in qualif(S, j, nj, out, mv=mv, jprev=j - 1 if mv else None, ex=demo_ex):
        print(f)
    ig, fb, com = qualif_captions(S, j, nj, social.SITE + Q.PAGE, ex=demo_ex)
    print(ig, "\n---\n", com)
    now = dt.datetime.now(dt.timezone.utc)
    tp = BZ.topics(BZ.load_news(os.path.join(social.ROOT, "data")), now)
    if len(tp) >= 5:
        for f in buzz(tp, BZ.period(now), out, f"buzz-{now.date().isoformat()}"):
            print(f)
        print(buzz_captions(tp, BZ.period(now), social.SITE + BZ.PAGE)[0])
