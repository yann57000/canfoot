"""« Qui ira à la CAN 2027 ? » : les matchs d'éliminatoires restants joués 10 000 fois par ordinateur (Monte-Carlo).

- Modèle de force volontairement simple et prudent : buts marqués / encaissés dans CES éliminatoires (le dépôt ne contient
  ni classement FIFA ni autre force a priori), fortement lissés vers la moyenne, corrigés de la force des adversaires,
  avantage du terrain mesuré sur les matchs déjà joués (et seulement quand l'équipe joue vraiment chez elle).
- Règles de qualification du site (voir engine.QT["rule"]) : les 2 premiers de chaque groupe ; dans les groupes du Kenya,
  de la Tanzanie et de l'Ouganda (qualifiés d'office), seule la meilleure équipe hors pays hôte. Statuts « qualifié » /
  « éliminé » de Wikipédia (champs q / e de data/quals.json) prioritaires sur la simulation.
- Départage (règlement CAF des éliminatoires) : points, puis confrontations directes (points, différence, buts marqués,
  buts à l'extérieur, réappliqués au sous-groupe encore à égalité), puis différence de buts générale, buts marqués,
  buts à l'extérieur, tirage au sort.
- Graine fixée par l'état des résultats : les chiffres ne bougent qu'après un résultat.
- Avant chaque match : on garde les chances 1-N-2 du modèle (data/qualif_predictions.json). Après le match, si le résultat
  n'avait que 25 % de chances ou moins, c'est un exploit. Jamais de probabilité recalculée après coup.
"""
import datetime as dt
import hashlib
import json
import math
import os
import random
import re

import quals

N_SIMS = 10000
K_PRIOR = 5.0          # la moyenne « vaut » 5 matchs : avec 4 matchs joués, les résultats ne comptent qu'un peu plus que la moyenne
CLIP = (0.55, 1.8)
EXPLOIT = 25           # % : seuil de l'exploit
PAGE = "chances-qualification-can-2027.html"
NOW = dt.datetime.now(dt.timezone.utc)
HOST_GROUP_SPOTS = 1   # hors pays hôte
SPOTS = 2


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def save(p, o, indent=None):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, indent=indent, separators=None if indent else (",", ":"))


# ---------------------------------------------------------------- données
def played(m):
    return m.get("hs") is not None and m.get("as") is not None


def neutral(m):
    """Match joué hors du pays « à domicile » : Wikipédia met alors le pays entre parenthèses après le stade."""
    v = m.get("venue") or ""
    x = re.search(r"\(([^()]+)\)\s*$", v)
    return bool(x) and x.group(1).strip() != m["home"]


