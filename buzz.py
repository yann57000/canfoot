"""Buzz-o-mètre : les sujets de la CAN 2027 repris par le plus de médias différents sur 7 jours glissants.

Même principe que le bloc « Ça buzz » de l'accueil (demand.buzz : une liste d'entités sûres, comptées par média distinct),
étendu à 7 jours, aux 3 langues du site et aux noms de personnes repris par plusieurs médias.
- Entités sûres : les 48 pays des éliminatoires (noms et surnoms), les stars et légendes du site, Patrice Motsepe, la CAN 2028.
- Noms de personnes détectés automatiquement : deux mots à majuscule, aucun mot générique (mois, « Stadium », « Host »…).
- Exclus : faits divers, décès, affaires judiciaires ; autres compétitions (U-20, U-17, CHAN, féminines) ;
  noms seuls ambigus (« Ayew ») ; sujets qui reprennent les mêmes articles qu'un sujet mieux classé.
Seuls des comptages et des titres de presse : aucune affirmation inventée.
Page buzz.html dans chaque langue ; chaque lundi à midi (Paris) : carrousel + story + reel programmés (en français)."""
import datetime as dt
import json
import os
import re
import unicodedata

import quals

PAGE = "buzz.html"
DAYS = 7
MIN_SRC = 3
DRAME = re.compile(r"d[ée]c[eè]s|\bmort[s]?\b|décéd|deuil|accident|drame|tragique|tragedy|\bdies?\b|\bdied\b|\bdeath\b|passed away|funeral|obs[eè]ques|"
                   r"agress|violence|assault|\bviol\b|rape|prison|jail|arrest|interpell|garde à vue|tribunal|court\b|justice|condamn|inculp|"
                   r"plainte|lawsuit|escroqu|fraud|scam|arnaque|enquête|investigation|police|stampede|bousculade|bless[ée]s? grave|kifo|amefariki|ajali", re.I)
