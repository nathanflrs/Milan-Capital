#!/usr/bin/env python
"""
L'iron butterfly exact du vendeur, rejoué sur de vrais prix d'options.

    python -m scripts.test_iron_butterfly_exact

Protocole : docs/desk/iron_butterfly_exact.md, commité (c903d95) AVANT ce script.
Rien n'est réglé ici qui n'y soit écrit.

Données (dossier MILAN_DONNEES, sinon logs/desk_cache/iron_butterfly/) :
  dolt/b_*.json   chaînes SPY du vendredi, DoltHub post-no-preference/options
  BFLY.csv        CBOE ; SPY.json, SP500TR.json : Yahoo ; VIXCLS.csv, DTB3.csv : FRED
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from src.options.risque import mes_a_trader

ROOT = Path(__file__).resolve().parent.parent
DOSSIER = Path(os.environ.get("MILAN_DONNEES", ROOT / "logs/desk_cache/iron_butterfly"))

DTE_MIN, DTE_MAX, DTE_CIBLE, DTE_SORTIE = 25, 35, 30, 7
AILES = 2.5
ECART = 0.011           # milieu → prix affiché, en part du crédit (photos XSP)
COMMISSION = 11.0       # $ par lot, aller-retour
FRAIS_MES = 2.0         # $ par contrat traité
MULT, UNITES_MES = 100, 50
VEGA_CIBLE = 0.0011
BLOC, TIRAGES, GRAINE = 8, 10_000, 20261223
SEM = 52


# ── Black (sur le prix à terme) ──────────────────────────────────────────────
def N(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def black(F, K, T, s, t, r):
    """(prix, delta par rapport au terme, vega par point)."""
    if T <= 0 or s <= 0:
        v = max(F - K, 0) if t == "C" else max(K - F, 0)
        return v, (float(F > K) if t == "C" else -float(F < K)), 0.0
    q = s * math.sqrt(T)
    d1 = math.log(F / K) / q + q / 2
    a = math.exp(-r * T)
    vega = a * F * math.exp(-d1 * d1 / 2) / math.sqrt(2 * math.pi) * math.sqrt(T) / 100
    if t == "C":
        return a * (F * N(d1) - K * N(d1 - q)), a * N(d1), vega
    return a * (K * N(q - d1) - F * N(-d1)), -a * N(-d1), vega


def vol_implicite(p, F, K, T, t, r):
    a, b = 0.005, 5.0
    if not black(F, K, T, a, t, r)[0] < p < black(F, K, T, b, t, r)[0]:
        return None
    for _ in range(50):
        m = (a + b) / 2
        a, b = (m, b) if black(F, K, T, m, t, r)[0] < p else (a, m)
    return (a + b) / 2


# ── Surface de volatilité d'un vendredi, lue dans les prix ───────────────────
@dataclass
class Surface:
    S: float                                       # cours implicite des options
    r: float
    b: float                                       # portage : F = S exp(bT)
    T: list = field(default_factory=list)
    atm: list = field(default_factory=list)
    x: list = field(default_factory=list)          # distance au cours, en mouvements attendus
    rapport: list = field(default_factory=list)    # vol / vol au cours

    def vol_atm(self, T):
        if T <= self.T[0] or len(self.T) == 1:
            return self.atm[0]
        if T >= self.T[-1]:
            return self.atm[-1]
        w = np.interp(T, self.T, [v * v * t for v, t in zip(self.atm, self.T)])
        return math.sqrt(w / T)

    def vol(self, K, T, choc=0.0, facteur=1.0):
        a = self.vol_atm(T)
        x = math.log(K / (self.S * math.exp(self.b * T))) / (a * math.sqrt(T))
        rap = [np.interp(x, xx, yy) for xx, yy in zip(self.x, self.rapport)]
        return float(np.interp(T, self.T, rap)) * (a + choc) * facteur


def surface(ch: pd.DataFrame, jour, cours: float, r: float) -> Surface | None:
    """Une date de chaîne → surface. La parité put-call donne le prix à terme."""
    T, atm, X, R, termes = [], [], [], [], []
    for e, g in ch.groupby("expiration"):
        t = (e - jour).days / 365
        p = g.pivot_table(index="strike", columns="call_put", values=["bid", "ask"])
        if ("bid", "Call") not in p or ("bid", "Put") not in p:
            continue
        ok = p[(p["ask"] > 0).all(axis=1) & (p["ask"] >= p["bid"]).all(axis=1)]
        c, q = (ok["bid", "Call"] + ok["ask", "Call"]) / 2, (ok["bid", "Put"] + ok["ask", "Put"]) / 2
        ec = (c - q).dropna()
        if len(ec) < 5:
            continue
        pres = ec.iloc[np.argsort(np.abs(ec.index.to_numpy() - cours))[:3]]
        F = float(np.median(pres.index + pres * math.exp(r * t)))
        k, v = [], []
        for K in ok.index:
            typ, col = ("P", "Put") if K < F else ("C", "Call")
            if not ok["bid", col][K] > 0:
                continue
            s = vol_implicite((ok["bid", col][K] + ok["ask", col][K]) / 2, F, K, t, typ, r)
            if s:
                k.append(math.log(K / F)); v.append(s)
        if len(k) < 5 or not k[0] < 0 < k[-1]:
            continue
        a = float(np.interp(0, k, v))
        T.append(t); atm.append(a); termes.append(F)
        X.append(np.array(k) / (a * math.sqrt(t))); R.append(np.array(v) / a)
    if not T:
        return None
    b = math.log(termes[0] / cours) / T[0]
    # Au-delà de ±10 %/an, l'écart vient de l'horaire des prix, pas du portage.
    if abs(b) > 0.10:
        b = r - 0.013
    return Surface(termes[0] * math.exp(-b * T[0]), r, b, T, atm, X, R)


# ── Le livre ─────────────────────────────────────────────────────────────────
@dataclass
class Barreau:
    ouvert: pd.Timestamp
    echeance: pd.Timestamp
    centre: float
    put: float
    call: float
    credit: float
    valeur: float
    extrapole: bool
    gain: float = 0.0

    @property
    def jambes(self):
        return (("P", self.put, 1), ("P", self.centre, -1), ("C", self.centre, -1), ("C", self.call, 1))


def valoriser(b: Barreau, s: Surface, S: float, jour, choc=0.0, facteur=1.0):
    """(valeur par unité, delta, vega) de la position ; ailes achetées, corps vendu."""
    T = (b.echeance - jour).days / 365
    F = S * math.exp(s.b * max(T, 0))
    v = d = g = 0.0
    for t, K, sens in b.jambes:
        # le sourire suit le cours : même distance en mouvements attendus
        vol = s.vol(K * s.S / S, T, choc, facteur) if T > 0 else 0.0
        p, dl, ve = black(F, K, T, vol, t, s.r)
        v += sens * p; d += sens * dl; g += sens * ve
    return v, d, g


def rejouer(surfaces: dict, echeances: dict, spy: pd.Series, tot: pd.Series, vix: pd.Series,
            frais=1.0, couvrir=True, dte_sortie=DTE_SORTIE, choc_sortie=0.0):
    """Une ligne par vendredi (résultat de la semaine écoulée) et la liste des barreaux."""
    jours = sorted(surfaces)
    livre, fermes, lignes, mes = [], [], [], 0
    jprec = None
    for j in jours:
        s = surfaces[j]
        opt = hedge = cout = 0.0
        if jprec is not None:
            sp = surfaces[jprec]
            # couverture quotidienne entre deux vendredis
            seances = spy.index[(spy.index > jprec) & (spy.index <= j)]
            p0 = jprec
            for d in seances:
                dt = (d - p0).days / 365
                hedge += mes * UNITES_MES * spy[p0] * (tot[d] / tot[p0] - 1 - sp.r * dt)
                p0 = d
                if d < j and couvrir:
                    f = vix[d] / vix[jprec]
                    delta = sum(MULT * valoriser(b, sp, spy[d], d, facteur=f)[1]
                                for b in livre if b.echeance > d)
                    n = mes_a_trader(delta + mes * UNITES_MES)
                    mes += n; cout += abs(n) * FRAIS_MES * frais
        # valorisation et sorties
        reste = []
        for b in livre:
            dte = (b.echeance - j).days
            sort = dte <= dte_sortie + max(0, 4 - j.weekday())
            if dte < 0:                                   # échéance passée sans vendredi coté
                v = valoriser(b, s, float(spy[:b.echeance].iloc[-1]), b.echeance)[0]
            else:
                v = valoriser(b, s, s.S, j, choc=choc_sortie if sort else 0.0)[0]
            opt += MULT * (v - b.valeur); b.gain += MULT * (v - b.valeur); b.valeur = v
            if sort:
                c = ECART * b.credit * MULT * frais * (dte > 0)
                cout += c; b.gain -= c; fermes.append(b)
            else:
                reste.append(b)
        livre = reste
        # ouverture
        cand = [(abs((e - j).days - DTE_CIBLE), e) for e in echeances[j]
                if DTE_MIN <= (e - j).days <= DTE_MAX and e.weekday() in (3, 4)]
        if cand:
            e = min(cand)[1]
            T = (e - j).days / 365
            a = s.vol_atm(T)
            m = AILES * a * math.sqrt(T) * s.S
            b = Barreau(j, e, s.S, s.S - m, s.S + m, 0.0, 0.0, False)
            v, _, _ = valoriser(b, s, s.S, j)
            b.credit, b.valeur = -v, v
            i = int(np.argmin([abs(t - T) for t in s.T]))
            b.extrapole = bool(s.x[i][0] > -AILES or s.x[i][-1] < math.log(1 + m / s.S) / (a * math.sqrt(T)))
            c = (ECART * b.credit * MULT + COMMISSION) * frais
            cout += c; b.gain -= c; livre.append(b)
        vals = [valoriser(b, s, s.S, j) for b in livre]
        if couvrir:
            n = mes_a_trader(MULT * sum(x[1] for x in vals) + mes * UNITES_MES)
            mes += n; cout += abs(n) * FRAIS_MES * frais
        lignes.append({"jour": j, "S": s.S, "options": opt, "couverture": hedge, "frais": cout,
                       "net": opt + hedge - cout, "vega": -MULT * sum(x[2] for x in vals),
                       "barreaux": len(livre), "mes": mes, "atm": s.vol_atm(28 / 365)})
        jprec = j
    return pd.DataFrame(lignes).set_index("jour"), fermes + livre


# ── Statistiques ─────────────────────────────────────────────────────────────
def boot(x, f=np.mean, niveau=0.95):
    x = np.asarray(x); n = len(x); g = np.random.default_rng(GRAINE)
    i = ((g.integers(0, n, (TIRAGES, -(-n // BLOC), 1)) + np.arange(BLOC)) % n).reshape(TIRAGES, -1)[:, :n]
    y = x[i]
    m = y.mean(1) if f is np.mean else y.mean(1) / y.std(1, ddof=1) * math.sqrt(SEM)
    return [float(q) for q in np.quantile(m, [(1 - niveau) / 2, (1 + niveau) / 2])]


def sharpe(x, par_an=SEM): return float(np.mean(x) / np.std(x, ddof=1) * math.sqrt(par_an))


def newey_west(y, x, lags=3):
    X = np.column_stack([np.ones(len(x)), x]); b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ b
    Z = X * e[:, None]; V = Z.T @ Z
    for l in range(1, lags + 1):
        G = Z[l:].T @ Z[:-l]; V += (1 - l / (lags + 1)) * (G + G.T)
    inv = np.linalg.inv(X.T @ X)
    return b, np.sqrt(np.diag(inv @ V @ inv))


def resume(t: pd.DataFrame, marche: pd.Series) -> dict:
    """t : sortie de rejouer ; marche : excès du S&P 500 sur les mêmes semaines."""
    u = t.iloc[1:]
    # % du fonds : la mise suit la taille de l'indice, vega moyen = 0,11 % du capital
    cap = (t["vega"] / t["S"]).replace(0, np.nan).mean() / VEGA_CIBLE * t["S"].shift(1).iloc[1:]
    r = u["net"] / cap
    b, se = newey_west(r.to_numpy(), marche.loc[r.index].to_numpy())
    niv = (1 + r).cumprod()
    return {"semaines": len(r), "net_semaine_$": float(u["net"].mean()), "ic95_$": boot(u["net"]),
            "gain_an": float(r.mean() * SEM), "ic95_an": [SEM * q for q in boot(r)],
            "sharpe": sharpe(r), "sharpe_ic95": boot(r, "s"), "sharpe_sp": sharpe(marche.loc[r.index]),
            "alpha_an": float(b[0] * SEM), "alpha_ic95": [float(SEM * (b[0] + s * 1.96 * se[0])) for s in (-1, 1)],
            "beta": float(b[1]), "baisse": float((niv / niv.cummax().clip(lower=1) - 1).min()),
            "pire_semaine": float(r.min()), "pire_date": str(r.idxmin().date()),
            "gagnantes": float((r > 0).mean()), "options": float(u["options"].sum()),
            "couverture": float(u["couverture"].sum()), "frais": float(u["frais"].sum()),
            "net": float(u["net"].sum()), "annees": {str(k): round(100 * float(v), 1) for k, v in r.groupby(r.index.year).sum().items()}}


# ── Données ──────────────────────────────────────────────────────────────────
def yahoo(nom):
    r = json.loads((DOSSIER / nom).read_text())["chart"]["result"][0]
    i = pd.to_datetime(r["timestamp"], unit="s").normalize()
    c = pd.Series(r["indicators"]["quote"][0]["close"], index=i, dtype=float)
    a = r["indicators"].get("adjclose")
    a = pd.Series(a[0]["adjclose"], index=i, dtype=float) if a else c
    d = pd.DataFrame({"c": c, "a": a}).dropna()
    return d[~d.index.duplicated(keep="last")]


def fred(code):
    d = pd.read_csv(DOSSIER / f"{code}.csv", index_col=0, parse_dates=True).iloc[:, 0]
    return pd.to_numeric(d, errors="coerce").dropna()


def chaines(spy_index) -> dict:
    l = [x for f in sorted((DOSSIER / "dolt").glob("b_*.json")) for x in json.loads(f.read_text())]
    d = pd.DataFrame(l).drop_duplicates(["date", "expiration", "strike", "call_put"])
    d["date"], d["expiration"] = pd.to_datetime(d["date"]), pd.to_datetime(d["expiration"])
    for c in ("strike", "bid", "ask", "vol", "delta"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    # une chaîne datée du samedi contient les prix de clôture du vendredi
    d["jour"] = d["date"].where(d["date"].dt.weekday != 5, d["date"] - pd.Timedelta(days=1))
    d = d[d["jour"].isin(spy_index)]
    # un jour par semaine : le vendredi, sinon le dernier jour coté avant lui
    d = d[d["jour"] == d.groupby(d["jour"].dt.to_period("W"))["jour"].transform("max")]
    return {j: g[g["date"] == g["date"].min()] for j, g in d.groupby("jour")}


def bfly() -> dict:
    b = pd.read_csv(DOSSIER / "BFLY.csv", index_col=0, parse_dates=True).iloc[:, 0].astype(float)
    sp = yahoo("SP500TR.json")["c"]
    rf = fred("DTB3").resample("ME").mean() / 1200
    m = pd.DataFrame({"b": b.resample("ME").last().pct_change(), "s": sp.resample("ME").last().pct_change(),
                      "rf": rf}).dropna().iloc[:-1]
    out = {}
    for nom, x in (("1990 → avril 2007", m[:"2007-04"]), ("mai 2007 → 2026", m["2007-05":]),
                   ("2010 → 2026", m["2010":]), ("2019 → 2026", m["2019-02":])):
        y, z = (x["b"] - x["rf"]).to_numpy(), (x["s"] - x["rf"]).to_numpy()
        c, se = newey_west(y, z)
        out[nom] = {"mois": len(y), "exces_an": float(y.mean() * 12), "sharpe": sharpe(y, 12),
                    "sharpe_sp": sharpe(z, 12), "alpha_an": float(c[0] * 12),
                    "alpha_ic95": [float(12 * (c[0] + s * 1.96 * se[0])) for s in (-1, 1)], "beta": float(c[1])}
    return out


def temoin(chemins=30, semaines=150, sigma=0.16) -> list:
    """Contrôle 2 : cours qui suit exactement la volatilité vendue → gain moyen ≈ 0."""
    g, res = np.random.default_rng(1), []
    jours = pd.bdate_range("2019-02-08", periods=5 * semaines + 1)
    xs = np.array([-9.0, 9.0])
    for _ in range(chemins):
        dt = np.diff(jours.to_numpy()).astype("timedelta64[D]").astype(int) / 365
        p = pd.Series(300 * np.exp(np.r_[0, np.cumsum(sigma * np.sqrt(dt) * g.standard_normal(len(dt)) - sigma**2 * dt / 2)]), jours)
        v = jours[jours.weekday == 4]
        su = {j: Surface(p[j], 0.0, 0.0, [14 / 365, 28 / 365], [sigma] * 2, [xs] * 2, [np.ones(2)] * 2) for j in v}
        t, _ = rejouer(su, {j: [j + pd.Timedelta(days=28)] for j in v}, p, p, pd.Series(16.0, jours), frais=0)
        res.append(float((t["net"] / t["S"]).iloc[4:].mean() * 300))
    return [float(np.mean(res)), float(np.std(res, ddof=1) / math.sqrt(chemins))]


def main() -> dict:
    y = yahoo("SPY.json"); spy, tot = y["c"], y["a"]
    vix = fred("VIXCLS").reindex(spy.index).ffill()
    rf = (fred("DTB3") / 100).reindex(spy.index, method="ffill")
    ch = chaines(spy.index)
    su = {j: s for j, g in ch.items() if (s := surface(g, j, float(spy[j]), float(rf[j])))}
    ech = {j: sorted(ch[j]["expiration"].unique()) for j in su}
    js = sorted(su)
    m = pd.Series({b: tot[b] / tot[a] - 1 - rf[a] * (b - a).days / 365 for a, b in zip(js, js[1:])})
    t, bar = rejouer(su, ech, spy, tot, vix)
    res = {"dates": [str(js[0].date()), str(js[-1].date()), len(js)],
           "ecart_cours_median": float(np.median([abs(su[j].S / spy[j] - 1) for j in js])),
           "barreaux": len(bar), "ailes_extrapolees": sum(b.extrapole for b in bar),
           "atm_sur_vix": float(np.median([su[j].vol_atm(28 / 365) * 100 / vix[j] for j in js])),
           "exact": resume(t, m)}
    var = {"sans frais": dict(frais=0.0), "frais doublés": dict(frais=2.0), "sans couverture": dict(couvrir=False),
           "tenu jusqu'à l'échéance": dict(dte_sortie=0), "vol de sortie +1": dict(choc_sortie=0.01),
           "vol de sortie −1": dict(choc_sortie=-0.01)}
    res["variantes"] = {k: {a: b for a, b in resume(rejouer(su, ech, spy, tot, vix, **v)[0], m).items()
                            if a in ("net_semaine_$", "gain_an", "ic95_an", "sharpe", "alpha_an", "alpha_ic95")} for k, v in var.items()}
    res["bfly"] = bfly()
    e, c = res["exact"], res["bfly"]["mai 2007 → 2026"]
    res["criteres"] = {"C1": e["ic95_an"][0] > 0, "C2": e["sharpe"] >= e["sharpe_sp"], "C3": c["alpha_an"] > 0}
    res["entrees"] = {str(b.ouvert.date()): round(b.credit / su[b.ouvert].S, 5) for b in bar[-14:]}
    t.to_csv(DOSSIER / "semaines.csv")
    return res


if __name__ == "__main__":
    import sys
    print(json.dumps(temoin() if "temoin" in sys.argv else main(), indent=1, ensure_ascii=False))
