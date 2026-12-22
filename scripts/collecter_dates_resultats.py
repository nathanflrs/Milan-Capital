#!/usr/bin/env python
"""
Dates officielles des résultats depuis 2010 : dépôts 8-K, rubrique 2.02, horodatés par la SEC.

    python scripts/collecter_dates_resultats.py <copie de logs> <dossier de sortie>

Écrit cik.json (titre → identifiants SEC, lus dans les listes Wikipédia de
l'époque) et sec/<cik>.json ([horodatage UTC, date de dépôt, période]). Relançable :
une société déjà collectée n'est pas redemandée. Environ 5 minutes, moins de 8
requêtes par seconde (limite de la SEC : 10).
"""
import sys, json, glob, re, io, time, threading, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd
hist, sortie = Path(sys.argv[1]), Path(sys.argv[2])
(sortie / "sec").mkdir(parents=True, exist_ok=True)
verrou, prochain = threading.Lock(), [0.0]
def lire(url, ua, pas=0.0):
    for essai in range(4):
        if pas:
            with verrou:
                attente = max(0.0, prochain[0] - time.time()); prochain[0] = max(time.time(), prochain[0]) + pas
            time.sleep(attente)
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": ua}), timeout=25).read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): return None
            time.sleep(3 * (essai + 1))
        except Exception: time.sleep(2 * (essai + 1))
    return None
L = [json.load(open(f)) for f in sorted(glob.glob(str(hist / "universe_cache/*.json")))]
L = [x for x in L if len(x["tickers"]) > 400]
# Assez de listes pour voir chaque titre au moins une fois, sans tout télécharger.
reste, choix = set().union(*[set(x["tickers"]) for x in L]), []
while reste:
    x = max(L, key=lambda y: len(reste & set(y["tickers"])))
    if not reste & set(x["tickers"]): break
    choix.append(x); reste -= set(x["tickers"])
print("listes à lire :", len(choix), flush=True)
def ciks(x):
    h = lire(f"https://en.wikipedia.org/w/index.php?oldid={x['revision_id']}", "research-client/1.0")
    out = {}
    if h is None: return x["as_of"], out
    h = h.decode(); T = pd.read_html(io.StringIO(h))[0]; col = [c for c in T.columns if str(c).strip() == "CIK"]
    for tr in re.findall(r"<tr.*?</tr>", h, re.S):
        td = re.findall(r"<t[dh].*?</t[dh]>", tr, re.S)
        if not td: continue
        sym = re.sub(r"<.*?>", "", td[0]).strip().replace(".", "-"); m = re.search(r"CIK=0*(\d+)", tr)
        if m: out[sym] = int(m.group(1))
    if col:
        for s, c in zip(T.iloc[:, 0], T[col[0]]):
            s = str(s).strip().replace(".", "-")
            if s not in out and str(c).split(".")[0].isdigit(): out[s] = int(str(c).split(".")[0])
    return x["as_of"], out
t0 = time.time(); paires = {}
with ThreadPoolExecutor(4) as p:
    for j, o in p.map(ciks, choix):
        for s, c in o.items(): paires.setdefault(s, set()).add(c)
# Sortis de l'indice avant que Wikipédia ne donne l'identifiant, mais même société cotée aujourd'hui.
# Les symboles réattribués depuis (S, NU, DV, SUN…) sont exclus : ce ne serait pas la bonne société.
SUITE = {"ANF": 1018840, "ATI": 1018963, "BTU": 1064728, "CLF": 764065, "CPRI": 1530721, "FHN": 36966, "GHC": 104889,
         "ITT": 216228, "KBH": 795266, "MBI": 814585, "NBR": 1163739, "NYT": 71691, "SLM": 1032033}
for s, c in SUITE.items():
    paires.setdefault(s, {c})
paires = {s: sorted(c) for s, c in paires.items()}
tous = set().union(*[set(x["tickers"]) for x in L])
(sortie / "cik.json").write_text(json.dumps(paires))
print(f"{len(set(paires) & tous)} titres sur {len(tous)} avec identifiant, {sum(len(c) > 1 for c in paires.values())} avec plusieurs, {time.time()-t0:.0f} s", flush=True)
def depots(c):
    f = sortie / "sec" / f"{c}.json"
    if f.exists(): return c, len(json.loads(f.read_text()))
    b = lire(f"https://data.sec.gov/submissions/CIK{c:010d}.json", "Mozilla/5.0 (compatible; research-client/1.0)", 0.14)
    if b is None: return c, -1
    d = json.loads(b); lots = [d["filings"]["recent"]]
    for x in d["filings"]["files"]:
        if x["filingTo"] >= "2010-01-01":
            b = lire("https://data.sec.gov/submissions/" + x["name"], "Mozilla/5.0 (compatible; research-client/1.0)", 0.14)
            if b is None: return c, -1
            lots.append(json.loads(b))
    ev = [[r["acceptanceDateTime"][i], r["filingDate"][i], r["reportDate"][i]] for r in lots for i in range(len(r["form"]))
          if r["form"][i] == "8-K" and "2.02" in (r["items"][i] or "") and r["filingDate"][i] >= "2010-01-01"]
    f.write_text(json.dumps(sorted(ev))); return c, len(ev)
liste = sorted({c for s, cs in paires.items() if s in tous for c in cs}); fait = []
with ThreadPoolExecutor(6) as p:
    for r in p.map(depots, liste):
        fait.append(r)
        if len(fait) % 100 == 0: print(len(fait), "/", len(liste), f"{time.time()-t0:.0f} s", flush=True)
print("FINI", len(fait), "sociétés,", sum(n for _, n in fait if n > 0), "publications,", sum(n < 0 for _, n in fait), "échecs,", sum(n == 0 for _, n in fait), "sans publication", f"{time.time()-t0:.0f} s")