OTHER_COMP = re.compile(r"\bu[ -]?(17|20|23)\b|\bchan\b|wafcon|f[ée]minin|women|wanawake|futsal|beach", re.I)
GENERIC = set("""afcon can caf fifa cup coupe nations nation africa afrique african africain africaine africains east west north south nord sud est ouest
host hosts hote hotes before after ahead despite president presidente stadium stade stadia sports sport football foot qualifiers qualification qualif
eliminatoires group groupe national nationale team equipe equipes coach selectionneur minister ministre government gouvernement league ligue champions
world mondial total energies totalenergies pamoja news live video breaking official officiel officielle announce announces confirms says said plans
readiness inspection tour venues venue the les des la le du de mr dr sir cecafa cosafa wafu ufoa unaf chan under women why how what who when top best new
big all latest report exclusive update preview review january february march april may june july august september october november december janvier
fevrier mars avril mai juin juillet aout septembre octobre novembre decembre monday tuesday wednesday thursday friday saturday sunday lundi mardi mercredi
jeudi vendredi samedi dimanche super eagles black stars lions stars cranes harambee taifa bafana fennecs pharaohs pharaons leopards elephants palancas
chipolopolo city united real fc sc club clubs road edition tournament tournoi competition kombe mataifa ya wa la na timu kufuzu uwanja mechi""".split())
NOT_PEOPLE = {"mane", "hakimi", "regragui", "ouahbi", "emerse fae", "salah", "osimhen", "pape thiaw", "nairobi", "kampala", "dar es salaam", "zanzibar"}
TX = {
    "fr": {"title": "Buzz-o-mètre CAN 2027 : les sujets dont tout le monde parle cette semaine", "kick": "Buzz-o-mètre · 7 derniers jours",
           "h1": "De quoi parle la CAN 2027 cette semaine ?", "desc": "Les sujets de la CAN 2027 repris par le plus de médias différents ces 7 derniers jours. En tête : {top}.",
           "lead": "Semaine {per} : on a compté combien de médias différents, parmi les {ns} qui ont écrit sur la CAN 2027 (en français, en anglais et en swahili), ont repris chaque sujet. Plus la barre est longue, plus le sujet a fait parler.",
           "media": "médias", "none": "Pas assez de sujets repris par plusieurs médias cette semaine.",
           "note": "Mis à jour à chaque passage du robot, sur les 7 derniers jours glissants. Les faits divers, décès et affaires judiciaires sont exclus, tout comme les autres compétitions (U-20, CHAN…). Chaque lundi, le classement de la semaine part sur notre Instagram et notre page Facebook.",
           "more": "📡 Le Buzz-o-mètre de la semaine →", "from": "du {a} au {b}"},
    "en": {"title": "AFCON 2027 Buzz-o-meter: the stories everyone is talking about this week", "kick": "Buzz-o-meter · last 7 days",
           "h1": "What is AFCON 2027 talking about this week?", "desc": "The AFCON 2027 stories covered by the most different media outlets over the last 7 days. Top of the list: {top}.",
           "lead": "Week {per}: we counted how many different outlets, out of the {ns} that wrote about AFCON 2027 (in French, English and Swahili), covered each story. The longer the bar, the bigger the buzz.",
           "media": "outlets", "none": "Not enough stories covered by several outlets this week.",
           "note": "Updated every time the robot runs, over a rolling 7 days. Crime, deaths and court cases are excluded, as are other competitions (U-20, CHAN…). Every Monday, the week's ranking goes out on our Instagram and Facebook page.",
           "more": "📡 This week's Buzz-o-meter →", "from": "from {a} to {b}"},
    "sw": {"title": "Buzz-o-meter ya AFCON 2027: habari zinazozungumzwa zaidi wiki hii", "kick": "Buzz-o-meter · siku 7 zilizopita",
           "h1": "AFCON 2027 inazungumziwa nini wiki hii?", "desc": "Habari za AFCON 2027 zilizoandikwa na vyombo vingi zaidi vya habari katika siku 7 zilizopita. Ya kwanza: {top}.",
           "lead": "Wiki ya {per}: tumehesabu ni vyombo vingapi tofauti vya habari, kati ya {ns} vilivyoandika kuhusu AFCON 2027, vimeandika kuhusu kila habari. Mstari mrefu zaidi, ndivyo habari inavyozungumzwa zaidi.",
           "media": "vyombo", "none": "Hakuna habari za kutosha wiki hii.",
           "note": "Inasasishwa kila mara, kwa siku 7 zilizopita. Habari za uhalifu, vifo na kesi za mahakama haziingizwi.",
           "more": "📡 Buzz-o-meter ya wiki →", "from": "{a} hadi {b}"},
}
MOIS = {"fr": ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
        "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "sw": ["Jan", "Feb", "Mac", "Apr", "Mei", "Jun", "Jul", "Ago", "Sep", "Okt", "Nov", "Des"]}


def _n(s):
    s = unicodedata.normalize("NFD", (s or "").lower().replace("’", "'"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return " " + re.sub(r"[^a-z0-9]+", " ", s).strip() + " "


def load_news(data_dir):
    items, seen = [], set()
    for l in ("fr", "en", "sw"):
        try:
            for n in json.load(open(os.path.join(data_dir, f"news_{l}.json"), encoding="utf-8")):
                if n["u"] not in seen:
                    seen.add(n["u"])
                    items.append({**n, "l": l})
        except (OSError, ValueError):
            pass
    return items


def _entities():
    """[(clé interne, {langue: libellé}, [motifs normalisés])] : pays, personnes connues, sujets sûrs."""
    import swahili
    ents = []
    try:
        CFG = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "site.json"), encoding="utf-8"))
    except (OSError, ValueError):
        CFG = {}
    by_flag = {c["flag"]: c for c in CFG.get("countries", [])}
    for en, (fr, fl, k) in quals.TEAMS.items():
        keys = {_n(en), _n(fr), _n(swahili.NAMES.get(en, en))}
        c = by_flag.get(fl)
        if c:
            keys |= {_n(w) for w in c["w"] if w not in NOT_PEOPLE}
        ents.append(("c:" + en, {"fr": fr, "en": en, "sw": swahili.NAMES.get(en, en)}, sorted(k_ for k_ in keys if k_.strip())))
    try:
        P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "people.json"), encoding="utf-8"))
        ppl = {p["name"] for p in P.get("stars", []) + P.get("legends", [])}
    except (OSError, ValueError):
        ppl = set()
    ppl.add("Patrice Motsepe")
    last = {}
    for p in ppl:
        last.setdefault(_n(p.split()[-1]), []).append(p)
    for p in sorted(ppl):
        keys = [_n(p)]
        s = _n(p.split()[-1])
        if len(last[s]) == 1 and len(s.strip()) >= 6 and s.strip() not in GENERIC:     # nom de famille seul, s'il est sans ambiguïté
            keys.append(s)
        ents.append(("p:" + p, {"fr": p, "en": p, "sw": p}, keys))
    ents.append(("t:can2028", {"fr": "CAN 2028", "en": "AFCON 2028", "sw": "AFCON 2028"}, [" can 2028 ", " afcon 2028 "]))
    return ents


