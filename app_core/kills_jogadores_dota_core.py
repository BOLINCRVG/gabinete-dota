# -*- coding: utf-8 -*-
"""KILLS POR JOGADOR NO DOTA (18/12/2026): o motor MEDIDO no cego em 17/12, para os cartoes do confronto.

Dados: CSV_JOGADORES/<ano>_kills_jogadores.csv (tools/kills_jogadores_dota.py: match_id, lado, conta, kills,
gpm...) + as linhas de TIME do CSV (nome do time, data). So partidas com os 10 jogadores.

O motor (tudo escolhido no TREINO ate 03/2026; teste abr-dez/2026, 4.978 partidas, ganho +0,020 de NLL sobre a
media do jogador, IC95 [0,018; 0,023], positivo em 9 de 9 meses):
  - fatia do jogador = (kills dele + 100 x f da posicao) / (kills do time + 100), nas ultimas 80 partidas dele;
    posicao = mediana da ordem de ouro por minuto no time nas ultimas 20; f = kills/kills do time da posicao;
  - ritmo do confronto = media do total de kills (os dois times) nas ultimas 20 partidas de cada time;
  - parte do time pela chance do mapa: 0,500 + 0,257 x (p - 0,5);
  - kills esperadas = fatia x ritmo x parte; binomial negativa de tamanho 3,52.
O que NAO foi medido: com a chance do mapa do app (a medicao usou um Elo simples por jogador) e contra linha de
casa. Vies no teste: o "mais" saiu ~2 pontos mais vezes do que o previsto (no treino, ~1).
"""
from __future__ import annotations

import json
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

JANELA, PRIOR, JANELA_POS, JANELA_RITMO = 80, 100.0, 20, 20
Q0, Q1 = 0.500, 0.257
R_NB = 3.52
MIN_JOGOS = 3
NOTA = ("Dota: motor medido no cego (abr–dez/2026: melhor que a média do jogador em 9 de 9 meses). "
        "Viés medido: o “mais” saiu ~2 pontos mais vezes do que o previsto — descontar um pouco do under. "
        "Não medido contra linha de casa. Escalação = os 5 do último jogo do time.")

_CACHE: Dict[str, Any] = {}


def _arquivos(raiz: Path) -> List[Path]:
    r = Path(raiz)
    return (sorted((r / "CSV_JOGADORES").glob("*_kills_jogadores.csv"))
            + sorted((r / "CSV_HISTORICO").glob("*Dota*oe_like.csv")) + sorted((r / "CSV_DIARIO").glob("*Dota*oe_like.csv")))


def montar(jog: pd.DataFrame, times: pd.DataFrame) -> Dict[str, Any]:
    """Pura. jog: match_id, lado, conta, kills, gpm; times: match_id, lado, teamname, date.
    Devolve o estado depois da ultima partida: por conta (kills, kills do time) das ultimas 80, ordens de ouro
    das ultimas 20; por posicao o f acumulado; por time os totais das ultimas 20 e o ultimo elenco."""
    jog = jog.drop_duplicates(["match_id", "conta"])
    n = jog.groupby("match_id").size()
    jog = jog[jog.match_id.isin(n[n == 10].index)]
    tm = times.drop_duplicates(["match_id", "lado"])
    d = jog.merge(tm, on=["match_id", "lado"], how="inner")
    ok = d.groupby("match_id").lado.nunique()
    d = d[d.match_id.isin(ok[ok == 2].index)].copy()
    d["tk"] = d.groupby(["match_id", "lado"]).kills.transform("sum")
    d["T"] = d.groupby("match_id").kills.transform("sum")
    d["ordem"] = d.groupby(["match_id", "lado"]).gpm.rank(ascending=False, method="first").astype(int)
    d["d0"] = d.groupby("match_id").date.transform("min").astype(str)
    d = d.sort_values(["d0", "match_id", "lado", "ordem"])
    pl = defaultdict(lambda: deque(maxlen=JANELA))
    pos = defaultdict(lambda: deque(maxlen=JANELA_POS))
    for c, k, tk, o in zip(d.conta.astype(str), d.kills.astype(int), d.tk.astype(int), d.ordem):
        pl[c].append((k, tk))
        pos[c].append(int(o))
    g = d.groupby("ordem")[["kills", "tk"]].sum()
    f = {int(r): (0.2 * 50 + a) / (50.0 + b) for r, (a, b) in g.iterrows()}
    lados = d.drop_duplicates(["match_id", "lado"])[["match_id", "lado", "teamname", "date", "T"]]
    tot = defaultdict(lambda: deque(maxlen=JANELA_RITMO))
    for nome, T in zip(lados.teamname.astype(str), lados["T"].astype(int)):
        tot[nome].append(T)
    ult = d.drop_duplicates(["teamname"], keep="last")[["teamname", "match_id", "lado", "date"]]
    contas = d.groupby(["match_id", "lado"]).conta.apply(lambda s: [str(x) for x in s])
    elenco = {str(r.teamname): (str(r.date), contas[(r.match_id, r.lado)]) for r in ult.itertuples(index=False)}
    return {"pl": pl, "pos": pos, "tot": tot, "elenco": elenco, "f": f}


