"""Temporaire : récupère les pages Wikipédia des éliminatoires pour mettre au point leur lecture."""
import os, urllib.request
os.makedirs("data/raw", exist_ok=True)
pages = ["2027_Africa_Cup_of_Nations_qualification"] + [f"2027_Africa_Cup_of_Nations_qualification_Group_{g}" for g in "ABCDEFGHIJKL"]
for p in pages:
    for kind, url in (("en", f"https://en.wikipedia.org/api/rest_v1/page/html/{p}"),):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "CanFootBot/1.0 (canfoot.live; contact xibaarfoot@gmail.com)"})
            raw = urllib.request.urlopen(req, timeout=30).read()
            open(f"data/raw/{p[-7:] if 'Group' in p else 'main'}.html", "wb").write(raw)
            print("ok", p, len(raw))
        except Exception as ex:
            print("ko", p, ex)