def _people(title):
    """Noms de personnes probables : deux mots à majuscule consécutifs, aucun générique."""
    out = set()
    for m in re.finditer(r"\b([A-ZÀ-Ý][a-zà-ÿ'’-]{2,})\s+([A-ZÀ-Ý][a-zà-ÿ'’-]{2,})\b", title):
        a, b = m.group(1), m.group(2)
        if _n(a).strip() in GENERIC or _n(b).strip() in GENERIC:
            continue
        out.add(f"{a} {b}")
    return out


def topics(news, now, top=10, lang="fr"):
    since = now - dt.timedelta(days=DAYS)
    items = [n for n in news if dt.datetime.fromisoformat(n["d"]) >= since and not DRAME.search(n["t"]) and not OTHER_COMP.search(n["t"])]
    ents = _entities()
    country_words = {k.strip() for key, _, ks in ents if key.startswith("c:") for k in ks}
    hits = {}
    labels = {}
    for n in items:
        t = _n(n["t"])
        found = set()
        for key, lab, ks in sorted(ents, key=lambda x: -max(len(k) for k in x[2])):
            for k in sorted(ks, key=len, reverse=True):
                if k in t:
                    found.add(key)
                    labels[key] = lab
                    t = t.replace(k, " # ")          # « Guinée-Bissau » ne compte pas aussi pour « Guinée »
                    break
        for p in _people(n["t"]):
            k = _n(p)
            if any(w in country_words for w in k.split()) or any(k == ks for _, _, kk in ents for ks in kk):
                continue
            key = "a:" + k.strip()
            found.add(key)
            labels.setdefault(key, {"fr": p, "en": p, "sw": p})
        for key in found:
            hits.setdefault(key, []).append(n)
    rows = []
    for key, hs in hits.items():
        ns = len({h["s"] for h in hs})
        if ns < MIN_SRC:
            continue
        rows.append({"key": key, "label": labels[key], "sources": ns, "count": len(hs), "items": sorted(hs, key=lambda h: h["d"], reverse=True)})
    rows.sort(key=lambda r: (-r["sources"], -r["count"], r["key"]))
    out = []
    for r in rows:                              # un sujet qui ne fait que reprendre les articles d'un sujet mieux classé est écarté
        u = {h["u"] for h in r["items"]}
        if any(len(u & {h["u"] for h in o["items"]}) >= 0.8 * len(u) for o in out):
            continue
        if r["key"].startswith("a:") and any(r["key"][2:] in o["key"].lower() or o["key"][2:].lower() in r["key"] for o in out):
            continue
        out.append(r)
        if len(out) >= top:
            break
    for r in out:
        r["label_fr"] = r["label"]["fr"]
    return out


