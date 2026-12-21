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
DIAS_SEM_FONTE = 7
from app_core.virada_ano_core import csv_atual  # noqa: E402  (virada do ano: era "2026_..." a mao)
CSV = csv_atual(RAIZ, "dota")


def _chave_nome(n: str) -> str:
    """Pura. Nome para comparar com a coleta bruta: sem '#id', sem 'team', so letras e numeros."""
    n = re.sub(r"\s*#\d+$", "", str(n or "")).lower()
    n = re.sub(r"[^a-z0-9]+", "", n)
    return n[4:] if n.startswith("team") and len(n) > 6 else n


def _sem_sufixo(n: str) -> str:
    """Pura. 'Stray Team (1win Streamers League)' -> 'Stray Team' (a Liquipedia poe o torneio entre parenteses)."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", str(n or "")).strip()


def _por_chave(nomes) -> dict:
    """Pura. chave normalizada -> nome da base, so quando a chave e unica (19/12/2026: 'stariy_bog Team' na base x
    'Stariy Bog Team (1win Streamers League)' na Liquipedia)."""
    c: dict = {}
    for n in nomes:
        c.setdefault(_chave_nome(n), set()).add(n)
    return {k: next(iter(v)) for k, v in c.items() if len(v) == 1 and k}


def _outro_nome(conhecido: str, esperados: int, ini, t: pd.DataFrame, ocupados: set) -> str:
    """Pura. 19/12/2026 (ele: "confere as 105 series que faltam"): a serie esta na base com o ADVERSARIO sob outro
    nome (Liquipedia 'V' = Monaspa na OpenDota; 'Level UP' = 'LVL UP', time novo; 'Legends Gaming' = o id antigo
    '#10348205')? Aceita so quando: o time conhecido tem, entre 6 h antes e 18 h depois do inicio, jogos contra UM
    unico adversario com EXATAMENTE o numero de mapas do placar, e esse adversario nao aparece em NENHUMA serie da
    agenda no mesmo periodo. So serie de 2+ mapas: em BO1 de seleções (IESF) a regra trocava adversarios (testado
    nos dados de 19/12). Nunca une historico -- so tira da lista de faltando, e o nome achado fica gravado."""
    if esperados < 2 or not conhecido:
        return ""
    j = t[(t["dt"] >= ini - pd.Timedelta(hours=6)) & (t["dt"] <= ini + pd.Timedelta(hours=18))]
    gids = set(j.loc[j["teamname"] == conhecido, "gameid"])
    cont: dict = {}
    for gid, g in j[j["gameid"].isin(gids)].groupby("gameid"):
        for nm in g["teamname"]:
            if nm != conhecido:
                cont[nm] = cont.get(nm, 0) + 1
    cand = [nm for nm, k in cont.items() if k == esperados and nm not in ocupados]
    return cand[0] if len(cand) == 1 else ""


def conferir(series: list, base: pd.DataFrame, resolver, bruto=None, ligas=None, outros=None, ruins=None,
             agora=None) -> list:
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
    chave = _por_chave(set(str(x) for x in t["teamname"]))

    def _res(n):
        return resolver(n) or resolver(_sem_sufixo(n)) or chave.get(_chave_nome(_sem_sufixo(n)), "")

    # adversarios de cada time nas outras series da agenda (para o _outro_nome nao pegar a serie vizinha)
    agenda = [(pd.Timestamp(str(s["inicio_utc"]).replace(" ", "T").replace("+00", "+00:00")), _res(s["time_a"]),
               _res(s["time_b"])) for s in series]
    faltam = []
    for s in series:
        a, b = _res(s["time_a"]), _res(s["time_b"])
        item = {"inicio": str(s["inicio_utc"]).replace(" ", "T").replace("+00", "+00:00"), "a": s["time_a"],
                "b": s["time_b"], "liga": s.get("torneio") or s.get("pagina"), "placar": s.get("placar", "")}
        placar = [int(x) for x in re.findall(r"\d+", str(item["placar"] or ""))]
        esperados = sum(placar) if len(placar) == 2 else 0
        ini = pd.Timestamp(item["inicio"])
        achados = sum(1 for dt, par in jogos if a and b and par == {a, b}
                      and ini - pd.Timedelta(days=1) <= dt <= ini + pd.Timedelta(days=2))
        if not achados and esperados and (a or b):
            for conhecido, nome_lp in ((a, s["time_b"]), (b, s["time_a"])):
                if not conhecido:
                    continue
                # quem tem serie propria na agenda no periodo ja esta conferido por ela -- nao pode ser o "outro nome"
                ocup = {n for dt, x, y in agenda if abs(dt - ini) <= pd.Timedelta(days=1) for n in (x, y)} - {"", conhecido}
                achado = _outro_nome(conhecido, esperados, ini, t, ocup)
                if achado:
                    if outros is not None:
                        outros.append({**item, "na_base": f"{conhecido} x {achado}",
                                       "nota": f"'{nome_lp}' está na base como '{achado}' ({esperados} mapas, placar {item['placar']})"})
                    break
            else:
                achado = ""
            if achado:
                continue
        if not a or not b:
            nao = [x for x, r in ((s["time_a"], a), (s["time_b"], b)) if not r]
            # 21/12/2026: time que nunca apareceu na coleta nao "espera" nada depois do prazo (ESL Challenger CN S4:
            # a OpenDota nao registrou nenhuma partida do torneio); e 1x1 (Aurora Solo Mid Cup) nao e jogo de time
            quais = " (time que nunca apareceu na coleta: " + ", ".join(nao) + ")"
            if re.search(r"\b1\s*(?:x|v|vs)\s*1\b|solo mid", str(item["liga"]), re.I):
                motivo = "torneio 1x1 (um jogador contra outro), não é jogo de time — FORA DO MODELO"
            elif not item["placar"] and s.get("leitor") == 2:
                motivo = "a Liquipedia não tem placar desta série (provável W.O. ou adiada) — sem jogo para coletar"
            elif agora is not None and (pd.Timestamp(agora) - ini) > pd.Timedelta(days=DIAS_SEM_FONTE):
                motivo = (f"não está na base: há mais de {DIAS_SEM_FONTE} dias a OpenDota não tem estas partidas — "
                          "sem fonte gratuita" + quais)
            else:
                motivo = "não está na base (a coleta da OpenDota ainda não trouxe)" + quais
            faltam.append({**item, "motivo": _fora_do_modelo(s, item) or motivo})
            continue
        # 07/12/2026: a serie estar na base nao basta -- Spirit 1x2 Xtreme (BLAST SLAM IX) tinha so 2 mapas e o
        # modelo via 1x1. Conta os mapas contra o placar da Liquipedia.
        if 0 < achados < esperados:
            # 19/12/2026: o mapa que falta pode JA estar na coleta bruta, mas inutilizavel -- ai a proxima rodada nao
            # resolve, e o motivo tem de dizer isso (Su4 x Yangon: 0 a 0 de abates; IxI x InterActive: um lado sem time)
            chs = {_chave_nome(s["time_a"]), _chave_nome(s["time_b"]), _chave_nome(a), _chave_nome(b)} - {""}
            ruim = [m for dt, nomes, m in (ruins or [])
                    if nomes & chs and ini - pd.Timedelta(hours=6) <= dt <= ini + pd.Timedelta(hours=18)]
            faltam.append({**item, "motivo": f"faltam {esperados - achados} de {esperados} mapas na base (placar "
                           f"{item['placar']}) — " + (f"o mapa veio da OpenDota {ruim[0]}, por isso fica fora da base"
                           if ruim else "o conferente de ligas (OpenDota + Valve) busca na próxima rodada")})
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
            # 20/12/2026: "ainda nao trouxe" so e verdade nos primeiros dias. Depois de 7 dias a OpenDota nao tem a
            # partida nem aceita o pedido de processamento (POST /request/{id} -> "match ID not found", testado em
            # 9116081889) e a Valve nao entrega detalhes: nao ha fonte gratuita. O motivo diz isso.
            velha = agora is not None and (pd.Timestamp(agora) - ini) > pd.Timedelta(days=DIAS_SEM_FONTE)
            faltam.append({**item, "motivo": "a Liquipedia não tem placar desta série (provável W.O. ou adiada) — sem "
                           "jogo para coletar" if sem_placar_de_verdade else
                           (f"não está na base: há mais de {DIAS_SEM_FONTE} dias a OpenDota não tem estas partidas "
                            "(nem com pedido de processamento) e a Valve não entrega os detalhes — sem fonte gratuita"
                            if velha else "não está na base (a coleta da OpenDota ainda não trouxe)")})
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
        bb = pd.read_csv(RAIZ / "data.csv", usecols=["match_id", "date", "team_id", "opp_team_id", "teamname",
                                                     "opp_teamname", "teamkills", "oppkills"], low_memory=False)
        bb = bb.drop_duplicates("match_id")
        bb["dt"] = pd.to_datetime(bb["date"], errors="coerce", utc=True)
        bb = bb[bb["dt"] >= pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=30)]
        ruins = []
        for r in bb.itertuples(index=False):
            sem_time = (pd.to_numeric(r.team_id, errors="coerce") or 0) <= 0 or \
                       (pd.to_numeric(r.opp_team_id, errors="coerce") or 0) <= 0
            zerado = (pd.to_numeric(r.teamkills, errors="coerce") or 0) == 0 and \
                     (pd.to_numeric(r.oppkills, errors="coerce") or 0) == 0
            if sem_time or zerado:
                ruins.append((r.dt, {_chave_nome(r.teamname), _chave_nome(r.opp_teamname)} - {"", "radiant", "dire"},
                              "com um dos times sem nome" if sem_time else "sem estatísticas (0 a 0 de abates)"))
    except (OSError, ValueError, KeyError):
        bruto, ligas, ruins = [], {}, []
    outros: list = []
    faltam = conferir(series, base, resolver_padrao(times, RAIZ), bruto, ligas, outros, ruins,
                      agora=pd.Timestamp.now(tz="UTC"))
    doc = {"quando": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fonte": "Liquipedia:Matches",
           "janela_dias": 21, "series_conferidas": len(series), "faltando": faltam, "com_outro_nome": outros}
    SAIDA.parent.mkdir(exist_ok=True)
    SAIDA.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[completude_dota] {len(series)} series terminadas; faltam {len(faltam)} na base; "
          f"{len(outros)} achadas com outro nome")
    for f in faltam[:8]:
        print("  -", f["inicio"][:10], f["a"], "x", f["b"], f"({f['liga']}, {f['placar']}):", f["motivo"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
