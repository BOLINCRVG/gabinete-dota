"""Temperatura (c) e peso (w) da etapa NOTA POR JOGADOR do Dota no preco honesto do app (04/12/2026).
Producao: w=0,5, c=1,1 (escolhidos em 27/10 sobre outro modelo base). Escolha em jan-jun/2026, teste jul-dez/2026."""
import math, os, sys
import numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
X = pd.read_csv("prev_app_honesta_dota.csv"); X["dt"] = pd.to_datetime(X.date)
lg = lambda p: np.log(np.clip(p, 1e-6, 1-1e-6) / (1 - np.clip(p, 1e-6, 1-1e-6)))
ll = lambda p, y: -(y*np.log(np.clip(p, 1e-6, 1)) + (1-y)*np.log(np.clip(1-p, 1e-6, 1)))
# recupera o logit da nota por jogador: p_app = sig(1,1*(0,5*lg(p) + 0,5*lg(pj)))
zj = (lg(X.p_app) / 1.1 - 0.5 * lg(X.p_regua)) / 0.5
mist = lambda w, c: 1 / (1 + np.exp(-c * ((1 - w) * lg(X.p_regua) + w * zj)))
C = pd.Timestamp("2026-07-01"); e, t = X.dt < C, X.dt >= C
grade = [(w, c) for w in (0.3, 0.4, 0.5, 0.6) for c in (0.85, 0.9, 0.95, 1.0, 1.05, 1.1)]
w, c = min(grade, key=lambda g: ll(mist(*g)[e], X.y[e]).mean())
print(f"escolhido no 1o semestre: w={w} c={c} (producao w=0,5 c=1,1)")
for nome, q in (("producao", mist(0.5, 1.1)), ("escolhido", mist(w, c))):
    print(f"  {nome}: 2o sem logloss {ll(q[t], X.y[t]).mean():.4f}")
d = (ll(mist(0.5, 1.1)[t], X.y[t]) - ll(mist(w, c)[t], X.y[t])).to_numpy(); r = np.random.default_rng(7)
bt = d[r.integers(0, len(d), (2000, len(d)))].mean(1)
print(f"  ganho {d.mean():+.4f} [{np.percentile(bt,2.5):+.4f}; {np.percentile(bt,97.5):+.4f}]")
X["p_novo"] = mist(w, c)
X.to_csv("prev_app_honesta_dota_novo.csv", index=False)
exec(open("comparar_tres_172.py", encoding="utf-8").read().split("INI, FIM =")[0])
D = r"C:\Gabinetes\_dota_conferencia"; csvs = [os.path.join(D, "CSV_DIARIO/2026_Dota_match_data_oe_like.csv")]
for col, nome in (("p_app", "producao"), ("p_novo", "escolhido")):
    X[["gameid", "date", "league", col, "y"]].to_csv("tmp_d.csv", index=False)
    ap = avaliar(f"Dota {nome} 2o sem", series_oe("tmp_d.csv", col, csvs), C, pd.Timestamp("2027-01-01"), "dota")
    for lo, hi in ((1.0, 1.30), (1.30, 1.50), (1.50, 1.72)):
        z = [(p, g) for p, g, _ in ap if lo <= 1/p < hi]
        print(f"     justa {lo:.2f}-{hi:.2f}: n={len(z):4} acerto {100*np.mean([g for _,g in z]):.0f}% prometido {100*np.mean([p for p,_ in z]):.0f}%")
os.remove("tmp_d.csv")