def period(now, lang="fr"):
    a = now - dt.timedelta(days=DAYS - 1)
    M = MOIS.get(lang, MOIS["en"])
    x = TX.get(lang, TX["en"])["from"]
    if a.month == now.month:
        return x.format(a=a.day, b=f"{now.day} {M[now.month - 1]}")
    return x.format(a=f"{a.day} {M[a.month - 1]}", b=f"{now.day} {M[now.month - 1]}")


CSS = """<style>.bz{list-style:none;margin:12px 0 0;padding:0}.bz>li{background:#fff;border-radius:14px;padding:12px 14px;margin-top:10px;box-shadow:0 1px 2px #0000000d}
.bz .t{display:flex;align-items:baseline;gap:10px}.bz .t i{font:800 15px Inter,sans-serif;font-style:normal;color:#5b6472;min-width:22px}.bz .t b{flex:1;min-width:0;font:800 18px/1.2 'Inter Tight',Inter,sans-serif;overflow-wrap:anywhere}.bz .t em{font-style:normal;font-weight:800;color:#0b2545;white-space:nowrap}
.bz u{display:block;height:8px;border-radius:4px;background:#eef0f3;margin:8px 0 6px 32px;text-decoration:none}.bz u s{display:block;height:100%;border-radius:4px;background:#1d4e89}.bz>li:first-child u s{background:#f2c14e}
.bz ul{list-style:none;margin:6px 0 0 32px;padding:0}.bz ul li{padding:3px 0;font-size:13.5px;line-height:1.35}.bz ul a{color:#151a22}.bz ul small{color:#5b6472;font-weight:700}
.bzm{font-size:13px;color:#5b6472;margin-top:16px}.bzt{display:block;background:#0b2545;color:#f2c14e!important;border-radius:14px;padding:12px 14px;margin:14px 0 0;font-weight:800;text-decoration:none}</style>"""


def teaser(lang):
    return (f'<a class="bzt" href="{PAGE}" style="display:block;background:#0b2545;color:#f2c14e;border-radius:14px;padding:12px 14px;margin:10px 0 0;'
            f'font-weight:800;text-decoration:none">{TX.get(lang, TX["en"])["more"]}</a>')


def build_page(E, lang, urls, base_out):
    news = load_news(E.DATA)
    now = E.NOW
    tp = topics(news, now, lang=lang)
    x = TX.get(lang, TX["en"])
    e = E.e
    since = now - dt.timedelta(days=DAYS)
    ns = len({n["s"] for n in news if dt.datetime.fromisoformat(n["d"]) >= since})
    mx = max((t["sources"] for t in tp), default=1)
    li = ""
    for i, t in enumerate(tp):
        its = sorted(t["items"], key=lambda h: (h["l"] != lang, h["d"]), reverse=False)
        mine = [h for h in t["items"] if h["l"] == lang][:3]
        shown = (mine + [h for h in its if h not in mine])[:3]
        hl = "".join(f'<li><small>{e(h["s"])} :</small> <a href="{e(h["u"])}" target="_blank" rel="noopener">{e(h["t"])}</a></li>' for h in shown)
        fl = quals.TEAMS.get(t["key"][2:], ("", "", ""))[1] + " " if t["key"].startswith("c:") else ""
        li += (f'<li><div class="t"><i>{i + 1}</i><b>{fl}{e(t["label"].get(lang, t["label"]["en"]))}</b><em>{t["sources"]} {x["media"]}</em></div>'
               f'<u><s style="width:{round(100 * t["sources"] / mx)}%"></s></u><ul>{hl}</ul></li>')
    body = (CSS + f'<section class="hero"><p style="margin:0;font:800 12px Inter;letter-spacing:.06em;text-transform:uppercase;color:#f2c14e">{x["kick"]}</p>'
            f'<h1 style="margin-top:6px">{x["h1"]}</h1><p>{e(x["lead"].format(per=period(now, lang), ns=ns))}</p></section>'
            + (f'<ol class="bz">{li}</ol>' if li else f'<p>{x["none"]}</p>') + f'<p class="bzm">{x["note"]}</p>')
    top = tp[0]["label"].get(lang, tp[0]["label"]["en"]) if tp else "CAN 2027"
    with open(os.path.join(base_out, PAGE), "w", encoding="utf-8") as f:
        f.write(E.page(lang, PAGE, x["title"] + " | " + E.CFG["name"], x["desc"].format(top=top), body, PAGE))
    urls.append(E.CFG["site"] + E.lang_prefix(lang) + PAGE)
    return tp


