# -*- coding: utf-8 -*-
"""CONFERENTE DE LIGAS: OPENDOTA + VALVE COMO SEGUNDA FONTE (07/12/2026).

Ele (24/11 e 07/12): "API da Valve como segunda fonte no Dota? COM CERTEZA". Regra dele: jogo nao pode faltar
e informacao errada nao e aceitavel.

O QUE FOI MEDIDO ANTES (_medicoes/medir_valve_indice_dota.py, 28 ligas ativas, 08/10 a 06/12):
  - a Valve (GetMatchHistory por liga) listou 2.914 partidas; faltavam 78 na base;
  - 66 eram de uma copa amadora chinesa (a OpenDota nem tem: 404, ou sem nome de time);
  - das outras, varias eram SALAS FANTASMA (0 abates, 0 creeps em ~55 min, no mesmo horario do jogo real) --
    nao sao jogo e nao podem entrar (ver eval_whr_dota.salas_fantasma);
  - e havia jogo REAL faltando: o mapa 3 de Spirit 1x2 Xtreme (BLAST SLAM IX, 21/11) -- a base via 1x1.
    A lista da liga na OpenDota TINHA o mapa; o feed /proMatches deixou passar, e o ligas_dota.importar so
    olha as ligas "promovidas". Este conferente olha TODAS as ligas ativas.

O QUE FAZ, por rodada (robo diario, depois do daily_sync):
  1. ligas ativas = ligas com jogo na base nos ultimos DIAS dias;
  2. lista de cada liga = OpenDota /leagues/{id}/matchIds  UNIAO  Valve GetMatchHistory (se houver chave);
     a Valve e a segunda fonte: se a OpenDota nao responder ou atrasar, a lista sai da Valve;
  3. o que nao esta na base (e nao foi decidido antes) e buscado na OpenDota /matches/{id} -- o GetMatchDetails
     da Valve devolve 500 desde 24/11 (evidence/sonda_steam_dota.json), por isso o detalhe vem da OpenDota;
  4. classificar: jogo de verdade -> entra na base; sala fantasma -> fica fora, registrada; sem dados na
     OpenDota -> registrada e tentada de novo nas proximas rodadas (ate TENTATIVAS_MAX).
Tudo fica em evidence/indice_valve_dota.json, partida a partida, com o motivo. Nunca grava a chave.
Uso: STEAM_API_KEY=... python tools/indice_valve_dota.py [--seco] [--max-partidas 80]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, OSError, ValueError):
    pass

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
ESTADO = RAIZ / "evidence" / "indice_valve_dota.json"
VALVE = "https://api.steampowered.com/IDOTA2Match_570/GetMatchHistory/v1/"
DIAS = 21
FOLGA_HORAS = 3          # partida mais nova que isso pode estar em andamento / sem dados ainda
TENTATIVAS_MAX = 5       # "sem dados" na OpenDota: tenta em 5 rodadas (dias) e entao desiste, com motivo
FANTASMA_MIN_SEGUNDOS = 600


# ------------------------------------------------------------------ partes puras
def classificar(payload: Optional[dict]) -> tuple:
    """Pura. Detalhe da OpenDota -> (situacao, motivo). situacao: ok | fantasma | sem_dados."""
    if not isinstance(payload, dict) or "radiant_win" not in payload or not payload.get("match_id"):
        return "sem_dados", "a OpenDota não tem os dados desta partida (ainda)"
    dur = int(payload.get("duration") or 0)
    k = (payload.get("radiant_score"), payload.get("dire_score"))
    if dur >= FANTASMA_MIN_SEGUNDOS and k[0] == 0 and k[1] == 0:
        return "fantasma", f"sala sem jogo: {dur // 60} min e 0 abates dos dois lados (não é partida)"
    if not int(payload.get("radiant_team_id") or 0) or not int(payload.get("dire_team_id") or 0):
        return "sem_dados", "partida sem os dois times identificados na OpenDota"
    return "ok", "jogo de verdade que faltava na base"


def faltantes(lista: Iterable[int], na_base: Set[int], estado: Dict[str, Any]) -> List[int]:
    """Pura. O que buscar: fora da base, nao decidido (ok/fantasma/desistiu) e com tentativas sobrando."""
    out = []
    for m in set(int(x) for x in lista):
        if m in na_base:
            continue
        e = estado.get(str(m)) or {}
        if e.get("situacao") in ("ok", "fantasma", "desistiu"):
            continue
        if int(e.get("tentativas") or 0) >= TENTATIVAS_MAX:
            continue
        out.append(m)
    return sorted(out, reverse=True)   # as mais novas primeiro


def registrar(estado: Dict[str, Any], mid: int, liga: int, situacao: str, motivo: str, fontes: List[str],
              quando: str) -> None:
    """Pura (muda o dicionario). Guarda a decisao; 'sem_dados' conta tentativa e vira 'desistiu' no limite."""
    e = estado.setdefault(str(int(mid)), {"liga": int(liga), "primeira_vez": quando, "tentativas": 0})
    e["tentativas"] = int(e.get("tentativas") or 0) + 1
    e["fontes"] = sorted(set(e.get("fontes") or []) | set(fontes))
    e["ultima_vez"] = quando
    if situacao == "sem_dados" and e["tentativas"] >= TENTATIVAS_MAX:
        situacao, motivo = "desistiu", motivo + f" — desisti depois de {TENTATIVAS_MAX} rodadas"
    e["situacao"], e["motivo"] = situacao, motivo


# ------------------------------------------------------------------ rede
def _ids_valve(liga: int, chave: str, desde: float) -> Set[int]:
    vistos, inicio = set(), None
    for _ in range(20):
        q = {"key": chave, "league_id": int(liga), "matches_requested": 100}
        if inicio:
            q["start_at_match_id"] = inicio
        req = urllib.request.Request(VALVE + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "GabineteDota/0.1"})
        with urllib.request.urlopen(req, timeout=60) as r:
            ms = (json.loads(r.read().decode("utf-8", "replace")).get("result") or {}).get("matches") or []
        if not ms:
            break
        vistos |= {int(m["match_id"]) for m in ms if int(m.get("start_time") or 0) >= desde}
        if min(int(m.get("start_time") or 0) for m in ms) < desde or len(ms) < 100:
            break
        inicio = min(int(m["match_id"]) for m in ms) - 1
        time.sleep(1.1)
    return vistos


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seco", action="store_true", help="So mostra o que faria; nao grava nada.")
    ap.add_argument("--max-partidas", type=int, default=80)
    ap.add_argument("--dias", type=int, default=DIAS)
    a = ap.parse_args()
    from ligas_dota import _ids_da_liga
    from opendota_client import get_match
    agora = pd.Timestamp.now(tz="UTC")
    quando = datetime.now(timezone.utc).isoformat(timespec="seconds")
    d = pd.read_csv(RAIZ / "data.csv", usecols=["match_id", "date", "league_id"], low_memory=False)
    d["dt"] = pd.to_datetime(d["date"], errors="coerce", utc=True)
    na_base = set(pd.to_numeric(d["match_id"], errors="coerce").dropna().astype("int64"))
    janela = d[d["dt"] >= agora - pd.Timedelta(days=a.dias)]
    ligas = sorted({int(x) for x in pd.to_numeric(janela["league_id"], errors="coerce").dropna() if int(x) > 0})
    piso = int(pd.to_numeric(janela["match_id"], errors="coerce").min() or 0)   # ids crescem com o tempo
    desde = (agora - pd.Timedelta(days=a.dias)).timestamp()
    try:
        doc = json.loads(ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        doc = {}
    estado = doc.get("partidas") or {}
    chave = os.environ.get("STEAM_API_KEY", "").strip()
    alvo: Dict[int, tuple] = {}
    resumo = {"ligas": len(ligas), "so_opendota": 0, "so_valve": 0, "liga_sem_resposta": []}
    for lid in ligas:
        od, vv = set(), set()
        try:
            od = {m for m in _ids_da_liga(lid) if m >= piso}
        except Exception as e:  # noqa: BLE001 -- OpenDota fora: a Valve cobre
            resumo["liga_sem_resposta"].append(f"{lid} OpenDota ({type(e).__name__})")
        if chave:
            try:
                vv = _ids_valve(lid, chave, desde)
            except Exception as e:  # noqa: BLE001
                resumo["liga_sem_resposta"].append(f"{lid} Valve ({type(e).__name__})")
            time.sleep(1.1)
        for m in faltantes(od | vv, na_base, estado):
            fontes = (["opendota"] if m in od else []) + (["valve"] if m in vv else [])
            alvo[m] = (lid, fontes)
            resumo["so_valve"] += fontes == ["valve"]
            resumo["so_opendota"] += fontes == ["opendota"]
    # a folga: partida recente demais pode estar em andamento -- fica para a proxima rodada
    lista = sorted(alvo, reverse=True)[: a.max_partidas]
    print(f"[indice_valve] {len(ligas)} ligas ativas; {len(alvo)} partidas fora da base a conferir"
          f" (Valve {'ligada' if chave else 'SEM CHAVE'})")
    if a.seco:
        for m in lista[:30]:
            print("  ", m, alvo[m])
        return 0
    linhas: List[dict] = []
    cont = {"ok": 0, "fantasma": 0, "sem_dados": 0, "adiadas_cota": 0}
    from opendota_sync import match_to_rows
    try:
        for m in lista:
            lid, fontes = alvo[m]
            p = None
            for tentativa in range(2):
                try:
                    p = get_match(m)
                    break
                except Exception as e:  # noqa: BLE001
                    cod = getattr(getattr(e, "response", None), "status_code", 0)
                    if cod == 404:          # a OpenDota nao tem: isso SIM e "sem dados"
                        p = {}
                        break
                    if tentativa == 0:      # 429 (cota) / rede: espera e tenta de novo uma vez
                        time.sleep(65)
            if p is None:                   # cota/rede de novo: fica para a proxima rodada, sem gastar tentativa
                cont["adiadas_cota"] += 1
                continue
            if p.get("start_time") and p["start_time"] > agora.timestamp() - FOLGA_HORAS * 3600:
                continue
            sit, motivo = classificar(p)
            cont[sit] += 1
            registrar(estado, m, lid, sit, motivo, fontes, quando)
            if sit == "ok":
                linhas += match_to_rows(p)   # o detalhe ja veio: nada de baixar de novo
            time.sleep(1.1)
    finally:
        trazidas = 0
        if linhas:
            from opendota_sync import _merge_rows, csv_path, load_existing_csv
            alvo_csv = csv_path()
            antes = load_existing_csv(alvo_csv)
            n0 = antes["match_id"].nunique() if not antes.empty else 0
            trazidas = int(_merge_rows(antes, linhas, alvo_csv)["match_id"].nunique() - n0)
        _gravar(a, quando, resumo, cont, len(lista), trazidas, estado)
    return 0


def _gravar(a, quando, resumo, cont, conferidas, trazidas, estado) -> None:
    # as salas fantasma que JA estao na coleta: ficam no data.csv (auditavel) e fora do modelo
    # (eval_whr_dota.salas_fantasma) -- listadas aqui para nada sumir calado
    from eval_whr_dota import salas_fantasma
    c = pd.read_csv(RAIZ / "data.csv", usecols=["match_id", "date", "league", "teamname", "opp_teamname", "side",
                                                "duration", "teamkills", "oppkills"], low_memory=False)
    c = c[c["side"] == "radiant"].drop_duplicates("match_id")
    f = c[salas_fantasma(c)].sort_values("date", ascending=False)
    fantasmas = [{"match_id": int(r.match_id), "data": str(r.date)[:16], "liga": str(r.league).strip(),
                  "times": f"{r.teamname} x {r.opp_teamname}", "minutos": int(r.duration) // 60} for r in f.itertuples()]
    doc = {"quando": quando, "janela_dias": a.dias,
           "fantasmas_fora_do_modelo": {"motivo": "sala sem jogo: 10+ min e 0 abates dos dois lados",
                                        "total": len(fantasmas), "partidas": fantasmas},
           "como": "lista de cada liga ativa = OpenDota matchIds + Valve GetMatchHistory; detalhe na OpenDota",
           "ultima_rodada": {**resumo, **cont, "conferidas": conferidas, "trazidas": trazidas},
           "partidas": estado}
    ESTADO.parent.mkdir(exist_ok=True)
    ESTADO.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[indice_valve] conferidas {conferidas}: {cont['ok']} jogos reais (trazidos {trazidas}), "
          f"{cont['fantasma']} salas fantasma, {cont['sem_dados']} sem dados na OpenDota, "
          f"{cont['adiadas_cota']} adiadas pela cota")


if __name__ == "__main__":
    raise SystemExit(main())
