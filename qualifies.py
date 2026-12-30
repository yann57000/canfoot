"""Page « pays qualifiés pour la CAN 2027 » : liste, éliminés et équipes encore en course, calculés sur les classements."""
import json
import os

import quals

TX = {
    "fr": {"title": "Pays qualifiés pour la CAN 2027 : liste à jour", "h1": "Pays qualifiés pour la CAN 2027",
           "desc": "{n} pays qualifiés sur 24 pour la CAN 2027 : la liste complète, les équipes encore en course groupe par groupe et les éliminés.",
           "lead": "{n} pays sur 24 ont leur place pour la CAN 2027 (19 juin – 17 juillet 2027, Kenya, Tanzanie, Ouganda). Il reste {r} billets.",
           "q": "Les qualifiés", "host": "pays hôte", "race": "Encore en course, groupe par groupe", "out": "Les éliminés", "grp": "Groupe",
           "pts": "{p} pt(s), maximum possible {m}", "left": "{n} match(s) à jouer", "full": "Classements et calendrier complets →",
           "note": "Statuts et classements : Wikipédia, tenus à jour par ses contributeurs. Un litige en cours peut encore modifier un classement."},
    "en": {"title": "AFCON 2027 qualified teams: updated list", "h1": "AFCON 2027 qualified teams",
           "desc": "{n} of 24 teams have qualified for AFCON 2027: the full list, who is still in the race group by group, and who is out.",
           "lead": "{n} of 24 teams have secured their place at AFCON 2027 (19 June – 17 July 2027, Kenya, Tanzania, Uganda). {r} places are left.",
           "q": "Qualified", "host": "hosts", "race": "Still in the race, group by group", "out": "Eliminated", "grp": "Group",
           "pts": "{p} pts, maximum possible {m}", "left": "{n} match(es) left", "full": "Full standings and fixtures →",
           "note": "Status and standings: Wikipedia, kept up to date by its contributors. A pending dispute may still change a table."}}
FN = "pays-qualifies.html"


def build(E, lang, urls, base_out):
    try:
        G = json.load(open(os.path.join(E.DATA, "quals.json"), encoding="utf-8"))["groups"]
    except (OSError, ValueError, KeyError):
        return
    x = TX.get(lang, TX["en"])

    def nm(t, link=True):
        fr, flag, key = quals.TEAMS.get(t, (t, "", ""))
        s = f'{flag} {E.e(quals.name(t, lang))}'
        return f'<a href="pays/{key}.html">{s}</a>' if key else s
    rows = [(g, r) for g, v in sorted(G.items()) for r in v["table"]]
    ok = lambda r: r["q"] or r["h"]
    qual = sorted(((g, r) for g, r in rows if ok(r)), key=lambda y: quals.name(y[1]["team"], lang))
    n = len(qual)
    ql = "".join(f'<li>{nm(r["team"])} <small>({x["host"] if r["h"] else x["grp"] + " " + g})</small></li>' for g, r in qual)
    race = ""
    S = E._qsim(G) if hasattr(E, "_qsim") else None
    for g, v in sorted(G.items()):
        alive = [r for r in v["table"] if not ok(r) and not r["e"]]
        if alive:
            li = ""
            for r in alive:
                left = sum(1 for m in v["matches"] if m["hs"] is None and r["team"] in (m["home"], m["away"]))
                ch = ""
                if S and r["team"] in S["teams"]:
                    import qualsim
                    ch = f' · <a href="{qualsim.PAGE}">🔮 {qualsim.pct_txt(S["teams"][r["team"]]["pct"])}</a>'
                li += f'<li><b>{nm(r["team"])}</b> · {x["pts"].format(p=r["pts"], m=r["pts"] + 3 * left)} · {x["left"].format(n=left)}{ch}</li>'
            race += f'<h3><a href="eliminatoires/groupe-{g.lower()}.html">{x["grp"]} {g}</a></h3><ul>{li}</ul>'
    out = " ".join(f'<span class="chip">{nm(r["team"])}</span>' for g, r in rows if r["e"] and not ok(r))
    body = (f'<section class="hero"><h1>{x["h1"]}</h1><p>{x["lead"].format(n=n, r=24 - n)}</p></section>'
            + (E._qsim_teaser(lang, G, "") if hasattr(E, "_qsim_teaser") else "")
            + f'<article class="art"><h2>{x["q"]} ({n}/24)</h2><ol>{ql}</ol>'
            + (f'<h2>{x["race"]}</h2>{race}' if race else "") + (f'<h2>{x["out"]}</h2><p class="chips">{out}</p>' if out else "")
            + f'<p><a href="eliminatoires.html"><b>{x["full"]}</b></a></p><p class="meta">{x["note"]}</p></article>')
    with open(os.path.join(base_out, FN), "w", encoding="utf-8") as f:
        f.write(E.page(lang, FN, x["title"] + " | CanFoot", x["desc"].format(n=n), body, FN))
    urls.append(E.CFG["site"] + E.lang_prefix(lang) + FN)
