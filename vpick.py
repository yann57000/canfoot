"""Temporaire : cherche pour chaque légende des vidéos YouTube de chaînes officielles
et vérifie qu'elles s'intègrent (oEmbed). Résultat dans data/vpick.json."""
import json, re, urllib.parse, urllib.request, time

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
      "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8"}
OK = ["caf tv", "fifa", "france 24", "bein sports", "bbc", "afp", "africanews", "rfi", "canal+", "supersport",
      "sky sports", "olympics", "cnn", "eurosport", "rmc sport", "l'équipe", "lequipe", "tf1", "france tv", "dazn", "goal", "espn", "onze mondial"]


def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20).read().decode("utf-8", "replace")


def search(q):
    h = get("https://www.youtube.com/results?search_query=" + urllib.parse.quote(q) + "&hl=fr")
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", h, re.S)
    if not m:
        return []
    data = json.loads(m.group(1))
    out = []

    def walk(o):
        if isinstance(o, dict):
            if "videoRenderer" in o:
                v = o["videoRenderer"]
                t = "".join(r.get("text", "") for r in v.get("title", {}).get("runs", []))
                ch = "".join(r.get("text", "") for r in v.get("ownerText", {}).get("runs", []))
                d = v.get("lengthText", {}).get("simpleText", "")
                out.append({"id": v.get("videoId"), "t": t, "ch": ch, "d": d})
            for x in o.values():
                walk(x)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(data)
    return out


def embeddable(vid):
    try:
        j = json.loads(get("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote("https://www.youtube.com/watch?v=" + vid)))
        return j.get("author_name", "")
    except Exception:
        return None


P = json.load(open("people.json", encoding="utf-8"))
res = {}
for p in P["legends"]:
    n = p["name"]
    cands, seen = [], set()
    for q in (f"{n} CAF", f"{n} FIFA", f"{n} légende football", f"{n} AFCON"):
        try:
            for v in search(q):
                if v["id"] and v["id"] not in seen and any(k in v["ch"].lower() for k in OK):
                    seen.add(v["id"])
                    cands.append(v)
        except Exception as ex:
            print("search", n, ex)
        time.sleep(0.5)
    good = []
    for v in cands[:12]:
        a = embeddable(v["id"])
        if a is not None:
            good.append(dict(v, a=a))
    res[n] = good
    print(n, len(cands), len(good))
json.dump(res, open("data/vpick.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
