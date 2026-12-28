"""Réponses aux recherches les plus fréquentes sur la CAN : direct, chaînes TV, billets et visa, palmarès, « ça buzz ».

TV, billets et visa : informations vérifiées à la main (voir AS_OF), à revoir à chaque annonce de la CAF.
"""
import datetime as dt
import json
import os
import re
from zoneinfo import ZoneInfo

import quals

CSS = ("<style>.lm{background:#fff;border-radius:12px;margin:8px 0;padding:8px 12px;box-shadow:0 1px 2px #0000000d}.lm .h{display:flex;justify-content:space-between;gap:12px;font-size:12px;color:#5b6472}.lm .h span:last-child{white-space:nowrap}"
       ".lm .r{display:flex;gap:8px;padding:4px 0;font-size:15.5px;font-weight:600}.lm .r span{flex:1}.lm.on{border-left:4px solid #c62828}.lv{color:#c62828;font-weight:800}"
       ".st{width:100%;border-collapse:collapse;background:#fff;border-radius:12px;overflow:hidden;font-size:15px;margin:8px 0}.st td,.st th{padding:9px 10px;text-align:left;border-bottom:1px solid #eef0f3;vertical-align:top}.st th{font-size:11px;text-transform:uppercase;color:#5b6472}.st small{color:#5b6472}"
       ".ok{color:#1e7a3c;font-weight:700}.no{color:#9a5b00;font-weight:700}.faq{background:#fff;border-radius:12px;padding:12px 14px;margin:8px 0;box-shadow:0 1px 2px #0000000d}.faq h2,.faq h3{margin:0 0 4px;font-size:16.5px}.faq h2::after{display:none}.faq p{margin:0}</style>")

HCSS = ("<style>.ask{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.ask a{background:#fff;border:1px solid #d9dee6;border-radius:999px;padding:8px 13px;font-size:14px;font-weight:600;text-decoration:none;color:#0b2545}"
        ".lband{display:block;background:#c62828;color:#fff!important;border-radius:12px;padding:10px 14px;margin:12px 0;font-weight:800;text-decoration:none}.lband[hidden]{display:none}"
        ".buzz{margin:16px 0;background:#0b2545;border-radius:16px;padding:14px 16px;color:#fff}.buzz h2{margin:0 0 4px;font-size:19px;color:#f2c14e}.buzz h2::after{display:none}.buzz ol{list-style:none;margin:0;padding:0;counter-reset:b}"
        ".buzz li{counter-increment:b;border-top:1px solid #ffffff1f}.buzz li:first-child{border:0}.buzz a{display:grid;grid-template-columns:22px 1fr auto;column-gap:6px;padding:9px 0;color:#fff;text-decoration:none}"
        ".buzz a:before{content:counter(b);font-weight:800;color:#f2c14e}.buzz b{font-size:15.5px}.buzz i{font-style:normal;font-size:12px;color:#f2c14e;align-self:center}"
        ".buzz a span{grid-column:2/4;font-size:14px;line-height:1.35;color:#d3dbe6;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}</style>")


def _dump(o):
    return json.dumps(o, ensure_ascii=False).replace("</", "<\\/")


def nm(t, lang, flag=True):
    fr, fl, _ = quals.TEAMS.get(t, (t, "", ""))
    return (fl + " " if flag and fl else "") + quals.name(t, lang)


def _write(E, lang, urls, base_out, rel, title, desc, body, ld=None):
    with open(os.path.join(base_out, rel), "w", encoding="utf-8") as f:
        f.write(E.page(lang, rel, title + " | " + E.CFG["name"], desc, body, rel, ld=ld))
    urls.append(E.CFG["site"] + E.lang_prefix(lang) + rel)


