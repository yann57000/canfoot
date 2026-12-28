"""Éliminatoires de la CAN 2027 : classements, matchs et buteurs des 12 groupes.

Source : les pages Wikipédia (en anglais) des groupes, mises à jour par des bénévoles juste après les matchs.
Le robot les relit au plus une fois par heure et garde le résultat dans data/quals.json.
"""
import datetime as dt
import html
import json
import os
import re
import urllib.request

GROUPS = "ABCDEFGHIJKL"
URL = "https://en.wikipedia.org/api/rest_v1/page/html/2027_Africa_Cup_of_Nations_qualification_Group_{}"
WIKI = "https://en.wikipedia.org/wiki/2027_Africa_Cup_of_Nations_qualification_Group_{}"
UA = "CanFootBot/1.0 (https://canfoot.live; xibaarfoot@gmail.com)"

# nom anglais -> (français, drapeau, clé de fiche pays sur le site si elle existe)
TEAMS = {
    "Algeria": ("Algérie", "🇩🇿", "dz"), "Angola": ("Angola", "🇦🇴", "ao"), "Benin": ("Bénin", "🇧🇯", "bj"),
    "Botswana": ("Botswana", "🇧🇼", ""), "Burkina Faso": ("Burkina Faso", "🇧🇫", "bf"), "Burundi": ("Burundi", "🇧🇮", ""),
    "Cameroon": ("Cameroun", "🇨🇲", "cm"), "Cape Verde": ("Cap-Vert", "🇨🇻", "cv"),
    "Central African Republic": ("Centrafrique", "🇨🇫", ""), "Comoros": ("Comores", "🇰🇲", ""), "Congo": ("Congo", "🇨🇬", ""),
    "DR Congo": ("RD Congo", "🇨🇩", "cd"), "Egypt": ("Égypte", "🇪🇬", "eg"), "Equatorial Guinea": ("Guinée équatoriale", "🇬🇶", ""),
    "Eritrea": ("Érythrée", "🇪🇷", ""), "Ethiopia": ("Éthiopie", "🇪🇹", ""), "Gabon": ("Gabon", "🇬🇦", "ga"),
    "Gambia": ("Gambie", "🇬🇲", ""), "Ghana": ("Ghana", "🇬🇭", "gh"), "Guinea": ("Guinée", "🇬🇳", "gn"),
    "Guinea-Bissau": ("Guinée-Bissau", "🇬🇼", ""), "Ivory Coast": ("Côte d'Ivoire", "🇨🇮", "ci"), "Kenya": ("Kenya", "🇰🇪", "ke"),
    "Lesotho": ("Lesotho", "🇱🇸", ""), "Liberia": ("Liberia", "🇱🇷", ""), "Libya": ("Libye", "🇱🇾", ""),
    "Madagascar": ("Madagascar", "🇲🇬", ""), "Malawi": ("Malawi", "🇲🇼", ""), "Mali": ("Mali", "🇲🇱", "ml"),
    "Mauritania": ("Mauritanie", "🇲🇷", ""), "Morocco": ("Maroc", "🇲🇦", "ma"), "Mozambique": ("Mozambique", "🇲🇿", ""),
    "Namibia": ("Namibie", "🇳🇦", ""), "Niger": ("Niger", "🇳🇪", ""), "Nigeria": ("Nigeria", "🇳🇬", "ng"),
    "Rwanda": ("Rwanda", "🇷🇼", ""), "Senegal": ("Sénégal", "🇸🇳", "sn"), "Sierra Leone": ("Sierra Leone", "🇸🇱", ""),
    "Somalia": ("Somalie", "🇸🇴", ""), "South Africa": ("Afrique du Sud", "🇿🇦", "za"), "South Sudan": ("Soudan du Sud", "🇸🇸", ""),
    "Sudan": ("Soudan", "🇸🇩", ""), "Tanzania": ("Tanzanie", "🇹🇿", "tz"), "Togo": ("Togo", "🇹🇬", ""),
    "Tunisia": ("Tunisie", "🇹🇳", "tn"), "Uganda": ("Ouganda", "🇺🇬", "ug"), "Zambia": ("Zambie", "🇿🇲", "zm"),
    "Zimbabwe": ("Zimbabwe", "🇿🇼", ""),
}


def name(t, lang):
    """nom du pays dans la langue de la page"""
    if lang == "fr":
        return TEAMS.get(t, (t,))[0]
    if lang == "sw":
        import swahili
        return swahili.NAMES.get(t, t)
    return t


HOSTS = {"Kenya", "Tanzania", "Uganda"}


