# -*- coding: utf-8 -*-
"""COMPLETUDE DA BASE DO DOTA (24/11/2026): toda serie que a Liquipedia da como TERMINADA nos ultimos 21
dias (agenda_dota_terminados.json, gravado por tools/agenda_dota.py) esta na base? As que nao estao vao
para evidence/completude_dota.json com o motivo, e a faixa do topo do app mostra.
Mesmo papel do tools/completude_lol.py. Regra dele: jogo nunca falta calado.
Uso: python tools/completude_dota.py
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, OSError, ValueError):
    pass

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
SAIDA = RAIZ / "evidence" / "completude_dota.json"
from app_core.virada_ano_core import csv_atual  # noqa: E402  (virada do ano: era "2026_..." a mao)
CSV = csv_atual(RAIZ, "dota")


def _chave_nome(n: str) -> str:
    """Pura. Nome para comparar com a coleta bruta: sem '#id', sem 'team', so letras e numeros."""
    n = re.sub(r"\s*#\d+$", "", str(n or "")).lower()
    n = re.sub(r"[^a-z0-9]+", "", n)
    return n[4:] if n.startswith("team") and len(n) > 6 else n


def conferir(series: list, base: pd.DataFrame, resolver, bruto=None, ligas=None) -> list:
    """Pura: as series sem jogo na base (mesmos dois times, de 1 dia antes a 2 dias depois).
    06/12/2026: bruto = [(dt, {nomes}, league_id)] da COLETA BRUTA (data.csv). Jogo que esta la mas nao no modelo
    (liga de nivel baixo, ex.: EPC Season 4 com 32% de times profissionais) ganha o motivo certo -- antes a faixa
    dizia "a coleta da OpenDota ainda nao trouxe"."""
    t = base[base["position"] == "team"].copy()
    t["dt"] = pd.to_datetime(t["date"], errors="coerce", utc=True)
    jogos = [(g["dt"].min(), frozenset(str(x) for x in g["teamname"])) for _, g in t.groupby("gameid")]
    def _fora_do_modelo(s, item):
        """O jogo esta na COLETA BRUTA numa liga marcada como excluida? -> o motivo; senao None."""
        ini0 = pd.Timestamp(item["inicio"])
        alvo = {_chave_nome(s["time_a"]), _chave_nome(s["time_b"])}
        for dt, nomes, lg in (bruto or []):
            if nomes == alvo and ini0 - pd.Timedelta(days=1) <= dt <= ini0 + pd.Timedelta(days=2):
                info = (ligas or {}).get(str(int(lg)))
                if info and not info.get("promovida"):
                    return "coletado, mas a liga está FORA DO MODELO por regra: " + (info.get("motivo") or "liga excluída")
        return None
    faltam = []
    for s in series:
        a, b = resolver(s["time_a"]) or "", resolver(s["time_b"]) or ""
        item = {"inicio": str(s["inicio_utc"]).replace(" ", "T").replace("+00", "+00:00"), "a": s["time_a"],
                "b": s["time_b"], "liga": s.get("torneio") or s.get("pagina"), "placar": s.get("placar", "")}
        if not a or not b:
            nao = [x for x, r in ((s["time_a"], a), (s["time_b"], b)) if not r]
            faltam.append({**item, "motivo": _fora_do_modelo(s, item) or "time não reconhecido na base: " + ", ".join(nao)})
            continue
        ini = pd.Timestamp(item["inicio"])
        achados = sum(1 for dt, par in jogos if par == {a, b} and ini - pd.Timedelta(days=1) <= dt <= ini + pd.Timedelta(days=2))
        # 07/12/2026: a serie estar na base nao basta -- Spirit 1x2 Xtreme (BLAST SLAM IX) tinha so 2 mapas e o
        # modelo via 1x1. Conta os mapas contra o placar da Liquipedia.
        placar = [int(x) for x in re.findall(r"\d+", str(item["placar"] or ""))]
        esperados = sum(placar) if len(placar) == 2 else 0
        if 0 < achados < esperados:
            faltam.append({**item, "motivo": f"faltam {esperados - achados} de {esperados} mapas na base (placar "
                           f"{item['placar']}) — o conferente de ligas (OpenDota + Valve) busca na próxima rodada"})
            continue
        if not achados:
            # 25/11/2026: as unicas series "faltando" eram justamente as SEM placar na Liquipedia (terminadas sem
            # resultado): nao houve jogo para coletar -- W.O. ou adiada. O motivo diz isso, nao culpa a coleta.
            # 05/12/2026: "sem placar" so conta como W.O. se a serie foi lida pelo leitor consertado (leitor 2) --
            # entre 30/11 e 05/12 o leitor perdia o placar de jogos REAIS
            sem_placar_de_verdade = not item["placar"] and s.get("leitor") == 2
            fora = _fora_do_modelo(s, item)
            if fora:
                faltam.append({**item, "motivo": fora})
                continue
            faltam.append({**item, "motivo": "a Liquipedia não tem placar desta série (provável W.O. ou adiada) — sem "
                           "jogo para coletar" if sem_placar_de_verdade else
                           "não está na base (a coleta da OpenDota ainda não trouxe)"})
    return faltam


def main() -> int:
    try:
        series = json.loads((RAIZ / "agenda_dota_terminados.json").read_text(encoding="utf-8")).get("series") or []
    except (OSError, ValueError):
        print("[completude_dota] sem agenda_dota_terminados.json; nada a conferir")
        return 0
    base = pd.read_csv(CSV, usecols=["gameid", "date", "teamname", "position"], low_memory=False)
    times = sorted(set(base.loc[base["position"] == "team", "teamname"].astype(str)))
    from app_core.gaveta_jogos_core import resolver_padrao
    # a coleta bruta (data.csv) e a classificacao de ligas, para dizer o motivo certo do que nao entrou no modelo
    try:
        b = pd.read_csv(RAIZ / "data.csv", usecols=["match_id", "date", "teamname", "opp_teamname", "league_id"],
                        low_memory=False).drop_duplicates("match_id")
        b["dt"] = pd.to_datetime(b["date"], errors="coerce", utc=True)
        b = b[b["dt"] >= pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=30)]
        bruto = [(r.dt, {_chave_nome(r.teamname), _chave_nome(r.opp_teamname)}, r.league_id)
                 for r in b.itertuples(index=False) if pd.notna(r.league_id)]
        ligas = json.loads((RAIZ / "ligas_promovidas_dota.json").read_text(encoding="utf-8")).get("ligas") or {}
    except (OSError, ValueError, KeyError):
        bruto, ligas = [], {}
    faltam = conferir(series, base, resolver_padrao(times, RAIZ), bruto, ligas)
    doc = {"quando": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fonte": "Liquipedia:Matches",
           "janela_dias": 21, "series_conferidas": len(series), "faltando": faltam}
    SAIDA.parent.mkdir(exist_ok=True)
    SAIDA.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[completude_dota] {len(series)} series terminadas; faltam {len(faltam)} na base")
    for f in faltam[:8]:
        print("  -", f["inicio"][:10], f["a"], "x", f["b"], f"({f['liga']}, {f['placar']}):", f["motivo"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