def _faq(E, items):
    """bloc questions-réponses + données structurées"""
    h = "".join(f'<div class="faq"><h3>{E.e(q)}</h3><p>{E.e(a)}</p></div>' for q, a in items)
    return h, [{"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in items]}]


# ---------------------------------------------------------------- direct

LV = {
    "fr": {"title": "CAN en direct : scores live et prochains matchs", "h1": "CAN en direct", "sub": "Éliminatoires et phase finale : les scores, minute par minute, à votre heure.",
           "desc": "Scores en direct de la CAN et des éliminatoires de la CAN 2027 : matchs du jour, résultats et prochains matchs à votre heure. Gratuit.",
           "live": "En cours", "next": "À venir", "done": "Résultats", "ht": "Mi-temps", "none": "Pas de match de CAN en ce moment.", "up": "Les prochains matchs des éliminatoires", "err": "Les scores ne sont pas disponibles pour l'instant.",
           "load": "Chargement des scores…", "src": "Scores : ESPN, actualisés toutes les 45 secondes. Calendrier : Wikipédia.", "band": ["{n} match en direct", "{n} matchs en direct"], "all": "Tous les groupes et classements →", "tv": "Sur quelle chaîne ? →"},
    "en": {"title": "AFCON live scores and next fixtures", "h1": "AFCON live", "sub": "Qualifiers and finals: scores minute by minute, in your local time.",
           "desc": "AFCON live scores: AFCON 2027 qualifiers today, results and upcoming fixtures in your local time. Free.",
           "live": "Live now", "next": "Coming up", "done": "Results", "ht": "Half-time", "none": "No AFCON match right now.", "up": "Next AFCON 2027 qualifiers", "err": "Scores are not available right now.",
           "load": "Loading scores…", "src": "Scores: ESPN, refreshed every 45 seconds. Fixtures: Wikipedia.", "band": ["{n} match live now", "{n} matches live now"], "all": "All groups and standings →", "tv": "What channel is it on? →"}}
ALIAS = {"Cape Verde Islands": "Cape Verde", "Cabo Verde": "Cape Verde", "Congo DR": "DR Congo", "Congo Republic": "Congo", "Republic of the Congo": "Congo", "The Gambia": "Gambia", "Côte d'Ivoire": "Ivory Coast", "Cote d'Ivoire": "Ivory Coast"}
FETCH = ("var U='https://site.api.espn.com/apis/site/v2/sports/soccer/';function get(cb){Promise.all(['caf.nations','caf.nations_qual'].map(function(l){return fetch(U+l+'/scoreboard').then(function(r){return r.ok?r.json():null}).catch(function(){return null})}))"
         ".then(function(a){if(!a[0]&&!a[1]){cb(null);return}var o=[];a.forEach(function(j){((j&&j.events)||[]).forEach(function(ev){var c=ev.competitions&&ev.competitions[0];if(!c)return;var s={};(c.competitors||[]).forEach(function(t){s[t.homeAway]=t});"
         "if(!s.home||!s.away)return;var st=(ev.status&&ev.status.type)||{};o.push({d:new Date(ev.date),s:st.state||'pre',ht:/^(HT|Halftime)$/i.test(st.shortDetail||''),k:(ev.status&&ev.status.displayClock)||'',h:s.home.team.displayName,a:s.away.team.displayName,x:s.home.score,y:s.away.score,v:(c.venue&&c.venue.fullName)||''})})});cb(o)})}")


def live_page(E, lang, urls, base_out):
    x = LV[lang if lang in LV else "en"]
    names = {t: nm(t, lang) for t in quals.TEAMS}
    names.update({a: names[t] for a, t in ALIAS.items() if t in names})
    try:
        G = json.load(open(os.path.join(E.DATA, "quals.json"), encoding="utf-8"))["groups"]
    except (OSError, ValueError, KeyError):
        G = {}
    today = E.NOW.date().isoformat()
    fut = sorted(((m["date"], g, m) for g, v in G.items() for m in v["matches"] if m["hs"] is None and m["date"] and m["date"][:10] >= today), key=lambda y: (y[0], y[1]))
    days = sorted({d[:10] for d, _, _ in fut})[:2]
    tt = E.T.get(lang, E.T["en"])
    up = ""
    for d in days:
        o = dt.date.fromisoformat(d)
        up += f'<h3>{tt["days"][o.weekday()].capitalize()} {o.day} {tt["months"][o.month - 1]} {o.year}</h3>'
        for iso, g, m in fut:
            if iso[:10] == d:
                hour = f'<span data-u="{iso}"></span>' if iso[11:16] not in ("", "00:00") else "<span></span>"
                up += f'<div class="lm"><div class="h"><span><a href="eliminatoires/groupe-{g.lower()}.html">{ {"fr": "Groupe", "sw": "Kundi"}.get(lang, "Group") } {g}</a></span>{hour}</div><div class="r"><span>{E.e(nm(m["home"], lang))} – {E.e(nm(m["away"], lang))}</span></div></div>'
    js = ("<script>(function(){var X=" + _dump({k: x[k] for k in ("live", "next", "done", "ht", "err")}) + ",N=" + _dump(names) + ",G=" + json.dumps(lang) + ";" + FETCH +
          "function h(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){return'&#'+c.charCodeAt(0)+';'})}"
          "function card(m){var t=m.s==='in'?'<span class=\"lv\">● '+h(m.ht?X.ht:(m.k||X.live))+'</span>':'<span>'+h(m.d.toLocaleDateString(G,{weekday:'short',day:'numeric',month:'short'}))+(m.s==='pre'?' · '+m.d.toLocaleTimeString(G,{hour:'2-digit',minute:'2-digit'}):'')+'</span>';"
          "var sc=function(v){return m.s==='pre'?'':'<b>'+h(v)+'</b>'};return'<div class=\"lm'+(m.s==='in'?' on':'')+'\"><div class=\"h\"><span>'+h(m.v)+'</span>'+t+'</div><div class=\"r\"><span>'+h(N[m.h]||m.h)+'</span>'+sc(m.x)+'</div><div class=\"r\"><span>'+h(N[m.a]||m.a)+'</span>'+sc(m.y)+'</div></div>'}"
          "function go(){get(function(o){var b=document.getElementById('lv');if(!o){if(!b.dataset.ok)b.innerHTML='<p class=\"meta\">'+h(X.err)+'</p>';return}b.dataset.ok=1;var n=Date.now(),H=36e5,s='';"
          "[[X.live,o.filter(function(m){return m.s==='in'})],[X.next,o.filter(function(m){return m.s==='pre'&&m.d-n<72*H&&m.d-n>-3*H}).sort(function(p,q){return p.d-q.d})],[X.done,o.filter(function(m){return m.s==='post'&&n-m.d<96*H}).sort(function(p,q){return q.d-p.d})]]"
          ".forEach(function(g){if(g[1].length)s+='<h2>'+h(g[0])+' ('+g[1].length+')</h2>'+g[1].map(card).join('')});b.innerHTML=s;document.getElementById('nolive').hidden=!!s})}"
          "document.querySelectorAll('[data-u]').forEach(function(e){e.textContent=new Date(e.dataset.u).toLocaleTimeString(G,{hour:'2-digit',minute:'2-digit'})});"
          "go();setInterval(function(){if(!document.hidden)go()},45000);document.addEventListener('visibilitychange',function(){if(!document.hidden)go()})})()</script>")
    body = (CSS + f'<section class="hero"><h1>{x["h1"]}</h1><p>{x["sub"]}</p></section><div id="lv" aria-live="polite"><p class="meta">{x["load"]}</p></div><p id="nolive">{x["none"]}</p>'
            + (f'<h2>{x["up"]}</h2>{up}' if up else "") + f'<p><a href="eliminatoires.html">{x["all"]}</a><br><a href="can-tv.html">{x["tv"]}</a></p><p class="meta">{x["src"]}</p>' + js)
    _write(E, lang, urls, base_out, "direct.html", x["title"], x["desc"], body)


# ---------------------------------------------------------------- chaînes TV

TV = {
    "fr": {"title": "CAN 2027 : quelle chaîne TV ? Diffuseurs par pays et horaires", "h1": "CAN 2027 : sur quelle chaîne ?", "sub": "Les diffuseurs pays par pays, gratuits et payants, et l'heure des matchs chez vous.",
           "desc": "CAN 2027 à la télé : beIN SPORTS en France, Canal+ et SuperSport en Afrique, chaînes gratuites, DAZN en Allemagne et en Suisse. Diffuseurs par pays et décalage horaire.",
           "c": "Pays", "ch": "Chaîne", "conf": "confirmé", "wait": "pas encore annoncé", "city": "Ville", "tz": "Quelle heure chez vous ?", "tzs": "Les horaires des matchs ne sont pas encore fixés. Pour un coup d'envoi à 16 h ou à 20 h à Nairobi, il sera :",
           "note": "Situation au 28 décembre 2026. Cette page est mise à jour à chaque annonce.", "live": "Les scores en direct →", "faq": "Les questions fréquentes",
           "rows": [("🇫🇷", "France", "beIN SPORTS, tous les matchs (payant)", 1), ("🌍", "Afrique francophone (au sud du Sahara)", "Canal+ (payant) et chaînes nationales gratuites, liste à venir", 1),
                    ("🌍", "Afrique anglophone et lusophone", "SuperSport (payant) et chaînes nationales gratuites, liste à venir", 1), ("🇰🇪", "Kenya, Tanzanie, Ouganda", "Diffusion gratuite prévue dans les trois pays hôtes, chaînes à venir ; SuperSport (payant)", 1),
                    ("🇲🇦", "Maroc, Algérie, Tunisie, Égypte et Moyen-Orient", "beIN SPORTS a diffusé les dernières éditions ; détail pour 2027 à confirmer", 0),
                    ("🇩🇪", "Allemagne, Autriche, Suisse", "DAZN (payant)", 1), ("🇬🇧", "Royaume-Uni", "Channel 4 avait diffusé la CAN 2025 gratuitement", 0),
                    ("🇧🇪", "Belgique, Espagne, Italie, Portugal, Pays-Bas", "Diffuseur 2027 inconnu à ce jour", 0), ("🇺🇸", "États-Unis, Canada", "beIN SPORTS montre les éliminatoires ; la phase finale n'est pas attribuée", 0)],
           "q": [("La CAN 2027 sera-t-elle gratuite à la télé en France ?", "Non, à ce jour. beIN SPORTS a les droits de la CAN 2027 en France et il faut un abonnement. Aucune chaîne gratuite n'est annoncée."),
                 ("Peut-on voir la CAN 2027 gratuitement en Afrique ?", "Oui, c'est prévu. La CAF a confié les droits gratuits au sud du Sahara à MEL et MBS, qui doivent signer avec des chaînes nationales dans au moins 40 pays. La liste des chaînes n'est pas encore publiée."),
                 ("À quelle heure seront les matchs ?", "La CAF n'a pas encore publié les horaires. Le Kenya, la Tanzanie et l'Ouganda ont une heure d'avance sur Paris en été et trois heures d'avance sur Dakar et Abidjan.")]},
    "en": {"title": "AFCON 2027: what TV channel? Broadcasters by country and times", "h1": "AFCON 2027: what channel is it on?", "sub": "Broadcasters country by country, free and pay-TV, and kick-off times where you live.",
           "desc": "AFCON 2027 on TV: SuperSport, Canal+ and free channels in Africa, beIN SPORTS in France, DAZN in Germany, and what we know for the UK and the US. Broadcasters by country and time zones.",
           "c": "Country", "ch": "Channel", "conf": "confirmed", "wait": "not announced yet", "city": "City", "tz": "What time is it where you live?", "tzs": "Kick-off times are not set yet. For a 4pm or 8pm kick-off in Nairobi, it will be:",
           "note": "As of 28 December 2026. This page is updated after every announcement.", "live": "Live scores →", "faq": "Common questions",
           "rows": [("🇰🇪", "Kenya, Tanzania, Uganda", "Free-to-air coverage planned in all three host countries, channels to be named; SuperSport (pay-TV)", 1), ("🌍", "Nigeria, Ghana, South Africa and other English- and Portuguese-speaking countries", "SuperSport (pay-TV) and free national channels, list to come", 1),
                    ("🌍", "French-speaking sub-Saharan Africa", "Canal+ (pay-TV) and free national channels, list to come", 1), ("🇲🇦", "Morocco, Algeria, Tunisia, Egypt and the Middle East", "beIN SPORTS showed recent editions; 2027 details to be confirmed", 0),
                    ("🇬🇧", "United Kingdom", "Channel 4 showed AFCON 2025 for free", 0), ("🇫🇷", "France", "beIN SPORTS, every match (pay-TV)", 1), ("🇩🇪", "Germany, Austria, Switzerland", "DAZN (pay-TV)", 1),
                    ("🇧🇪", "Belgium, Spain, Italy, Portugal, Netherlands", "2027 broadcaster not known yet", 0), ("🇺🇸", "United States, Canada", "beIN SPORTS shows the qualifiers; rights to the finals not announced", 0)],
           "q": [("Will AFCON 2027 be free on TV in Africa?", "That is the plan. CAF gave the free-to-air rights south of the Sahara to MEL and MBS, who must sign with national channels in at least 40 countries. The list of channels has not been published yet."),
                 ("What channel is AFCON 2027 on in the UK?", "It has not been announced. Channel 4 showed every match of AFCON 2025 for free, but the 2027 rights have not been confirmed."),
                 ("What time will the matches kick off?", "CAF has not published kick-off times. In June, Kenya, Tanzania and Uganda are two hours ahead of London and Lagos and one hour ahead of Johannesburg.")]}}
CITY = {"fr": [("Nairobi, Dar es Salaam, Kampala", "Africa/Nairobi"), ("Paris, Bruxelles, Genève", "Europe/Paris"), ("Dakar, Abidjan, Bamako, Ouagadougou", "Africa/Dakar"), ("Rabat, Casablanca", "Africa/Casablanca"), ("Alger, Tunis", "Africa/Algiers"),
               ("Douala, Kinshasa, Libreville, Cotonou", "Africa/Douala"), ("Antananarivo, Moroni", "Indian/Antananarivo"), ("Londres", "Europe/London"), ("Montréal, New York", "America/Toronto")],
        "en": [("Nairobi, Dar es Salaam, Kampala", "Africa/Nairobi"), ("Lagos, Abuja", "Africa/Lagos"), ("Accra", "Africa/Accra"), ("Johannesburg, Harare, Lusaka", "Africa/Johannesburg"), ("Cairo", "Africa/Cairo"), ("Addis Ababa", "Africa/Addis_Ababa"),
               ("London", "Europe/London"), ("Paris, Brussels, Madrid, Rome", "Europe/Paris"), ("New York, Toronto", "America/New_York"), ("Dubai", "Asia/Dubai")]}


def tv_page(E, lang, urls, base_out):
    x = TV[lang if lang in TV else "en"]
    K = [dt.datetime(2027, 6, 20, h, 0, tzinfo=ZoneInfo("Africa/Nairobi")) for h in (16, 20)]
    hm = lambda t, z: (lambda l: f"{l.hour} h" if lang == "fr" else l.strftime("%H:%M") if lang == "sw" else l.strftime("%-I%p").lower())(t.astimezone(ZoneInfo(z)))
    rows = "".join(f'<tr><td>{f} {E.e(c)}</td><td><b>{E.e(t)}</b><br><small class="{"ok" if ok else "no"}">{"✓ " + x["conf"] if ok else x["wait"]}</small></td></tr>' for f, c, t, ok in x["rows"])
    ci = "".join(f"<tr><td>{E.e(n)}</td><td>{hm(K[0], z)}</td><td>{hm(K[1], z)}</td></tr>" for n, z in CITY.get(lang, CITY["en"]))
    fh, ld = _faq(E, x["q"])
    body = (CSS + f'<section class="hero"><h1>{x["h1"]}</h1><p>{x["sub"]}</p></section><table class="st"><tr><th>{x["c"]}</th><th>{x["ch"]}</th></tr>{rows}</table><p class="meta">{x["note"]}</p>'
            f'<h2>{x["tz"]}</h2><p>{x["tzs"]}</p><table class="st"><tr><th>{x["city"]}</th><th></th><th></th></tr>{ci}</table><h2>{x["faq"]}</h2>{fh}<p><a href="direct.html">{x["live"]}</a></p>')
    _write(E, lang, urls, base_out, "can-tv.html", x["title"], x["desc"], body, ld)


# ---------------------------------------------------------------- billets et visa

TK = {
    "fr": {"title": "Billets CAN 2027 : date de vente, prix, visa et Fan ID", "h1": "Billets et visa pour la CAN 2027", "sub": "Où en est la billetterie, quel visa demander et comment éviter les arnaques.",
           "desc": "Billets CAN 2027 : la vente n'est pas ouverte, aucun site officiel n'est annoncé. Ce qu'on sait sur les prix, le Fan ID et le visa pour le Kenya, la Tanzanie et l'Ouganda.",
           "b": "Les billets", "v": "Le visa, pays par pays", "alert": "⚠️ Au 28 décembre 2026, aucun billet officiel n'est en vente. Tout site qui en vend n'est pas un vendeur officiel.",
           "q": [("Quand les billets de la CAN 2027 seront-ils en vente ?", "La CAF n'a pas donné de date. Elle a lancé un appel d'offres pour choisir son service de billetterie. Le calendrier match par match dépend du tirage au sort de la phase finale, qui n'a pas encore de date non plus."),
                 ("Combien coûtera un billet ?", "Aucun prix n'est publié. Méfiez-vous des tarifs qui circulent : ce sont des estimations."),
                 ("Faudra-t-il un Fan ID ?", "Les organisateurs prévoient un Fan ID lié au billet, comme lors des dernières CAN, mais la procédure n'est pas ouverte. Attendez l'annonce de la CAF."),
                 ("Peut-on déjà réserver son voyage ?", "Prenez des réservations annulables : on ne sait pas encore quelle équipe jouera dans quelle ville.")],
           "vr": [("🇰🇪 Kenya", "Une autorisation de voyage électronique (eTA) à demander en ligne avant le départ. La plupart des Africains en sont dispensés."),
                  ("🇺🇬 Ouganda", "Un e-visa. Le gouvernement a annoncé la gratuité des frais pendant trois mois autour du tournoi ; les modalités restent à confirmer."),
                  ("🇹🇿 Tanzanie", "Un e-visa pour la plupart des nationalités."),
                  ("🤝 Visa « Pamoja »", "Les trois pays préparent un visa commun pour circuler de l'un à l'autre. Il n'est pas encore en place.")],
           "vn": "Les règles dépendent de votre passeport et peuvent changer : vérifiez sur les sites officiels d'immigration des trois pays. Demandez aussi à un centre de vaccination ce qu'il faut pour la fièvre jaune et le paludisme.",
           "more": "Les stades et les villes hôtes →", "cal": "Les dates clés →"},
    "en": {"title": "AFCON 2027 tickets: sale date, prices, visa and Fan ID", "h1": "AFCON 2027 tickets and visas", "sub": "Where ticket sales stand, which visa you need and how to avoid scams.",
           "desc": "AFCON 2027 tickets are not on sale yet and no official site has been announced. What we know about prices, Fan ID and visas for Kenya, Tanzania and Uganda.",
           "b": "Tickets", "v": "Visas, country by country", "alert": "⚠️ As of 28 December 2026, no official tickets are on sale. Any site selling them is not an official seller.",
           "q": [("When do AFCON 2027 tickets go on sale?", "CAF has not given a date. It has put its ticketing service out to tender. The match-by-match schedule depends on the finals draw, which has no date yet either."),
                 ("How much will AFCON 2027 tickets cost?", "No prices have been published. Be careful with the figures going around: they are estimates."),
                 ("Will I need a Fan ID?", "Organisers plan a Fan ID linked to the ticket, as at recent tournaments, but registration is not open. Wait for CAF's announcement."),
                 ("Can I book my trip now?", "Choose bookings you can cancel: nobody knows yet which team will play in which city.")],
           "vr": [("🇰🇪 Kenya", "An electronic travel authorisation (eTA), requested online before you travel. Most Africans are exempt."),
                  ("🇺🇬 Uganda", "An e-visa. The government has announced a three-month fee waiver around the tournament; details are still to be confirmed."),
                  ("🇹🇿 Tanzania", "An e-visa for most nationalities."),
                  ("🤝 'Pamoja' visa", "The three countries are preparing a joint visa to move between them. It is not in place yet.")],
           "vn": "Rules depend on your passport and can change: check the official immigration websites of the three countries. Ask a travel clinic about yellow fever and malaria too.",
           "more": "Stadiums and host cities →", "cal": "Key dates →"}}


def tickets_page(E, lang, urls, base_out):
    x = TK[lang if lang in TK else "en"]
    fh, ld = _faq(E, x["q"])
    v = "".join(f'<div class="faq"><h3>{E.e(a)}</h3><p>{E.e(b)}</p></div>' for a, b in x["vr"])
    body = (CSS + f'<section class="hero"><h1>{x["h1"]}</h1><p>{x["sub"]}</p></section><p><b>{x["alert"]}</b></p><h2>{x["b"]}</h2>{fh}<h2>{x["v"]}</h2>{v}<p class="meta">{x["vn"]}</p>'
            f'<p><a href="stades.html">{x["more"]}</a><br><a href="calendrier.html">{x["cal"]}</a></p>')
    _write(E, lang, urls, base_out, "billets-visa.html", x["title"], x["desc"], body, ld)


# ---------------------------------------------------------------- palmarès

# année, hôte, vainqueur, finaliste, score (t = tirs au but, p = après prolongation, g = poule finale, r = finale rejouée)
W = [(1957, "Sudan", "Egypt", "Ethiopia", "4-0", ""), (1959, "Egypt", "Egypt", "Sudan", "2-1", "g"), (1962, "Ethiopia", "Ethiopia", "Egypt", "4-2", "p"), (1963, "Ghana", "Ghana", "Sudan", "3-0", ""),
     (1965, "Tunisia", "Ghana", "Tunisia", "3-2", "p"), (1968, "Ethiopia", "DR Congo", "Ghana", "1-0", ""), (1970, "Sudan", "Sudan", "Ghana", "1-0", ""), (1972, "Cameroon", "Congo", "Mali", "3-2", ""),
     (1974, "Egypt", "DR Congo", "Zambia", "2-2, 2-0", "r"), (1976, "Ethiopia", "Morocco", "Guinea", "1-1", "g"), (1978, "Ghana", "Ghana", "Uganda", "2-0", ""), (1980, "Nigeria", "Nigeria", "Algeria", "3-0", ""),
     (1982, "Libya", "Ghana", "Libya", "1-1 (7-6)", "t"), (1984, "Ivory Coast", "Cameroon", "Nigeria", "3-1", ""), (1986, "Egypt", "Egypt", "Cameroon", "0-0 (5-4)", "t"), (1988, "Morocco", "Cameroon", "Nigeria", "1-0", ""),
     (1990, "Algeria", "Algeria", "Nigeria", "1-0", ""), (1992, "Senegal", "Ivory Coast", "Ghana", "0-0 (11-10)", "t"), (1994, "Tunisia", "Nigeria", "Zambia", "2-1", ""), (1996, "South Africa", "South Africa", "Tunisia", "2-0", ""),
     (1998, "Burkina Faso", "Egypt", "South Africa", "2-0", ""), (2000, "Ghana|Nigeria", "Cameroon", "Nigeria", "2-2 (4-3)", "t"), (2002, "Mali", "Cameroon", "Senegal", "0-0 (3-2)", "t"), (2004, "Tunisia", "Tunisia", "Morocco", "2-1", ""),
     (2006, "Egypt", "Egypt", "Ivory Coast", "0-0 (4-2)", "t"), (2008, "Ghana", "Egypt", "Cameroon", "1-0", ""), (2010, "Angola", "Egypt", "Ghana", "1-0", ""), (2012, "Gabon|Equatorial Guinea", "Zambia", "Ivory Coast", "0-0 (8-7)", "t"),
     (2013, "South Africa", "Nigeria", "Burkina Faso", "1-0", ""), (2015, "Equatorial Guinea", "Ivory Coast", "Ghana", "0-0 (9-8)", "t"), (2017, "Gabon", "Cameroon", "Egypt", "2-1", ""), (2019, "Egypt", "Algeria", "Senegal", "1-0", ""),
     (2021, "Cameroon", "Senegal", "Egypt", "0-0 (4-2)", "t"), (2023, "Ivory Coast", "Ivory Coast", "Nigeria", "2-1", ""), (2025, "Morocco", "Senegal", "Morocco", "1-0", "p")]
PL = {"fr": {"title": "Palmarès de la CAN : tous les vainqueurs depuis 1957", "h1": "Palmarès de la CAN", "sub": "Tous les vainqueurs de la Coupe d'Afrique des nations, de 1957 à aujourd'hui.",
             "desc": "Qui a gagné la CAN ? Tous les vainqueurs depuis 1957, année par année, avec le finaliste, le score et le pays hôte. Et le classement des pays les plus titrés.",
             "rank": "Les pays les plus titrés", "t": "titres|titre", "all": "Année par année", "y": "Année", "w": "Vainqueur", "f": "Finale", "h": "Hôte", "bt": "contre",
             "S": {"t": "t.a.b.", "p": "a.p.", "g": "poule finale", "r": "finale rejouée"},
             "q": [("Quel pays a gagné le plus de CAN ?", "L'Égypte, avec 7 titres : 1957, 1959, 1986, 1998, 2006, 2008 et 2010."), ("Qui a gagné la dernière CAN ?", "Le Sénégal, vainqueur du Maroc 1-0 après prolongation en finale de la CAN 2025. La CAF avait ensuite donné le titre au Maroc sur tapis vert, mais le Tribunal arbitral du sport l'a rendu au Sénégal le 24 novembre 2026."),
                   ("Qui est le meilleur buteur de l'histoire de la CAN ?", "Le Camerounais Samuel Eto'o, avec 18 buts, devant l'Ivoirien Laurent Pokou (14) et le Nigérian Rashidi Yekini (13).")], "faq": "Les questions fréquentes"},
      "en": {"title": "AFCON winners list: every champion since 1957", "h1": "AFCON winners", "sub": "Every Africa Cup of Nations champion, from 1957 to today.",
             "desc": "Who has won AFCON? Every winner since 1957, year by year, with the runner-up, the score and the host country, plus the most successful nations.",
             "rank": "Most successful countries", "t": "titles|title", "all": "Year by year", "y": "Year", "w": "Winner", "f": "Final", "h": "Host", "bt": "v",
             "S": {"t": "pens", "p": "a.e.t.", "g": "final group", "r": "replay"},
             "q": [("Which country has won the most AFCON titles?", "Egypt, with 7: 1957, 1959, 1986, 1998, 2006, 2008 and 2010."), ("Who won the last AFCON?", "Senegal, who beat Morocco 1-0 after extra time in the AFCON 2025 final. CAF later awarded the title to Morocco, but the Court of Arbitration for Sport gave it back to Senegal on 24 November 2026."),
                   ("Who is the all-time top scorer at AFCON?", "Cameroon's Samuel Eto'o with 18 goals, ahead of Ivory Coast's Laurent Pokou (14) and Nigeria's Rashidi Yekini (13).")], "faq": "Common questions"}}


def winners_page(E, lang, urls, base_out):
    x = PL[lang if lang in PL else "en"]
    by = {}
    for w in W:
        by.setdefault(w[2], []).append(w[0])
    many, one = x["t"].split("|")
    lk = lambda t: (f'<a href="pays/{quals.TEAMS[t][2]}.html">{E.e(nm(t, lang))}</a>' if quals.TEAMS.get(t, ("", "", ""))[2] else E.e(nm(t, lang)))
    rk = "".join(f'<tr><td>{lk(t)}</td><td><b>{len(ys)} {many if len(ys) > 1 else one}</b><br><small>{", ".join(map(str, ys))}</small></td></tr>' for t, ys in sorted(by.items(), key=lambda k: (-len(k[1]), -k[1][-1])))
    yr = "".join(f'<tr><td><b>{y}</b></td><td>🏆 {lk(w)}<br><small>{x["bt"]} {E.e(nm(f, lang))} · {s}{" " + x["S"][k] if k else ""}</small></td><td><small>{E.e(" / ".join(nm(h, lang) for h in ho.split("|")))}</small></td></tr>' for y, ho, w, f, s, k in reversed(W))
    fh, ld = _faq(E, x["q"])
    body = (CSS + f'<section class="hero"><h1>{x["h1"]}</h1><p>{x["sub"]}</p></section><h2>{x["rank"]}</h2><table class="st">{rk}</table><h2>{x["all"]}</h2><table class="st"><tr><th>{x["y"]}</th><th>{x["w"]}</th><th>{x["h"]}</th></tr>{yr}</table><h2>{x["faq"]}</h2>{fh}')
    _write(E, lang, urls, base_out, "palmares.html", x["title"], x["desc"], body, ld)


# ---------------------------------------------------------------- accueil : bandeau direct, questions, « ça buzz »

HM = {"fr": {"ask": [("can-tv.html", "📺 Sur quelle chaîne ?"), ("billets-visa.html", "🎟️ Billets et visa"), ("pays-qualifies.html", "✅ Pays qualifiés"), ("palmares.html", "🏆 Palmarès"), ("direct.html", "🔴 Direct")], "bz": ("Ça buzz en ce moment", "{n} médias en parlent")},
      "en": {"ask": [("can-tv.html", "📺 What channel?"), ("billets-visa.html", "🎟️ Tickets and visas"), ("pays-qualifies.html", "✅ Qualified teams"), ("palmares.html", "🏆 Past winners"), ("direct.html", "🔴 Live")], "bz": ("Trending now", "{n} outlets covering it")}}


def home(E, news, lang):
    x, v = HM[lang if lang in HM else "en"], LV[lang if lang in LV else "en"]
    band = ('<a class="lband" id="lband" href="direct.html" hidden></a>' + f"<script>(function(){{var B={_dump(v['band'])};{FETCH}function go(){{get(function(o){{if(!o)return;var n=o.filter(function(m){{return m.s==='in'}}).length,b=document.getElementById('lband');"
            "b.hidden=!n;b.textContent='● '+B[n>1?1:0].replace('{n}',n)+' →'})}go();setInterval(function(){if(!document.hidden)go()},90000)})()</script>")
    return HCSS + band + '<div class="ask">' + "".join(f'<a href="{u}">{t}</a>' for u, t in x["ask"]) + "</div>" + buzz(E, news, lang, x["bz"])


def buzz(E, news, lang, lab, hours=36, need=3, top=4):
    try:
        clean = lambda s: " " + re.sub(r"[^a-z0-9]+", " ", E.norm(s)) + " "
        recent = [(n, clean(n["t"])) for n in news if dt.datetime.fromisoformat(n["d"]) >= E.NOW - dt.timedelta(hours=hours)]
        une = E.headline(news)[0] or {}
        ut = clean(une.get("t", ""))
        T = [(f'{c["flag"]} {c.get(lang, c["en"])}', [clean(w) for w in c["w"]]) for c in E.CFG.get("countries", [])]
        T += [("CAN 2028" if lang == "fr" else "AFCON 2028", [" can 2028 ", " afcon 2028 ", " 2028 "]), ("Patrice Motsepe", [" motsepe "])]
        try:
            P = json.load(open(os.path.join(E.ROOT, "people.json"), encoding="utf-8"))
            T += [(p["name"], [clean(p["name"])]) for p in P.get("stars", [])]
        except (OSError, ValueError):
            pass
        found = []
        for name, keys in T:
            hit = [n for n, t in recent if any(k in t for k in keys)]
            ns = len({n["s"] for n in hit})
            if ns >= need and not any(k in ut for k in keys):
                fresh = sum(1 for n in hit if dt.datetime.fromisoformat(n["d"]) > E.NOW - dt.timedelta(hours=8))
                found.append((ns * 2 + fresh + len(hit) * .5, ns, name, hit))
        li, used, shown = "", {une.get("u")}, 0
        for _, ns, name, hit in sorted(found, key=lambda y: (-y[0], y[2])):
            left = [n for n in hit if n["u"] not in used]
            if len(left) < 2 or shown >= top:
                continue
            n = sorted(left, key=lambda n: (len(n["t"]) > 110, -dt.datetime.fromisoformat(n["d"]).timestamp()))[0]
            used.update(z["u"] for z in hit)
            shown += 1
            li += f'<li><a href="{E.e(n["u"])}" target="_blank" rel="noopener"><b>{E.e(name)}</b><i>{lab[1].format(n=ns)}</i><span>{E.e(n["t"])}</span></a></li>'
        if not li and need > 2:                             # journée calme : on accepte les sujets repris par 2 médias
            return buzz(E, news, lang, lab, hours, 2, top)
        return f'<section class="buzz"><h2>🔥 {lab[0]}</h2><ol>{li}</ol></section>' if li else ""
    except Exception as ex:
        print("   buzz :", repr(ex)[:200])
        return ""


def build(E, lang, urls, base_out):
    live_page(E, lang, urls, base_out)
    tv_page(E, lang, urls, base_out)
    tickets_page(E, lang, urls, base_out)
    winners_page(E, lang, urls, base_out)
