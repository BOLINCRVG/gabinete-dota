# -*- coding: utf-8 -*-
"""Os OUTROS NOMES de cada time da base (Dota, 21/12/2026).

O vigia de troca de ID junta o historico (10341062 "V" + 10371117 "Monaspa", mesmos 5 jogadores) e a base
fica com um nome so. A agenda da Liquipedia continua dizendo "Monaspa": o jogo pedia para escolher o time na
mao e a conferencia dava 6 series como faltando, que ja estavam na base.

Aqui: partida a partida, o nome da coleta bruta (data.csv) contra o nome da base (CSV_DIARIO). Nome bruto que
nao existe na base e SEMPRE caiu no mesmo time vira entrada de nomes_unidos_dota.json, lido por
app_core/schedule_import_core.resolve_schedule_team. Na duvida (dois times), fica de fora.
So vale nome usado nos ultimos 45 dias: nome antigo pode ter mudado de dono (a lista completa dava
"HEROIC" = LGD.Pinghu e "Iran" = New Zealand, de IDs reaproveitados).
Uso: python tools/nomes_unidos_dota.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from app_core.schedule_import_core import normalize_schedule_team_key as chave  # noqa: E402

SAIDA = RAIZ / "nomes_unidos_dota.json"
LADO = {"radiant": "Blue", "dire": "Red"}
DIAS_EM_USO = 45
GENERICOS = {"", "radiant", "dire", "nan", "none", "tbd"}


def outros_nomes(bruto: pd.DataFrame, base: pd.DataFrame) -> dict:
    """Pura. bruto: match_id, date, side, teamname. base: gameid, side, teamname (linhas de time)."""
    quando = pd.to_datetime(bruto["date"], errors="coerce", utc=True)
    bruto = bruto[quando >= quando.max() - pd.Timedelta(days=DIAS_EM_USO)]
    a = pd.DataFrame({"g": "DOTA_" + bruto["match_id"].astype(str), "s": bruto["side"].map(LADO),
                      "cru": bruto["teamname"]}).dropna()
    b = pd.DataFrame({"g": base["gameid"], "s": base["side"], "nome": base["teamname"].astype(str)})
    j = a.merge(b, on=["g", "s"])
    j = j[j["cru"].astype(str) != j["nome"]]
    na_base = {chave(re.sub(r"\s*#\d+$", "", n)) for n in b["nome"].unique()}
    fora: dict = {}
    for cru, nome in j[["cru", "nome"]].drop_duplicates().itertuples(index=False):
        k = chave(str(cru))
        if k not in GENERICOS and k not in na_base:
            fora.setdefault(k, set()).add(nome)
    return {k: next(iter(v)) for k, v in sorted(fora.items()) if len(v) == 1}


def mesmos_jogadores(cru: str, nome: str, bruto: pd.DataFrame, escal: dict) -> bool:
    """Pura. As partidas mais recentes jogadas com cada nome tem 3+ jogadores em comum? O ID sozinho nao prova:
    o 9409299 foi "New Zealand" e depois "Iran" (IESF). Sem escalacao dos dois lados, nao prova: fica de fora."""
    def _elenco(k: str) -> set:
        m = bruto[bruto["k"] == k].sort_values("date", ascending=False)
        for r in m.itertuples(index=False):
            j = (escal.get(str(r.match_id)) or {}).get(str(int(r.team_id))) if r.team_id == r.team_id else None
            if j:
                return set(j)
        return set()
    return len(_elenco(cru) & _elenco(chave(re.sub(r"\s*#\d+$", "", nome)))) >= 3


def main() -> int:
    bruto = pd.read_csv(RAIZ / "data.csv", usecols=["match_id", "date", "side", "teamname", "team_id"], low_memory=False)
    base = pd.concat([pd.read_csv(f, usecols=["gameid", "side", "teamname", "position"], low_memory=False)
                      for f in sorted((RAIZ / "CSV_DIARIO").glob("*.csv"))])
    nomes = outros_nomes(bruto, base[base["position"] == "team"])
    escal = json.loads((RAIZ / "escalacoes_dota.json").read_text(encoding="utf-8"))
    bruto["k"] = bruto["teamname"].fillna("").astype(str).map(chave)
    nomes = {k: n for k, n in nomes.items() if mesmos_jogadores(k, n, bruto, escal.get("partidas", escal))}
    SAIDA.write_text(json.dumps({"_como": "tools/nomes_unidos_dota.py", "nomes": nomes},
                                ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[nomes_unidos] {len(nomes)} outros nomes de times da base")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