def carregar(raiz: Path) -> Optional[Dict[str, Any]]:
    """O estado, recalculado so quando algum arquivo muda. None se nao ha dados de jogador."""
    arqs = _arquivos(raiz)
    jogs = [a for a in arqs if a.parent.name == "CSV_JOGADORES"]
    if not jogs:
        return None
    versao = tuple((str(a), a.stat().st_mtime) for a in arqs)
    if _CACHE.get("v") == versao:
        return _CACHE["e"]
    jog = pd.concat([pd.read_csv(a, usecols=["match_id", "lado", "conta", "kills", "gpm"]) for a in jogs])
    t = pd.concat([pd.read_csv(a, usecols=["gameid", "date", "side", "position", "teamname"], low_memory=False)
                   for a in arqs if a.parent.name != "CSV_JOGADORES"])
    t = t[t.position == "team"]
    t = pd.DataFrame({"match_id": pd.to_numeric(t.gameid.astype(str).str.replace("DOTA_", "", regex=False),
                                                errors="coerce"),
                      "lado": t.side, "teamname": t.teamname, "date": t.date}).dropna(subset=["match_id"])
    t["match_id"] = t.match_id.astype("int64")
    e = montar(jog, t)
    e["nomes"] = _nomes(raiz)
    _CACHE.update(v=versao, e=e)
    return e


def _nomes(raiz: Path) -> Dict[str, str]:
    try:
        return dict(json.loads((Path(raiz) / "nomes_jogadores_dota.json").read_text(encoding="utf-8")).get("nomes") or {})
    except (OSError, ValueError):
        return {}


def posicao(e: Dict[str, Any], conta: str) -> int:
    q = sorted(e["pos"].get(conta) or [])
    return int(q[len(q) // 2]) if q else 3


def lam(e: Dict[str, Any], conta: str, ritmo: float, p_mapa: float) -> Optional[Tuple[float, int]]:
    """(kills esperadas no mapa, partidas na janela) ou None com menos de 3 partidas. Pura."""
    h = e["pl"].get(conta)
    if not h or len(h) < MIN_JOGOS:
        return None
    f = e["f"].get(posicao(e, conta), 0.2)
    fatia = (sum(k for k, _ in h) + PRIOR * f) / (sum(t for _, t in h) + PRIOR)
    return max(0.1, fatia * ritmo * (Q0 + Q1 * (p_mapa - 0.5))), len(h)


def projecoes(e: Optional[Dict[str, Any]], time_a: str, time_b: str, p_time_a: Any) -> Dict[str, Any]:
    """No formato de kills_cartoes_core.projecoes: {ok, motivo | total, times: [(time, [(pos, nome, lam, n)])]}."""
    if not e:
        return {"ok": False, "motivo": "o robô ainda não coletou kills por jogador (CSV_JOGADORES)"}
    try:
        pa = float(p_time_a)
    except (TypeError, ValueError):
        pa = float("nan")
    if not (0.0 < pa < 1.0):
        return {"ok": False, "motivo": "sem a chance do mapa do ML para este confronto"}
    ta, tb = e["tot"].get(time_a), e["tot"].get(time_b)
    if not ta or not tb or len(ta) < MIN_JOGOS or len(tb) < MIN_JOGOS:
        falta = time_a if not ta or len(ta) < MIN_JOGOS else time_b
        return {"ok": False, "motivo": f"{falta} tem menos de {MIN_JOGOS} partidas com kills por jogador"}
    ritmo = (sum(ta) / len(ta) + sum(tb) / len(tb)) / 2
    times = []
    for tm, p in ((time_a, pa), (time_b, 1 - pa)):
        _, contas = e["elenco"][tm]
        js = []
        ordem = sorted(contas, key=lambda c: (posicao(e, c), sum(e["pos"].get(c) or [3]) / max(1, len(e["pos"].get(c) or [3]))))
        for i, c in enumerate(ordem):          # na tela, P1..P5 pela ordem; no motor, a posicao de cada um
            r = lam(e, c, ritmo, p)
            if r:
                js.append((f"P{i + 1}", e["nomes"].get(c) or c, r[0], r[1]))
        times.append((tm, js))
    return {"ok": True, "total": ritmo, "times": times}