def auto(E, now=None):
    """Le lundi à partir de 11 h 30 (Paris) : visuels prêts, publication programmée à midi. Une seule fois par semaine."""
    import shutil
    import qualsim as Q
    now = now or E.NOW
    p = Q.paris(now)
    if p.weekday() != 0 or (p.hour, p.minute) < (11, 30) or p.hour >= 18:
        return
    path = os.path.join(E.DATA, Q.STATE)
    st = Q.load(path, {})
    st.setdefault("posts", [])
    wk = p.date().isoformat()
    if wk in st.setdefault("buzz_done", []):
        return
    has_ff = bool(shutil.which("ffmpeg"))
    if not has_ff and p.hour < 14:              # on attend un passage avec ffmpeg (reel), au plus tard 14 h
        return
    tp = topics(load_news(E.DATA), now)
    if len(tp) < 5:
        st["buzz_done"] = (st["buzz_done"] + [wk])[-10:]
        Q.save(path, st, indent=1)
        print("   buzz-o-mètre : pas assez de sujets cette semaine, rien à publier")
        return
    import visuels
    cards = os.path.join(E.DATA, Q.CARDS)
    os.makedirs(cards, exist_ok=True)
    for f in os.listdir(cards):                 # visuels buzz de plus de 15 jours
        m = re.match(r"buzz-(\d{4}-\d\d-\d\d)-", f)
        if m and (now.date() - dt.date.fromisoformat(m.group(1))).days > 15:
            os.remove(os.path.join(cards, f))
    slug = f"buzz-{wk}"
    files = visuels.buzz(tp, period(now), cards, slug, reel=has_ff)
    url = E.CFG["site"] + PAGE
    ig, fb, com = visuels.buzz_captions(tp, period(now), url)
    from zoneinfo import ZoneInfo
    noon = dt.datetime.combine(p.date(), dt.time(12, 0), ZoneInfo("Europe/Paris")).astimezone(dt.timezone.utc)
    t1 = Q.daytime(max(noon, (now + dt.timedelta(minutes=10)).replace(second=0, microsecond=0)))
    st["posts"] = [x for x in st["posts"] if x["not_before"] >= (now - dt.timedelta(days=10)).isoformat()]
    st["posts"].append({"id": f"{slug}-carrousel", "not_before": t1.isoformat(), "wait_url": url,
                        "carousel": [{"image": "social_special/" + os.path.basename(f)} for f in files if re.search(r"-\d\d\.jpg$", f)],
                        "story": f"social_special/{slug}-story.jpg", "ig": ig, "fb": fb, "first_comment": com})
    if any(f.endswith(".mp4") for f in files):
        st["posts"].append({"id": f"{slug}-reel", "not_before": Q.daytime(t1 + dt.timedelta(hours=4)).isoformat(), "wait_url": url,
                            "reel": f"social_special/{slug}-reel.mp4", "ig": ig})
    st["buzz_done"] = (st["buzz_done"] + [wk])[-10:]
    Q.save(path, st, indent=1)
    print(f"   buzz-o-mètre : visuels de la semaine prêts ({len(files)} fichiers), réseaux à partir de {Q.paris(t1):%d/%m %H:%M} (Paris)")
