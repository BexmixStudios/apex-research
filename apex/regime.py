"""Market regime classification, without look-ahead.

Two models compete (champion/challenger):
- RuleRegime: trend (price vs 200-day mean) x volatility (20-day vol vs its
  expanding median): four regimes, fully causal.
- MixtureRegime: Gaussian mixture on (21-day return, 21-day vol, breadth),
  refit on an expanding window every `refit` days, and labels assigned only
  with the model fitted before that day.
Accuracy is measured as how well the regime label separates next-month market
returns and volatility (out-of-sample information ratio of the regime split).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.mixture import GaussianMixture


def rule_regime(market: pd.Series) -> pd.Series:
    r = market.pct_change()
    trend = np.where(market > market.rolling(200, min_periods=150).mean(), "up", "down")
    vol = r.rolling(20).std()
    vol_med = vol.expanding(min_periods=250).median()
    v = np.where(vol > vol_med, "hivol", "lovol")
    lab = pd.Series([f"{a}_{b}" for a, b in zip(trend, v)], index=market.index)
    lab[vol_med.isna()] = "unknown"
    return lab


def mixture_regime(market: pd.Series, breadth: pd.Series | None = None, k: int = 3,
                   refit: int = 63, min_train: int = 750, seed: int = 0) -> pd.Series:
    r = market.pct_change()
    feats = pd.DataFrame({"ret21": market.pct_change(21), "vol21": r.rolling(21).std() * np.sqrt(252)})
    if breadth is not None:
        feats["breadth"] = breadth
    feats = feats.dropna()
    lab = pd.Series("unknown", index=market.index, dtype=object)
    model, order = None, None
    for i in range(min_train, len(feats)):
        if model is None or (i - min_train) % refit == 0:
            train = feats.iloc[:i]
            mu, sd = train.mean(), train.std()
            model = GaussianMixture(k, random_state=seed, n_init=2).fit(((train - mu) / sd).values)
            # order states by mean vol so labels are stable: calm, normal, stressed
            order = np.argsort(model.means_[:, list(feats.columns).index("vol21")])
            names = {s: n for s, n in zip(order, ["calm", "normal", "stressed"][:k])}
            scale = (mu, sd)
        x = ((feats.iloc[[i]] - scale[0]) / scale[1]).values
        lab.loc[feats.index[i]] = names[int(model.predict(x)[0])]
    return lab


def breadth(close: pd.DataFrame, window: int = 50) -> pd.Series:
    return (close > close.rolling(window).mean()).mean(axis=1)


def regime_accuracy(labels: pd.Series, market: pd.Series, horizon: int = 21) -> dict:
    """How informative is the label about the NEXT `horizon` days? (higher = better)."""
    fwd = market.shift(-horizon) / market - 1
    fvol = market.pct_change().rolling(horizon).std().shift(-horizon)
    df = pd.DataFrame({"lab": labels, "fwd": fwd, "fvol": fvol}).dropna()
    df = df[df.lab != "unknown"]
    if df.empty or df.lab.nunique() < 2:
        return {"vol_separation": 0.0, "ret_separation": 0.0}
    g = df.groupby("lab")
    # share of forward variance explained by the label (eta squared)
    def eta2(col):
        tot = ((df[col] - df[col].mean()) ** 2).sum()
        btw = (g[col].count() * (g[col].mean() - df[col].mean()) ** 2).sum()
        return float(btw / tot) if tot > 0 else 0.0
    return {"vol_separation": eta2("fvol"), "ret_separation": eta2("fwd"),
            "counts": g.size().to_dict()}


def performance_by_regime(r: pd.Series, labels: pd.Series) -> dict:
    df = pd.DataFrame({"r": r, "lab": labels.reindex(r.index).ffill()}).dropna()
    out = {}
    for lab, g in df.groupby("lab"):
        if len(g) > 20 and g.r.std() > 0:
            out[lab] = {"days": len(g), "ann_ret": float(g.r.mean() * 252),
                        "sharpe": float(g.r.mean() / g.r.std() * np.sqrt(252))}
    return out
