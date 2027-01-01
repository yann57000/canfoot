"""Articles maison de CanFoot (rédaction automatique, en français).

articles.json (à la racine) : {"articles": [ … ]}, le plus récent en tête. Chaque article :
  slug, date (ISO +00:00), cat, kicker, title, seo_title, chapo, img (nom du visuel dans static/articles/, sans extension, .jpg + .webp),
  img_alt, img_cap, credit, players, nations (ex. ["Sénégal", "Maroc"]), éventuellement serie / episode,
  body : blocs ["p", texte], ["h2", intertitre], ["ul", [éléments]] ; **gras** et [texte](../page.html) autorisés.
Chaque article devient une page articles/<slug>.html (version française), entre dans le sitemap
et apparaît en tête du fil d'actu (média « CanFoot »)."""
import datetime as dt
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(ROOT, "articles.json")
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            return [a for a in json.load(f).get("articles", []) if a.get("slug") and a.get("title")]
    except (OSError, ValueError):
        return []


def _e(s):
    return html.escape(s or "", quote=True)


def _md(s):
    """**gras** et [texte](lien) : liens internes vers les autres pages de CanFoot (garder le lecteur sur le site)."""
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", _e(s))
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', s)


def url(E, a):
    return E.CFG["site"] + f"articles/{a['slug']}.html"


def merge(E, news, lang):
    """Les articles maison en tête du fil, comme les autres sources (français seulement)."""
    if lang != "fr":
        return news
    arts = load()
    if not arts:
        return news
    have = {n["u"] for n in news}
    add = [{"t": a["title"], "u": url(E, a), "s": "CanFoot", "d": a["date"], "c": a.get("cat", "")} for a in arts if url(E, a) not in have]
    return sorted(add + news, key=lambda n: n["d"], reverse=True)


CSS = """<style>.art .k{font:800 12px Inter,sans-serif;letter-spacing:.1em;text-transform:uppercase;color:#1d4e89}
.art h1{font:800 34px/1.1 'Inter Tight',Inter,sans-serif;margin:8px 0 12px}.art .ch{font-size:18px;line-height:1.55;font-weight:600;color:#2c3b4f;margin:0 0 12px}
.art .mt{font-size:13px;color:#56657a;margin-bottom:14px}.art figure{margin:0 0 6px}.art figure img{display:block;width:100%;height:auto;border-radius:16px}
.art .cap{font-size:13px;color:#56657a;margin:6px 2px 18px}.art h2{margin-top:28px}.art p,.art li{font-size:17px;line-height:1.7}
.art ul.li{padding-left:20px}.art ul.li li{margin-bottom:6px}.art .ser{display:inline-block;background:#f2c14e;color:#0b2545;font:800 12px Inter,sans-serif;padding:4px 10px;border-radius:8px;margin-left:8px}</style>"""


def _date(d):
    t = dt.datetime.fromisoformat(d)
    return f"{t.day} {MOIS[t.month - 1]} {t.year}"


def build(E, lang, urls, base_out):
    if lang != "fr":
        return
    arts = load()
    if not arts:
        return
    os.makedirs(os.path.join(base_out, "articles"), exist_ok=True)
    for a in arts:
        rel = f"articles/{a['slug']}.html"
        blocks = []
        for b in a.get("body", []):
            if b[0] == "p":
                blocks.append(f"<p>{_md(b[1])}</p>")
            elif b[0] == "h2":
                blocks.append(f"<h2>{_e(b[1])}</h2>")
            elif b[0] == "ul":
                blocks.append("<ul class='li'>" + "".join(f"<li>{_md(x)}</li>" for x in b[1]) + "</ul>")
        img = a.get("img")
        fig = ""
        if img:
            fig = (f'<figure><picture><source srcset="{img}.webp" type="image/webp"><img src="{img}.jpg" alt="{_e(a.get("img_alt", a["title"]))}" width="1200" height="675"></picture></figure>'
                   + (f'<p class="cap">{_e(a.get("img_cap", ""))}{" · " + _e(a["credit"]) if a.get("credit") else ""}</p>' if a.get("img_cap") else ""))
        ser = f'<span class="ser">{_e(a["serie"])} · ép. {a.get("episode", 1)}</span>' if a.get("serie") else ""
        body = (CSS + f'<article class="art"><div class="k">{_e(a.get("kicker", "Article"))}{ser}</div><h1>{_e(a["title"])}</h1>'
                f'<p class="ch">{_e(a.get("chapo", ""))}</p><div class="mt">Par la rédaction CanFoot · {_date(a["date"])}</div>'
                f'{fig}{"".join(blocks)}<p><a href="../">← Toute l\'actu de la CAN 2027</a></p></article>')
        u = url(E, a)
        ld = [{"@type": "NewsArticle", "headline": a["title"], "description": a.get("chapo", ""), "datePublished": a["date"],
               "dateModified": a.get("updated", a["date"]), "inLanguage": "fr", "mainEntityOfPage": u,
               "author": {"@type": "Organization", "name": "CanFoot", "url": E.CFG["site"]},
               "publisher": {"@type": "Organization", "name": "CanFoot", "logo": {"@type": "ImageObject", "url": E.CFG["site"] + "icon-512.png"}},
               **({"image": [E.CFG["site"] + f"articles/{img}.jpg"]} if img else {})}]
        title = (a.get("seo_title") or a["title"]) + " | CanFoot"
        out = E.page(lang, rel, title, a.get("chapo", "")[:158], body, ld=ld)
        if img:                                          # image de partage = le visuel de l'article
            pic = E.CFG["site"] + f"articles/{img}.jpg"
            out = re.sub(r'(<meta property="og:image" content=")[^"]*', r"\g<1>" + pic, out)
            out = re.sub(r'(<meta name="twitter:image" content=")[^"]*', r"\g<1>" + pic, out)
            out = out.replace('<meta property="og:type" content="website">', '<meta property="og:type" content="article">')
        with open(os.path.join(base_out, rel), "w", encoding="utf-8") as f:
            f.write(out)
        urls.append(u)
