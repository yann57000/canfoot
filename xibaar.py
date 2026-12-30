"""Encadré « L'actu du foot sénégalais et gambien sur XibaarFoot » (accueil, page Sénégal, fiches des Lions).

Les derniers articles maison de XibaarFoot sont lus dans son dépôt public (robot/articles.json) à chaque passage
et gardés dans data/xibaar.json, pour que l'encadré reste rempli si la lecture échoue ou en mode hors ligne.
Tous les liens portent utm_source=canfoot pour mesurer, côté XibaarFoot, les visites envoyées par CanFoot.
"""
import html
import json
import os
import urllib.request

SRC = "https://raw.githubusercontent.com/yann57000/xibaarfoot/main/robot/articles.json"
SITE = "https://xibaarfoot.live/"
KEEP = 6
ART = []

T = {
    "fr": {"h": "L'actu du foot sénégalais et gambien", "sub": "Lions, Ligue 1 sénégalaise, Sénégalais d'Europe, Scorpions de Gambie : tout est sur XibaarFoot, notre site frère.",
           "links": [("🏆", "Ligue 1 sénégalaise : classement", "ligue1-classement.html"), ("📅", "Ligue 1 : calendrier et résultats", "ligue1.html"),
                     ("🌍", "Les Lions en Europe", "senegalais-europe.html"), ("🇬🇲", "Le foot gambien (en anglais)", "gambia/")],
           "more": "Toute l'actu sur XibaarFoot →", "lang": ""},
    "en": {"h": "Senegal and Gambia football news", "sub": "The Scorpions, the Gambian leagues, the Lions of Teranga and Senegal's Ligue 1: all on XibaarFoot, our sister site.",
           "links": [("🇬🇲", "Gambian football news", "gambia/"), ("🏆", "Gambia league tables", "gambia/league.html"), ("🦂", "The Scorpions", "gambia/scorpions.html"),
                     ("🇸🇳", "Senegal Ligue 1 table (in French)", "ligue1-classement.html")],
           "more": "More on XibaarFoot →", "lang": " (in French)"},
    "sw": {"h": "Habari za soka la Senegal na Gambia", "sub": "Scorpions, ligi za Gambia, Simba wa Teranga na Ligue 1 ya Senegal: kila kitu kwenye XibaarFoot, tovuti yetu dada.",
           "links": [("🇬🇲", "Habari za soka la Gambia (Kiingereza)", "gambia/"), ("🏆", "Msimamo wa ligi ya Gambia", "gambia/league.html"),
                     ("🇸🇳", "Msimamo wa Ligue 1 ya Senegal (Kifaransa)", "ligue1-classement.html")],
           "more": "Zaidi kwenye XibaarFoot →", "lang": " (Kifaransa)"},
}
CSS = ("<style>.xb{background:#00592a;color:#fff;border-radius:16px;padding:14px 16px;margin:16px 0}.xb h2{margin:0 0 4px;font-size:19px;color:#fdef42}.xb p{margin:0 0 10px;color:#d8eadf;font-size:14px}"
       ".xb a{color:#fff;text-decoration:none}.xb .xa{display:flex;gap:10px;align-items:center;padding:8px 0;border-top:1px solid #ffffff26}.xb .xa img{width:84px;height:47px;object-fit:cover;border-radius:8px;flex:none;background:#0b3d1f}"
       ".xb .xa b{font-size:15px;line-height:1.3}.xb .xa small{display:block;color:#fdef42;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;margin-bottom:2px}"
       ".xb .xl{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}.xb .xl a{background:#ffffff1f;border-radius:99px;padding:6px 11px;font-size:13px;font-weight:600}"
       ".xb .xm{display:inline-block;margin-top:10px;background:#fdef42;color:#13201a;font-weight:800;border-radius:10px;padding:8px 12px}</style>")


def update(data_dir, offline, ua):
    """Derniers articles maison de XibaarFoot (cache data/xibaar.json)."""
    path = os.path.join(data_dir, "xibaar.json")
    try:
        cur = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        cur = []
    if not offline:
        try:
            req = urllib.request.Request(SRC, headers={"User-Agent": ua})
            raw = json.loads(urllib.request.urlopen(req, timeout=20).read())
            arts = sorted(raw.get("articles", []), key=lambda a: a.get("date", ""), reverse=True)[:KEEP]
            new = [{"slug": a["slug"], "title": a["title"], "cat": a.get("cat", ""), "img": a.get("img", ""), "date": a.get("date", "")} for a in arts if a.get("slug") and a.get("title")]
            if new:
                cur = new
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(cur, f, ensure_ascii=False, indent=1)
        except Exception as ex:
            print("   xibaar :", repr(ex)[:160])
    ART[:] = cur
    return cur


def url(rel, place):
    sep = "&" if "?" in rel else "?"
    return f"{SITE}{rel}{sep}utm_source=canfoot&utm_medium=referral&utm_campaign={place}"


def block(lang, place, n=3):
    """place : accueil, senegal, star… (sert au suivi des visites)."""
    x = T.get(lang, T["en"])
    e = lambda s: html.escape(str(s), quote=True)
    arts = "".join(
        f'<a class="xa" href="{e(url("articles/" + a["slug"] + ".html", place))}" target="_blank" rel="noopener">'
        + (f'<img src="{SITE}articles/{e(a["img"])}.webp" alt="" loading="lazy" onerror="this.remove()">' if a.get("img") else "")
        + f'<span><small>{e(a["cat"])}{e(x["lang"])}</small><b>{e(a["title"])}</b></span></a>'
        for a in ART[:n])
    links = "".join(f'<a href="{e(url(r, place))}" target="_blank" rel="noopener">{i} {e(t)}</a>' for i, t, r in x["links"])
    return (CSS + f'<section class="xb"><h2>{e(x["h"])}</h2><p>{e(x["sub"])}</p>{arts}<div class="xl">{links}</div>'
            f'<a class="xm" href="{e(url("", place))}" target="_blank" rel="noopener">{e(x["more"])}</a></section>')