def _txt(s):
    s = re.sub(r"<sup.*?</sup>", "", s, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def _team(s):
    t = re.sub(r"\s*\[.*?\]|\s*\(.*?\)", "", _txt(s)).strip()
    return t


def _num(s):
    s = s.replace("−", "-").replace("–", "-").replace(" ", "").replace("+", "")
    try:
        return int(s)
    except ValueError:
        return 0


def parse_group(raw):
    h = re.sub(r"<style.*?</style>", "", raw, flags=re.S)
    table, matches, scorers = [], [], []
    for m in re.finditer(r"<table.*?</table>", h, re.S):
        t = m.group(0)
        if "Pld" not in t:
            continue
        for r in re.findall(r"<tr.*?</tr>", t, re.S)[1:]:
            c = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.S)
            if len(c) < 10:
                continue
            raw_team = _txt(c[1])
            team = _team(c[1])
            if team not in TEAMS:
                continue
            table.append({"team": team, "pld": _num(_txt(c[2])), "w": _num(_txt(c[3])), "d": _num(_txt(c[4])), "l": _num(_txt(c[5])),
                          "gf": _num(_txt(c[6])), "ga": _num(_txt(c[7])), "gd": _num(_txt(c[8])), "pts": _num(_txt(c[9])),
                          "q": "(Q)" in raw_team, "e": "(E)" in raw_team, "h": team in HOSTS})
        break
    for b in re.split(r'(?=<div[^>]*class="footballbox")', h)[1:]:
        b = b.split("<h2", 1)[0]
        g = lambda cls: (re.search(r'class="' + cls + r'"[^>]*>(.*?)</(?:td|th|div)>', b, re.S) or [None, ""])[1]
        iso = re.search(r"dtstart[^>]*>(\d{4}-\d{2}-\d{2})<", b)
        tm = re.search(r"(\d{1,2}):(\d{2})", _txt(g("ftime")))
        off = re.search(r"UTC([+−-]\d{1,2})", _txt(g("ftime")))
        when = None
        if iso:
            d = dt.datetime.fromisoformat(iso.group(1))
            if tm:
                d = d.replace(hour=int(tm.group(1)), minute=int(tm.group(2)))
                if off:
                    d -= dt.timedelta(hours=int(off.group(1).replace("−", "-")))
            when = d.replace(tzinfo=dt.timezone.utc).isoformat()
        home, away = _team(g("fhome")), _team(g("faway"))
        sc = _txt(g("fscore"))
        ms = re.match(r"(\d+)\s*[–-]\s*(\d+)", sc)
        goals = lambda cls: [x.replace("( pen. )", "(pen.)").replace("( o.g. )", "(csc)") for x in re.split(r"(?<=')\s+(?=[A-ZÀ-Ý])|(?<=\))\s+(?=[A-ZÀ-Ý])", _txt(g(cls))) if x]
        venue = _txt(g("fright"))
        venue = re.split(r"\s+Attendance|\s+Referee", venue)[0].replace(" ,", ",")
        if home in TEAMS and away in TEAMS:
            matches.append({"date": when, "home": home, "away": away, "hs": int(ms.group(1)) if ms else None, "as": int(ms.group(2)) if ms else None,
                            "hg": goals("fhgoal") if ms else [], "ag": goals("fagoal") if ms else [], "venue": venue})
    gs = h.find('id="Goalscorers"')
    if gs >= 0:
        seg = h[gs: h.find("<h2", gs + 10) if h.find("<h2", gs + 10) > 0 else len(h)]
        n, own = 0, False
        for tok in re.finditer(r"<b>\s*(\d+)\s+(own goals?|goals?)\s*</b>|<li>(.*?)</li>", seg, re.S):
            if tok.group(1):
                n, own = int(tok.group(1)), tok.group(2).startswith("own")
                continue
            if own or not n:
                continue
            li = tok.group(3)
            fl = re.search(r'title="([^"]+?) national football team"', li)
            nm = re.findall(r'<a rel="mw:WikiLink"[^>]*>(.*?)</a>', li)
            name = _txt(nm[-1]) if nm else _txt(li)
            if name:
                scorers.append({"name": name, "team": fl.group(1) if fl else "", "goals": n})
    return {"table": table, "matches": matches, "scorers": scorers}


def update(data_dir, offline):
    path = os.path.join(data_dir, "quals.json")
    try:
        cur = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        cur = {}
    now = dt.datetime.now(dt.timezone.utc)
    fresh = cur.get("ts") and now - dt.datetime.fromisoformat(cur["ts"]) < dt.timedelta(minutes=55)
    if offline or fresh:
        return cur
    groups = dict(cur.get("groups", {}))
    for gname in GROUPS:
        try:
            req = urllib.request.Request(URL.format(gname), headers={"User-Agent": UA})
            raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
            g = parse_group(raw)
            if g["table"]:
                groups[gname] = g
        except Exception as ex:
            print("   éliminatoires groupe", gname, ex)
    out = {"ts": now.isoformat(), "groups": groups}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    return out


if __name__ == "__main__":     # test hors ligne sur les pages téléchargées dans data/raw
    import glob
    for f in sorted(glob.glob("data/raw/Group_*.html")):
        g = parse_group(open(f, encoding="utf-8").read())
        print(f[-6], len(g["table"]), len(g["matches"]), len(g["scorers"]), g["table"][0] if g["table"] else None)