def journees(g):
    """Numéro de journée de chaque match d'un groupe (4 équipes, aller-retour : 2 matchs par journée, dans l'ordre du calendrier)."""
    ms = list(enumerate(g.get("matches") or []))
    ms.sort(key=lambda im: ((im[1].get("date") or "9999"), im[0]))
    return [(i // 2 + 1, m) for i, (_, m) in enumerate(ms)]


def all_matches(G):
    return [(gname, j, m) for gname, g in sorted(G.items()) for j, m in journees(g)]


def last_complete_journee(G, now=None):
    """Dernière journée terminée partout : tous ses matchs joués, ou au moins 75 % et son dernier match date de plus de 48 h (match reporté)."""
    now = now or NOW
    by = {}
    for _, j, m in all_matches(G):
        by.setdefault(j, []).append(m)
    best = 0
    for j, ms in sorted(by.items()):
        done = [m for m in ms if played(m)]
        dates = [dt.datetime.fromisoformat(m["date"]) for m in ms if m.get("date")]
        last = max(dates) if dates else now
        if len(done) == len(ms) or (len(done) >= 0.75 * len(ms) and now - last > dt.timedelta(hours=48)):
            best = j
        else:
            break
    return best or None


def n_journees(G):
    return max((j for _, j, _ in all_matches(G)), default=0)


# ---------------------------------------------------------------- modèle
def ratings(G):
    """Force offensive / défensive de chaque équipe (1 = moyenne), avantage du terrain."""
    P = [(m["home"], m["away"], m["hs"], m["as"], not neutral(m)) for g in G.values() for m in g["matches"] if played(m)]
    teams = {r["team"] for g in G.values() for r in g["table"]}
    if not P:
        return None
    hv = [p for p in P if p[4]]
    mu = sum(p[2] + p[3] for p in P) / (2 * len(P))
    # avantage du terrain : buts à domicile / buts à l'extérieur sur les vrais matchs à domicile, lissé (20 matchs « neutres » de prior)
    hg, ag = sum(p[2] for p in hv), sum(p[3] for p in hv)
    k = 20 * mu
    hadv = math.sqrt((hg + k) / (ag + k)) if hv else 1.0
    hadv = min(max(hadv, 1.0), 1.25)
    att = {t: 1.0 for t in teams}
    dfn = {t: 1.0 for t in teams}
    for _ in range(8):                         # quelques passes : on tient compte de la force des adversaires rencontrés
        gf = {t: 0.0 for t in teams}; ef = {t: 0.0 for t in teams}
        ga = {t: 0.0 for t in teams}; ea = {t: 0.0 for t in teams}
        for h, a, x, y, home in P:
            fh = mu * (hadv if home else 1)
            fa = mu * (1 / hadv if home else 1)
            gf[h] += x; ef[h] += fh * dfn[a]; ga[h] += y; ea[h] += fa * att[a]
            gf[a] += y; ef[a] += fa * dfn[h]; ga[a] += x; ea[a] += fh * att[h]
        cl = lambda v: min(max(v, CLIP[0]), CLIP[1])
        att = {t: cl((gf[t] + K_PRIOR * mu) / (ef[t] + K_PRIOR * mu)) for t in teams}
        dfn = {t: cl((ga[t] + K_PRIOR * mu) / (ea[t] + K_PRIOR * mu)) for t in teams}
    # part des matchs « à domicile » réellement joués à la maison (certaines équipes reçoivent à l'étranger)
    home_share = {}
    for t in teams:
        hm = [p for p in P if p[0] == t]
        home_share[t] = (sum(1 for p in hm if p[4]) + 1) / (len(hm) + 2)
    return {"mu": mu, "hadv": hadv, "att": att, "def": dfn, "home_share": home_share, "n": len(P), "n_home": len(hv)}


def lambdas(R, h, a):
    s = R["home_share"].get(h, 0.5)
    adv = R["hadv"] ** s                       # domicile « probable » : avantage partiel si l'équipe reçoit souvent ailleurs
    return R["mu"] * adv * R["att"][h] * R["def"][a], R["mu"] / adv * R["att"][a] * R["def"][h]


def probs_1n2(R, h, a):
    lh, la = lambdas(R, h, a)
    pois = lambda l, k: math.exp(-l) * l ** k / math.factorial(k)
    p1 = pn = p2 = 0.0
    for i in range(11):
        for j in range(11):
            q = pois(lh, i) * pois(la, j)
            if i > j:
                p1 += q
            elif i == j:
                pn += q
            else:
                p2 += q
    t = p1 + pn + p2
    v = [round(100 * p1 / t), round(100 * pn / t)]
    return v + [100 - v[0] - v[1]]


# ---------------------------------------------------------------- classement (règlement CAF)
def _stats(teams, ms):
    s = {t: [0, 0, 0, 0] for t in teams}       # points, diff, buts marqués, buts à l'extérieur
    for h, a, x, y in ms:
        if h in s and a in s:
            s[h][1] += x - y; s[h][2] += x
            s[a][1] += y - x; s[a][2] += y; s[a][3] += y
            if x > y:
                s[h][0] += 3
            elif x < y:
                s[a][0] += 3
            else:
                s[h][0] += 1; s[a][0] += 1
    return s


def rank(teams, ms, rnd):
    """ms : [(dom, ext, buts dom, buts ext)] de tout le groupe."""
    tot = _stats(teams, ms)

    def split(group, key):
        out = {}
        for t in group:
            out.setdefault(key(t), []).append(t)
        return [out[k] for k in sorted(out, reverse=True)]

    def h2h(tied):
        if len(tied) == 1:
            return tied
        sub = [m for m in ms if m[0] in tied and m[1] in tied]
        s = _stats(tied, sub)
        parts = split(tied, lambda t: tuple(s[t]))
        if len(parts) == 1:                    # confrontations directes impuissantes : critères généraux puis tirage au sort
            return sorted(tied, key=lambda t: (-tot[t][1], -tot[t][2], -tot[t][3], rnd.random()))
        res = []
        for p in parts:
            res += h2h(p) if len(p) > 1 else p
        return res
    res = []
    for p in split(teams, lambda t: tot[t][0]):
        res += h2h(p)
    return res


def group_spots(g):
    hosts = [r["team"] for r in g["table"] if r["h"]]
    return (HOST_GROUP_SPOTS if hosts else SPOTS), set(hosts)


# ---------------------------------------------------------------- simulation
def seed_of(G):
    key = [(gname, [(m["home"], m["away"], m.get("hs"), m.get("as")) for m in g["matches"]],
            [(r["team"], r["q"], r["e"]) for r in g["table"]]) for gname, g in sorted(G.items())]
    return hashlib.sha256(json.dumps(key).encode()).hexdigest()


_CACHE = {}


def simulate(G, n=N_SIMS):
    """Renvoie {"teams": {équipe: {...}}, "groups": {...}, "left": matchs restants, "n": n, "seed": …} ou None."""
    seed = seed_of(G)
    if seed in _CACHE:
        return _CACHE[seed]
    R = ratings(G)
    if not R:
        return None
    rnd = random.Random(seed)
    teams, groups, left = {}, {}, 0
    upcoming = []
    for gname, g in sorted(G.items()):
        tl = [r["team"] for r in g["table"]]
        spots, hosts = group_spots(g)
        done = [(m["home"], m["away"], m["hs"], m["as"]) for m in g["matches"] if played(m)]
        rest = [m for m in g["matches"] if not played(m)]
        left += len(rest)
        lam = []
        for m in rest:
            lh, la = lambdas(R, m["home"], m["away"])
            lam.append((m["home"], m["away"], math.exp(-lh), math.exp(-la)))
            upcoming.append({"g": gname, "m": m, "p": probs_1n2(R, m["home"], m["away"])})
        cnt = {t: 0 for t in tl}
        first = {t: 0 for t in tl}
        xp = {t: 0 for t in tl}
        cand = [t for t in tl if t not in hosts]

        def pois(el):
            k, p = 0, rnd.random()
            while p > el:
                k += 1
                p *= rnd.random()
            return k
        runs = n if rest else 1
        for _ in range(runs):
            ms = list(done)
            for h, a, eh, ea in lam:
                ms.append((h, a, pois(eh), pois(ea)))
            order = [t for t in rank(tl, ms, rnd) if t in cand]
            for t in order[:spots]:
                cnt[t] += 1
            first[order[0]] += 1
            pts = _stats(tl, ms)
            for t in tl:
                xp[t] += pts[t][0]
        rows = []
        for r in g["table"]:
            t = r["team"]
            v = 100.0 * cnt[t] / runs
            status = "h" if r["h"] else ("q" if r["q"] else ("e" if r["e"] else ""))
            if status in ("h", "q"):
                v = 100.0
            elif status == "e":
                v = 0.0
            elif rest and v == 0:
                v = 0.01                        # jamais arrivé en 10 000 tirages, mais pas éliminé : « moins d'1 fois sur 100 »
            elif rest and v == 100:
                v = 99.99
            left_t = sum(1 for m in rest if t in (m["home"], m["away"]))
            row = {"team": t, "pct": round(v, 1), "status": status, "pts": r["pts"], "pld": r["pld"], "gd": r["gd"], "left": left_t,
                   "max": r["pts"] + 3 * left_t, "xpts": round(xp[t] / runs, 1), "group": gname}
            teams[t] = row
            rows.append(row)
        groups[gname] = {"rows": rows, "spots": spots, "hosts": sorted(hosts), "left": len(rest)}
    upcoming.sort(key=lambda u: (u["m"].get("date") or "", u["g"]))
    out = {"teams": teams, "groups": groups, "left": left, "n": n, "seed": seed, "R": R, "upcoming": upcoming}
    _CACHE.clear()
    _CACHE[seed] = out
    return out


def in_race(S):
    """Équipes encore incertaines (ni qualifiées, ni éliminées), de la plus indécise à la moins indécise."""
    rows = [r for r in S["teams"].values() if not r["status"]]
    return sorted(rows, key=lambda r: (abs(r["pct"] - 50), -r["pct"]))


def qualified(S):
    return [r for r in S["teams"].values() if r["status"] in ("q", "h")]


# ---------------------------------------------------------------- prédictions d'avant-match et exploits
PRED = "qualif_predictions.json"


def _kickoff(m):
    d = dt.datetime.fromisoformat(m["date"])
    return d                                    # 00:00 = heure inconnue : on arrête dès minuit UTC, par prudence


def track_predictions(G, S, data_dir, now=None):
    """Garde la dernière estimation d'AVANT le coup d'envoi, puis note le résultat. Rien n'est jamais estimé après coup."""
    now = now or NOW
    path = os.path.join(data_dir, PRED)
    st = load(path, {})
    up = {(u["m"]["home"], u["m"]["away"], (u["m"].get("date") or "")[:10]): u["p"] for u in S["upcoming"]} if S else {}
    ch = False
    for gname, j, m in all_matches(G):
        if not m.get("date"):
            continue
        k = f'{m["date"][:10]}|{m["home"]}|{m["away"]}'
        if not played(m) and _kickoff(m) > now:
            p = up.get((m["home"], m["away"], m["date"][:10]))
            if p and (k not in st or st[k].get("p") != p):
                st[k] = {"p": p, "t": now.replace(microsecond=0).isoformat(), "g": gname, "j": j}
                ch = True
        elif played(m) and k in st and "r" not in st[k]:
            st[k]["r"] = 0 if m["hs"] > m["as"] else (1 if m["hs"] == m["as"] else 2)
            st[k]["s"] = [m["hs"], m["as"]]
            ch = True
    if ch:
        try:
            save(path, st, indent=0)
        except OSError:
            pass
    return st


def exploits(G, pred, j=None):
    """Matchs (de la journée j, ou tous) dont le résultat n'avait que 25 % de chances ou moins AVANT le coup d'envoi."""
    out = []
    for gname, jj, m in all_matches(G):
        if j is not None and jj != j or not played(m) or not m.get("date"):
            continue
        v = pred.get(f'{m["date"][:10]}|{m["home"]}|{m["away"]}') or {}
        if len(v.get("p") or []) != 3 or not v.get("t") or v["t"] >= m["date"]:     # estimation postérieure au coup d'envoi : exclue
            continue
        r = 0 if m["hs"] > m["as"] else (1 if m["hs"] == m["as"] else 2)
        if v["p"][r] <= EXPLOIT:
            out.append({"m": m, "g": gname, "j": jj, "r": r, "p": v["p"][r], "pp": v["p"]})
    out.sort(key=lambda x: (x["p"], x["m"]["date"]))
    return out


def bilan(pred):
    done = [v for v in pred.values() if "r" in v]
    if not done:
        return None
    fav = sum(1 for v in done if max(range(3), key=lambda i: v["p"][i]) == v["r"])
    return {"n": len(done), "fav": fav}


# ---------------------------------------------------------------- textes
def nm(t, lang):
    return quals.name(t, lang)


def flag(t):
    return quals.TEAMS.get(t, ("", "", ""))[1]


def key(t):
    return quals.TEAMS.get(t, ("", "", ""))[2]


def sur100(v, lang="fr"):
    r = round(v)
    if lang == "fr":
        return "moins d'1 fois sur 100" if 0 < v and r == 0 else ("plus de 99 fois sur 100" if v < 100 and r == 100 else f"{r} fois sur 100")
    if lang == "sw":
        return "chini ya mara 1 kati ya 100" if 0 < v and r == 0 else ("zaidi ya mara 99 kati ya 100" if v < 100 and r == 100 else f"mara {r} kati ya 100")
    return "less than 1 time in 100" if 0 < v and r == 0 else ("more than 99 times in 100" if v < 100 and r == 100 else f"{r} times in 100")


def pct_txt(v):
    if v >= 100:
        return "100 %"
    if v <= 0:
        return "0 %"
    if v < 1:
        return "< 1 %"
    if v > 99:
        return "> 99 %"
    return f"{round(v)} %"


def ordj(j, lang="fr"):
    if lang == "fr":
        return f"{j}{'re' if j == 1 else 'e'} journée"
    if lang == "sw":
        return f"raundi ya {j}"
    return f"matchday {j}"


def exploit_txt(x, lang="fr", short=False):
    m, r, p, pp = x["m"], x["r"], x["p"], x["pp"]
    h, a = nm(m["home"], lang), nm(m["away"], lang)
    score = f'{h} {m["hs"]}-{m["as"]} {a}'
    if r == 1:
        fav, oth = (h, a) if pp[0] >= pp[2] else (a, h)
        pf = max(pp[0], pp[2])
        if lang == "fr":
            return (f"{oth} accroche {fav} ({m['hs']}-{m['as']}), un nul qu'on ne voyait qu'à {p} %" if short else
                    f"{fav} était donné gagnant à {pf} %, mais {oth} a tenu bon : {score}. Avant le match, ce nul n'avait que {p} % de chances.")
        if lang == "sw":
            return f"{score} : sare ambayo kabla ya mechi ilikuwa na nafasi ya {p} % tu."
        return (f"{oth} hold {fav} ({m['hs']}-{m['as']}), a draw we gave only {p} %" if short else
                f"{fav} were given a {pf} % chance of winning, but {oth} held on: {score}. Before kick-off, this draw had only a {p} % chance.")
    w, l = (h, a) if r == 0 else (a, h)
    if lang == "fr":
        return (f"{w} bat {l} avec seulement {p} % de chances au départ" if short else
                f"{w} n'avait que {p} % de chances de battre {l} avant le match… et l'a fait : {score}.")
    if lang == "sw":
        return f"{w} ilikuwa na nafasi ya {p} % tu ya kuifunga {l} kabla ya mechi… na ikashinda: {score}."
    return (f"{w} beat {l} with only a {p} % chance before kick-off" if short else
            f"{w} had only a {p} % chance of beating {l} before kick-off… and did it: {score}.")


def moves(S, prev, mini=3):
    """Plus gros changements de chances depuis la photo précédente : [(équipe, avant, après)]."""
    out = []
    for t, r in S["teams"].items():
        if r["status"] == "h" or t not in (prev or {}):
            continue
        b = prev[t]
        if abs(r["pct"] - b) >= mini:
            out.append((t, b, r["pct"]))
    out.sort(key=lambda x: -abs(x[2] - x[1]))
    return out


def snapshot(S):
    return {t: r["pct"] for t, r in S["teams"].items()}


TX = {
    "fr": {"title": "Qui va se qualifier pour la CAN 2027 ? Les chances de chaque pays",
           "h1": "Qui va se qualifier pour la CAN 2027 ?",
           "desc": "Qui ira à la CAN 2027 ? On a fait jouer les {left} matchs restants des éliminatoires {n} fois par ordinateur : {best}. Les chances de chaque pays, groupe par groupe.",
           "lead": "On a fait jouer les {left} matchs restants des éliminatoires {n} fois par ordinateur. Résultat : combien de fois sur 100 chaque pays décroche son billet pour le Kenya, la Tanzanie et l'Ouganda.",
           "after": "Après la {j}", "k_q": "Déjà qualifiés", "k_left": "Places à prendre", "k_tight": "Le plus indécis",
           "of24": "sur 24", "tight_sub": "qualifié {x}",
           "groups": "Les chances, groupe par groupe", "grp": "Groupe", "rule2": "2 places", "rule1": "1 place hors pays hôte",
           "q": "Qualifié", "h": "Pays hôte", "e": "Éliminé", "pts": "{p} pts", "pt": "{p} pt", "left": "{n} matchs à jouer", "left1": "1 match à jouer", "none_left": "terminé",
           "chance": "Chances de qualification", "moves": "Qui monte, qui descend depuis la {j}", "mv": "{a} → {b} fois sur 100",
           "exploits": "Les exploits", "exploit_note": "Chances calculées par CanFoot avant le coup d'envoi (jamais après coup).",
           "next": "Les prochains matchs : nos chances avant le coup d'envoi", "p1n2": ["Victoire {h}", "Nul", "Victoire {a}"],
           "faq": "Questions fréquentes", "fq1": "Quels pays sont déjà qualifiés pour la CAN 2027 ?", "fa1": "{n} pays sur 24 : {list}.",
           "fq2": "Combien de places reste-t-il ?", "fa2": "{r} places sont encore à prendre lors des {left} matchs restants des éliminatoires.",
           "how": "Comment on calcule ?",
           "m1": "Pour chaque équipe, on mesure sa force offensive et défensive à partir de ses buts marqués et encaissés dans ces éliminatoires ({nm} matchs joués au total), en tenant compte de la force des adversaires rencontrés et de l'avantage du terrain (mesuré sur les matchs vraiment joués à domicile). Comme chaque équipe n'a joué que quelques matchs, ces forces sont fortement ramenées vers la moyenne : notre modèle reste prudent.",
           "m2": "Un ordinateur joue ensuite les {left} matchs restants {n} fois, avec la part de hasard du foot, puis applique le règlement : les 2 premiers de chaque groupe sont qualifiés ; dans les groupes du Kenya, de la Tanzanie et de l'Ouganda (qualifiés d'office), seule la meilleure équipe hors pays hôte. En cas d'égalité de points : confrontations directes, puis différence de buts générale, buts marqués, buts à l'extérieur, tirage au sort.",
           "m3": "Exemple : {ex}. Les statuts « qualifié » et « éliminé » viennent de Wikipédia.",
           "m4": "Limites : aucun classement FIFA ni historique des sélections n'entre dans le calcul, seulement les résultats de ces éliminatoires. Les blessures, les suspensions et les changements d'entraîneur ne sont pas pris en compte. Ce sont des probabilités, pas des certitudes. Mis à jour après chaque résultat.",
           "fav": " Avant chaque match, le favori de notre modèle l'a emporté {f} fois sur {n}.",
           "links": "<a href=\"pays-qualifies.html\">La liste des pays qualifiés →</a> · <a href=\"eliminatoires.html\">Classements et calendrier →</a>",
           "debate": "Et toi, qui vois-tu à la CAN ?", "debate_p": "Dis-le nous sur Instagram et Facebook, et reviens après la prochaine journée : les chiffres bougent à chaque match.",
           "teaser": "🔮 Qui ira à la CAN 2027 ?", "teaser_sub": "Les chances de chaque pays, matchs restants joués {n} fois par ordinateur →",
           "team_line": "Chances de qualification pour la CAN 2027 : {x}",
           "no_exploit": "Pas encore d'exploit : nos chances d'avant-match sont enregistrées depuis le 30 décembre 2026, les premières seront comparées aux résultats de la {j}."},
    "en": {"title": "Who will qualify for AFCON 2027? Every team's chances",
           "h1": "Who will qualify for AFCON 2027?",
           "desc": "Who will make it to AFCON 2027? We had a computer play the {left} remaining qualifiers {n} times: {best}. Every team's chances, group by group.",
           "lead": "We had a computer play the {left} remaining qualifiers {n} times. The result: how many times in 100 each team gets its ticket to Kenya, Tanzania and Uganda.",
           "after": "After {j}", "k_q": "Already qualified", "k_left": "Places left", "k_tight": "Closest call",
           "of24": "of 24", "tight_sub": "qualifies {x}",
           "groups": "The chances, group by group", "grp": "Group", "rule2": "2 places", "rule1": "1 place for non-hosts",
           "q": "Qualified", "h": "Host", "e": "Eliminated", "pts": "{p} pts", "pt": "{p} pt", "left": "{n} matches left", "left1": "1 match left", "none_left": "finished",
           "chance": "Chance of qualifying", "moves": "Who is up, who is down since {j}", "mv": "{a} → {b} times in 100",
           "exploits": "The upsets", "exploit_note": "Chances calculated by CanFoot before kick-off (never after the event).",
           "next": "Next matches: our chances before kick-off", "p1n2": ["{h} win", "Draw", "{a} win"],
           "faq": "Frequently asked questions", "fq1": "Which teams have already qualified for AFCON 2027?", "fa1": "{n} of 24: {list}.",
           "fq2": "How many places are left?", "fa2": "{r} places are still up for grabs in the {left} remaining qualifiers.",
           "how": "How do we calculate this?",
           "m1": "For each team, we measure attacking and defensive strength from goals scored and conceded in these qualifiers ({nm} matches played in total), adjusted for the strength of the opponents and for home advantage (measured on matches really played at home). As each team has played only a few matches, these ratings are strongly pulled towards the average: our model stays cautious.",
           "m2": "A computer then plays the {left} remaining matches {n} times, with football's share of luck, and applies the rules: the top 2 in each group qualify; in the groups of Kenya, Tanzania and Uganda (qualified as hosts), only the best non-host team. Teams level on points are separated by head-to-head results, then overall goal difference, goals scored, away goals and drawing of lots.",
           "m3": "Example: {ex}. “Qualified” and “eliminated” statuses come from Wikipedia.",
           "m4": "Limits: no FIFA ranking or past record goes into the calculation, only the results of these qualifiers. Injuries, suspensions and coaching changes are not taken into account. These are probabilities, not certainties. Updated after every result.",
           "fav": " Before each match, our model's favourite won {f} times out of {n}.",
           "links": "<a href=\"pays-qualifies.html\">List of qualified teams →</a> · <a href=\"eliminatoires.html\">Standings and fixtures →</a>",
           "debate": "Who do you see at AFCON?", "debate_p": "Tell us on Instagram and Facebook, and come back after the next matchday: the numbers move with every match.",
           "teaser": "🔮 Who will qualify for AFCON 2027?", "teaser_sub": "Every team's chances, remaining matches played {n} times by computer →",
           "team_line": "Chance of qualifying for AFCON 2027: {x}",
           "no_exploit": "No upsets yet: our pre-match chances have been recorded since 30 December 2026; the first ones will be compared with the results of {j}."},
    "sw": {"title": "Nani atafuzu AFCON 2027? Nafasi za kila nchi",
           "h1": "Nani atafuzu AFCON 2027?",
           "desc": "Nani atafuzu AFCON 2027? Kompyuta imecheza mechi {left} zilizobaki za kufuzu mara {n}: {best}. Nafasi za kila nchi, kundi kwa kundi.",
           "lead": "Kompyuta imecheza mechi {left} zilizobaki za kufuzu mara {n}. Matokeo: kila nchi inafuzu mara ngapi kati ya 100 kwenda Kenya, Tanzania na Uganda.",
           "after": "Baada ya {j}", "k_q": "Zimefuzu tayari", "k_left": "Nafasi zilizobaki", "k_tight": "Ngumu zaidi",
           "of24": "kati ya 24", "tight_sub": "inafuzu {x}",
           "groups": "Nafasi, kundi kwa kundi", "grp": "Kundi", "rule2": "nafasi 2", "rule1": "nafasi 1 isiyo ya mwenyeji",
           "q": "Imefuzu", "h": "Mwenyeji", "e": "Imetolewa", "pts": "pointi {p}", "pt": "pointi {p}", "left": "mechi {n} zimebaki", "left1": "mechi 1 imebaki", "none_left": "imekwisha",
           "chance": "Nafasi ya kufuzu", "moves": "Nani anapanda, nani anashuka tangu {j}", "mv": "{a} → {b} kati ya 100",
           "exploits": "Mishangao", "exploit_note": "Nafasi zilizohesabiwa na CanFoot kabla ya mechi kuanza (si baadaye).",
           "next": "Mechi zijazo: nafasi zetu kabla ya mechi", "p1n2": ["{h} ashinde", "Sare", "{a} ashinde"],
           "faq": "Maswali yanayoulizwa mara nyingi", "fq1": "Nchi gani zimefuzu AFCON 2027 tayari?", "fa1": "Nchi {n} kati ya 24: {list}.",
           "fq2": "Nafasi ngapi zimebaki?", "fa2": "Nafasi {r} bado ziko wazi katika mechi {left} zilizobaki za kufuzu.",
           "how": "Tunahesabu vipi?",
           "m1": "Kwa kila timu, tunapima nguvu ya kushambulia na kujilinda kutokana na mabao iliyofunga na kufungwa katika mechi hizi za kufuzu (mechi {nm} zimechezwa), tukizingatia ubora wa wapinzani na faida ya kucheza nyumbani. Kwa kuwa kila timu imecheza mechi chache tu, nguvu hizi zinarudishwa karibu na wastani.",
           "m2": "Kisha kompyuta inacheza mechi {left} zilizobaki mara {n} na kutumia kanuni: timu 2 za juu za kila kundi zinafuzu; katika makundi ya Kenya, Tanzania na Uganda (zimefuzu kama wenyeji), ni timu moja tu bora isiyo mwenyeji.",
           "m3": "Mfano: {ex}. Hali ya «imefuzu» na «imetolewa» inatoka Wikipedia.",
           "m4": "Hakuna viwango vya FIFA katika hesabu hii, ni matokeo ya mechi hizi za kufuzu tu. Hizi ni nafasi, si uhakika. Inasasishwa baada ya kila matokeo.",
           "fav": " Kabla ya kila mechi, timu tuliyoipa nafasi kubwa ilishinda mara {f} kati ya {n}.",
           "links": "<a href=\"pays-qualifies.html\">Timu zilizofuzu →</a> · <a href=\"eliminatoires.html\">Msimamo na ratiba →</a>",
           "debate": "Wewe unaona nani AFCON?", "debate_p": "Tuambie kwenye Instagram na Facebook, na urudi baada ya raundi ijayo: namba hubadilika kila mechi.",
           "teaser": "🔮 Nani atafuzu AFCON 2027?", "teaser_sub": "Nafasi za kila nchi, mechi zilizobaki zimechezwa mara {n} na kompyuta →",
           "team_line": "Nafasi ya kufuzu AFCON 2027: {x}",
           "no_exploit": "Bado hakuna mshangao: nafasi zetu za kabla ya mechi zinahifadhiwa tangu 30 Desemba 2026."},
}


def _n(n, lang):
    return f"{n:,}".replace(",", "\u202f" if lang == "fr" else ",")


CSS = """<style>.qk{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:12px}.qk div{background:#fff;border-radius:14px;padding:10px;box-shadow:0 1px 2px #0000000d;min-width:0}
.qk small{display:block;font:800 10px/1.2 Inter,sans-serif;letter-spacing:.05em;text-transform:uppercase;color:#5b6472}.qk b{display:block;font:800 24px/1.1 'Inter Tight',Inter,sans-serif;color:#0b2545;margin:4px 0 2px}.qk span{display:block;font-size:12.5px;font-weight:700;line-height:1.25;overflow-wrap:anywhere}
.qg{background:#fff;border-radius:16px;padding:10px 12px 12px;margin-top:12px;box-shadow:0 1px 2px #0000000d}.qg h3{display:flex;justify-content:space-between;align-items:baseline;gap:8px;margin:2px 0 4px;font:800 17px 'Inter Tight',Inter,sans-serif}.qg h3 a{color:#151a22;text-decoration:none}.qg h3 small{font:700 11px Inter,sans-serif;color:#5b6472;text-transform:uppercase;letter-spacing:.04em;white-space:nowrap}
.qr{padding:8px 0;border-top:1px solid #eef0f3}.qr:first-of-type{border-top:0}.qt{display:flex;align-items:center;gap:8px}.qt a,.qt span.n{flex:1;min-width:0;font-weight:700;color:#151a22;text-decoration:none;overflow-wrap:anywhere}
.qt em{flex:none;font-style:normal;font:800 18px 'Inter Tight',Inter,sans-serif;color:#0b2545;text-align:right;min-width:62px}.qt em.y{color:#1e7a3c}.qt em.x{color:#9aa3ae}
.qm{display:flex;gap:8px;align-items:center;font-size:12px;color:#5b6472;margin-top:5px}.qm u{flex:1;height:8px;border-radius:4px;background:#eef0f3;overflow:hidden;text-decoration:none}.qm u i{display:block;height:100%;border-radius:4px;background:#1d4e89}.qm u i.y{background:#1e9a4c}.qm u i.g{background:#f2c14e}
.qb2{font:800 10px Inter,sans-serif;text-transform:uppercase;letter-spacing:.04em;padding:2px 7px;border-radius:99px;background:#1e7a3c;color:#fff;white-space:nowrap}.qb2.h{background:#1d4e89}.qb2.e{background:#c9ced6;color:#3d4652}
.qv{list-style:none;margin:0;padding:0}.qv li{background:#fff;border-radius:12px;padding:10px 12px;margin-top:6px;display:flex;justify-content:space-between;gap:10px;align-items:center;box-shadow:0 1px 2px #0000000d}.qv span{font-size:13px;font-weight:700;text-align:right}.qv .g span{color:#1e7a3c}.qv .b span{color:#c62828}
.qx{background:#0b2545;color:#fff;border-radius:16px;padding:14px 16px;margin-top:10px}.qx b{display:block;font:800 30px 'Inter Tight',Inter,sans-serif;color:#f2c14e}.qx p{margin:4px 0 0}.qx small{display:block;color:#ffffffb3;margin-top:6px;font-size:12px}
.qn{list-style:none;margin:0;padding:0;display:grid;gap:8px}.qn li{background:#fff;border-radius:12px;padding:10px 12px;box-shadow:0 1px 2px #0000000d}.qn .mh{font-size:12px;color:#5b6472}.qn .tt{font-weight:700;margin:2px 0 6px}
.qp{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}.qp span{background:#f2f4f7;border-radius:8px;padding:5px 6px;font-size:11.5px;color:#5b6472;text-align:center;line-height:1.2;overflow-wrap:anywhere}.qp b{display:block;font:800 16px 'Inter Tight',Inter,sans-serif;color:#0b2545}.qp span.f{background:#fdf3da}
.qmeth{background:#fff;border-radius:14px;padding:12px 14px;margin-top:12px;font-size:14px;color:#3d4652}.qmeth p{margin:6px 0 0}
.qtz{display:block;background:#0b2545;color:#fff;border-radius:16px;padding:14px 16px;margin:16px 0 0;text-decoration:none}.qtz b{display:block;font:800 19px/1.25 'Inter Tight',Inter,sans-serif;color:#f2c14e}.qtz span{font-size:13.5px;color:#ffffffcc}</style>"""


def teaser(lang, S):
    """Encadré de lien vers la page (pages éliminatoires, pays qualifiés)."""
    if not S:
        return ""
    x = TX.get(lang, TX["en"])
    return (f'<a class="qtz" href="{PAGE}" style="display:block;background:#0b2545;color:#fff;border-radius:16px;padding:14px 16px;margin:16px 0 0;text-decoration:none">'
            f'<b style="display:block;font:800 19px/1.25 \'Inter Tight\',Inter,sans-serif;color:#f2c14e">{x["teaser"]}</b>'
            f'<span style="font-size:13.5px;color:#ffffffcc">{x["teaser_sub"].format(n=_n(S["n"], lang))}</span></a>')


def team_line(lang, S, team, depth="../"):
    if not S or team not in S["teams"]:
        return ""
    r = S["teams"][team]
    x = TX.get(lang, TX["en"])
    v = {"q": x["q"], "h": x["h"], "e": x["e"]}.get(r["status"]) or sur100(r["pct"], lang)
    return f'<p><a href="{depth}{PAGE}"><b>🔮 {x["team_line"].format(x=v)} →</b></a></p>'


def page_body(E, lang, S, G, pred, jdone, prev=None, jprev=None):
    e = E.e
    x = TX.get(lang, TX["en"])
    n = _n(S["n"], lang)
    left = S["left"]
    qual = qualified(S)
    race = in_race(S)
    tight = race[0] if race else None
    nq = len(qual)
    tn = lambda t: (f'<a href="pays/{key(t)}.html">{flag(t)} {e(nm(t, lang))}</a>' if key(t) else f'<span class="n">{flag(t)} {e(nm(t, lang))}</span>')
    hero = (f'<section class="hero"><h1>{x["h1"]}</h1><p>{x["lead"].format(left=left, n=n)}</p>'
            + (f'<p style="margin-top:8px;font-weight:700;color:#f2c14e">{x["after"].format(j=ordj(jdone, lang))}</p>' if jdone else "") + "</section>")
    keys = (f'<div class="qk"><div><small>✅ {x["k_q"]}</small><b>{nq}</b><span>{x["of24"]}</span></div>'
            f'<div><small>🎟️ {x["k_left"]}</small><b>{24 - nq}</b><span>{x["of24"]}</span></div>'
            + (f'<div><small>⚖️ {x["k_tight"]}</small><b>{pct_txt(tight["pct"])}</b><span>{flag(tight["team"])} {e(nm(tight["team"], lang))}</span></div>' if tight else "<div></div>")
            + "</div>")
    # exploits
    ex = exploits(G, pred)
    jnext = (jdone or 0) + 1
    exh = f'<h2>💥 {x["exploits"]}</h2>'
    if ex:
        for it in ex[:4]:
            exh += f'<div class="qx"><b>{it["p"]} %</b><p>{e(exploit_txt(it, lang))}</p><small>{e(ordj(it["j"], lang))} · {x["grp"]} {it["g"]}</small></div>'
        exh += f'<p class="meta">{x["exploit_note"]}</p>'
    elif S["left"]:
        exh += f'<p class="meta">{x["no_exploit"].format(j=ordj(jnext, lang))}</p>'
    else:
        exh = ""
    mv = ""
    if prev:
        ms = moves(S, prev)[:6]
        if ms:
            mv = (f'<h2>{x["moves"].format(j=ordj(jprev, lang))}</h2><ul class="qv">'
                  + "".join(f'<li class="{"g" if b > a else "b"}"><b>{flag(t)} {e(nm(t, lang))}</b><span>{"▲" if b > a else "▼"} {x["mv"].format(a=round(a), b=round(b))}</span></li>'
                            for t, a, b in ms) + "</ul>")
    gh = f'<h2>{x["groups"]}</h2>'
    for gname, g in sorted(S["groups"].items()):
        rule = x["rule1"] if g["hosts"] else x["rule2"]
        rows = ""
        for r in sorted(g["rows"], key=lambda r: (-r["pct"] if r["status"] != "h" else -101, -r["pts"])):
            st = r["status"]
            badge = {"q": f'<span class="qb2">{x["q"]}</span>', "h": f'<span class="qb2 h">{x["h"]}</span>', "e": f'<span class="qb2 e">{x["e"]}</span>'}.get(st, "")
            val = badge or f'<em class="{"y" if r["pct"] >= 50 else ""}">{pct_txt(r["pct"])}</em>'
            bar = "" if st else f'<u><i class="{"y" if r["pct"] >= 50 else ""}" style="width:{max(r["pct"], 1.5 if r["pct"] > 0 else 0):.1f}%"></i></u>'
            meta = (x["pts"] if abs(r["pts"]) > 1 else x["pt"]).format(p=r["pts"]) + " · " + (
                (x["left"] if r["left"] > 1 else x["left1"]).format(n=r["left"]) if r["left"] else x["none_left"])
            rows += f'<div class="qr"><div class="qt">{tn(r["team"])}{val}</div><div class="qm">{bar}<span>{e(meta)}</span></div></div>'
        gh += f'<div class="qg"><h3><a href="eliminatoires/groupe-{gname.lower()}.html">{x["grp"]} {gname}</a><small>{rule}</small></h3>{rows}</div>'
    # prochains matchs
    nx = ""
    ups = [u for u in S["upcoming"] if u["m"].get("date")]
    if ups:
        jd = min(ups, key=lambda u: u["m"]["date"])["m"]["date"][:10]
        first = [u for u in ups if u["m"]["date"][:10] <= (dt.date.fromisoformat(jd) + dt.timedelta(days=2)).isoformat()]
        li = ""
        T = E.T.get(lang, E.T["en"])
        for u in first:
            m, p = u["m"], u["p"]
            d = dt.datetime.fromisoformat(m["date"])
            dl = f'{T["days"][d.weekday()][:3].capitalize()}. {d.day} {T["months"][d.month - 1]}'
            fi = max(range(3), key=lambda i: p[i])
            labs = [l.format(h=nm(m["home"], lang), a=nm(m["away"], lang)) for l in x["p1n2"]]
            li += (f'<li><div class="mh">{x["grp"]} {u["g"]} · {dl}</div><div class="tt">{flag(m["home"])} {e(nm(m["home"], lang))} – {flag(m["away"])} {e(nm(m["away"], lang))}</div>'
                   f'<div class="qp">' + "".join(f'<span class="{"f" if i == fi else ""}"><b>{p[i]} %</b>{e(labs[i])}</span>' for i in range(3)) + "</div></li>")
        nx = f'<h2>{x["next"]}</h2><ul class="qn">{li}</ul>'
    b = bilan(pred)
    fb = x["fav"].format(f=b["fav"], n=b["n"]) if b and b["n"] >= 6 else ""
    exn = (f'{flag(tight["team"])} {nm(tight["team"], lang)} : {pct_txt(tight["pct"])} = ' + sur100(tight["pct"], lang)) if tight else "50 % = " + sur100(50, lang)
    meth = (f'<div class="qmeth"><h2 style="margin-top:6px">{x["how"]}</h2><p>{e(x["m1"].format(nm=S["R"]["n"]))}</p><p>{e(x["m2"].format(left=left, n=n))}</p>'
            f'<p>{e(x["m3"].format(ex=exn))}{e(fb)}</p><p>{e(x["m4"])}</p></div>')
    import unicodedata
    plain = lambda s_: unicodedata.normalize("NFD", s_).encode("ascii", "ignore").decode().lower()
    ql = ", ".join(nm(r["team"], lang) for r in sorted(qual, key=lambda r: plain(nm(r["team"], lang))))
    faq_items = [(x["fq1"], x["fa1"].format(n=nq, list=ql)), (x["fq2"], x["fa2"].format(r=24 - nq, left=left))]
    faq = f'<h2>{x["faq"]}</h2>' + "".join(f'<div class="qmeth"><b>{e(q)}</b><p>{e(a)}</p></div>' for q, a in faq_items)
    ld = [{"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq_items]}]
    body = (CSS + hero + keys + mv + exh + gh + nx + meth + faq + f'<h2>{x["debate"]}</h2><p>{x["debate_p"]}</p><p>{x["links"]}</p>')
    if lang == "fr":                           # espaces insécables avant ? ! % (typographie française)
        body = body.replace(" ?", "\u00a0?").replace(" !", "\u00a0!").replace(" %", "\u00a0%")
    best = ""
    if tight:
        best = {"fr": f"{nm(tight['team'], lang)} qualifié {sur100(tight['pct'], lang)}",
                "sw": f"{nm(tight['team'], lang)} inafuzu {sur100(tight['pct'], lang)}"}.get(lang, f"{nm(tight['team'], lang)} qualify {sur100(tight['pct'], lang)}")
    desc = x["desc"].format(left=left, n=n, best=best or f"{nq}/24")
    return body, desc, ld


def build_page(E, lang, urls, base_out, G):
    """Écrit la page dans la langue ; renvoie la simulation (ou None)."""
    if not G:
        return None
    S = simulate(G)
    if not S:
        return None
    pred = load(os.path.join(E.DATA, PRED), {})
    st = load(os.path.join(E.DATA, STATE), {})
    jdone = last_complete_journee(G)
    ks = sorted(int(k) for k in (st.get("qual_hist") or {}) if jdone and int(k) < jdone)
    jprev = ks[-1] if ks else None
    prev = st["qual_hist"][str(jprev)] if jprev else None
    body, desc, ld = page_body(E, lang, S, G, pred, jdone, prev, jprev)
    x = TX.get(lang, TX["en"])
    with open(os.path.join(base_out, PAGE), "w", encoding="utf-8") as f:
        f.write(E.page(lang, PAGE, x["title"] + " | " + E.CFG["name"], desc, body, PAGE, ld=ld))
    urls.append(E.CFG["site"] + E.lang_prefix(lang) + PAGE)
    return S


# ---------------------------------------------------------------- publications automatiques (réseaux)
STATE = "social_auto.json"      # journées déjà traitées, photos des chances, buzz publiés, publications programmées
CARDS = "socialcards"           # visuels générés (data/socialcards -> _site/social_special)


def paris(t):
    from zoneinfo import ZoneInfo
    return t.astimezone(ZoneInfo("Europe/Paris"))


def daytime(t, start=9, end=21):
    """Jamais la nuit : entre 9 h et 21 h, heure de Paris."""
    p = paris(t)
    if p.hour < start:
        p = p.replace(hour=start, minute=30, second=0, microsecond=0)
    elif p.hour >= end:
        p = (p + dt.timedelta(days=1)).replace(hour=start, minute=30, second=0, microsecond=0)
    return p.astimezone(dt.timezone.utc)


def auto(E, G, now=None, force=False):
    """Après chaque journée d'éliminatoires terminée : carrousel + story puis reel « Qui ira à la CAN ? », programmés."""
    import shutil as sh
    now = now or NOW
    path = os.path.join(E.DATA, STATE)
    st = load(path, {})
    st.setdefault("posts", [])
    S = simulate(G) if G else None
    j = last_complete_journee(G) if G else None
    if not S or not j:
        return st
    if "qual_done" not in st:                  # première fois : les journées déjà jouées sont considérées comme traitées (pas de publication surprise)
        st["qual_done"] = list(range(1, j + 1))
        st.setdefault("qual_hist", {})[str(j)] = snapshot(S)
        save(path, st, indent=1)
        print(f"   qui ira à la CAN : J1 à J{j} marquées comme déjà traitées")
        return st
    if (j in st["qual_done"] and not force) or not (sh.which("ffmpeg") or force):
        return st
    import visuels
    cards = os.path.join(E.DATA, CARDS)
    os.makedirs(cards, exist_ok=True)
    for f in os.listdir(cards):                # on ne garde que les deux dernières journées
        mj = re.match(r"qualif-j(\d+)-", f)
        if mj and int(mj.group(1)) < j - 1:
            os.remove(os.path.join(cards, f))
    ks = sorted(int(k) for k in st.get("qual_hist", {}) if int(k) < j)
    jp = ks[-1] if ks else None
    prev = st["qual_hist"][str(jp)] if jp else None
    pred = load(os.path.join(E.DATA, PRED), {})
    ex = exploits(G, pred, j)
    files = visuels.qualif(S, j, n_journees(G), cards, prev=prev, jprev=jp, mv=moves(S, prev) if prev else None, ex=ex[0] if ex else None)
    url = E.CFG["site"] + PAGE
    ig, fb, com = visuels.qualif_captions(S, j, n_journees(G), url, ex=ex[0] if ex else None)
    st.setdefault("qual_hist", {})[str(j)] = snapshot(S)
    slug = f"qualif-j{j}"
    t1 = daytime((now + dt.timedelta(minutes=20)).replace(second=0, microsecond=0))
    t2 = daytime(t1 + dt.timedelta(hours=3))
    st["posts"] = [p for p in st["posts"] if p["not_before"] >= (now - dt.timedelta(days=10)).isoformat()]
    st["posts"].append({"id": f"{slug}-carrousel", "not_before": t1.isoformat(), "wait_url": url,
                        "carousel": [{"image": "social_special/" + os.path.basename(f)} for f in files if re.search(r"-\d\d\.jpg$", f)],
                        "story": f"social_special/{slug}-story.jpg", "ig": ig, "fb": fb, "first_comment": com})
    if any(f.endswith(".mp4") for f in files):
        st["posts"].append({"id": f"{slug}-reel", "not_before": t2.isoformat(), "wait_url": url, "reel": f"social_special/{slug}-reel.mp4", "ig": ig})
    st["qual_done"] = sorted(set(st["qual_done"]) | {j})
    save(path, st, indent=1)
    print(f"   qui ira à la CAN : visuels de la J{j} prêts ({len(files)} fichiers), réseaux à partir de {paris(t1):%d/%m %H:%M} (Paris)")
    return st


def copy_cards(E):
    import shutil as sh
    cards = os.path.join(E.DATA, CARDS)
    if os.path.isdir(cards):
        out = os.path.join(E.OUT, "social_special")
        os.makedirs(out, exist_ok=True)
        for f in os.listdir(cards):
            sh.copy(os.path.join(cards, f), os.path.join(out, f))
