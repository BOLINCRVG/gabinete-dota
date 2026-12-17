# -*- coding: utf-8 -*-
"""KILLS POR JOGADOR (Dota, 17/12/2026). Ele: "faz o mesmo de kills no LoL e no Dota" / "pode comecar o coletor".
Os CSVs do Dota so tem a linha do TIME; aqui entram as 10 linhas de jogador de cada partida da base.

Fontes, nesta ordem (tudo retomavel, so o que falta):
  1. raw_matches.jsonl -- o que o sync do robo ja baixou hoje (nenhuma chamada a mais);
  2. OpenDota explorer -- 400 partidas por chamada (cobre ~70%; liga fora do proMatches costuma faltar);
  3. OpenDota /matches/{id} -- uma a uma, com teto por rodada (--uma-a-uma N).

So entra partida CONFERIDA com a linha do time no CSV: 10 jogadores, 5 de cada lado, e a soma das kills do lado
nunca acima do placar do time (pode ficar abaixo: morte para torre/creep conta no placar e nao e de ninguem).
O que for reprovado ou nao existir na fonte fica em kills_jogadores_faltas.json com o motivo e as tentativas.
Grava CSV_JOGADORES/<ano>_kills_jogadores.csv. Uso: python tools/kills_jogadores_dota.py [--uma-a-uma 300]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTA = RAIZ / "CSV_JOGADORES"
FALTAS = PASTA / "kills_jogadores_faltas.json"
RAW = RAIZ / "raw_matches.jsonl"
CAMPOS = ["match_id", "lado", "conta", "heroi", "kills", "deaths", "assists", "gpm"]
LOTE = 400
MAX_TENTATIVAS = 3      # partida que a fonte nao tem: 3 rodadas e para de gastar cota
FOLGA_TORRE = 8         # kills do placar que nao sao de jogador nenhum; acima disso o dado e suspeito
API = "https://api.opendota.com/api/"


class CotaAcabou(RuntimeError):
    pass


def partidas_da_base(raiz: Path = RAIZ) -> dict:
    """{match_id: (ano, {"Blue": kills, "Red": kills})} das linhas de time dos CSVs do modelo."""
    base: dict = {}
    for pasta in ("CSV_HISTORICO", "CSV_DIARIO"):
        for arq in sorted((raiz / pasta).glob("*_Dota_match_data_oe_like.csv")):
            with arq.open(encoding="utf-8", newline="") as f:
                for x in csv.DictReader(f):
                    if x["position"] != "team" or not x["gameid"].startswith("DOTA_"):
                        continue
                    try:
                        k = int(float(x["kills"]))
                    except ValueError:
                        continue
                    base.setdefault(int(x["gameid"][5:]), (x["date"][:4], {}))[1][x["side"]] = k
    return {m: v for m, v in base.items() if len(v[1]) == 2}


def linhas(mid: int, jogadores: list) -> list:
    """Pura. players da OpenDota (explorer, /matches ou sidecar) -> linhas no formato do arquivo."""
    fora = []
    for p in jogadores or []:
        rad = p["isRadiant"] if "isRadiant" in p else (p.get("player_slot") is not None and int(p["player_slot"]) < 128)
        fora.append({"match_id": mid, "lado": "Blue" if rad else "Red", "conta": p.get("account_id") or "",
                     "heroi": p.get("hero_id") or "", "kills": p.get("kills"), "deaths": p.get("deaths"),
                     "assists": p.get("assists"), "gpm": p.get("gold_per_min")})
    return fora


def conferir(ls: list, placar: dict) -> str:
    """Pura. "" se a partida bate com a base; senao o motivo."""
    if len(ls) != 10 or Counter(x["lado"] for x in ls) != {"Blue": 5, "Red": 5}:
        return f"{len(ls)} jogadores (esperado 5 x 5)"
    if any(x[c] is None for x in ls for c in ("kills", "deaths", "assists")):
        return "sem kills de algum jogador"
    for lado, total in placar.items():
        soma = sum(int(x["kills"]) for x in ls if x["lado"] == lado)
        if not 0 <= total - soma <= FOLGA_TORRE:
            return f"soma das kills nao bate ({lado}: jogadores {soma}, time {total})"
    return ""


def _get(caminho: str, params: dict | None = None, timeout: int = 120):
    params = dict(params or {})
    if os.environ.get("OPENDOTA_API_KEY"):
        params["api_key"] = os.environ["OPENDOTA_API_KEY"]
    url = API + caminho + ("?" + urllib.parse.urlencode(params) if params else "")
    for tent in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "gabinete-dota/1.0"}),
                                        timeout=timeout) as r:
                resto = r.headers.get("X-Rate-Limit-Remaining-Day")
                por_min = r.headers.get("X-Rate-Limit-Remaining-Minute") or ""
                if por_min.lstrip("-").isdigit() and int(por_min) < 12:   # uma consulta em lote custa 10 do minuto
                    time.sleep(61 - time.time() % 60)                     # o saldo volta na virada do minuto
                return json.loads(r.read()), int(resto) if resto and resto.lstrip("-").isdigit() else None
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None, None
            if e.code == 429 and tent == 3:
                raise CotaAcabou("OpenDota 429") from None
            erro = f"HTTP {e.code}"      # nunca o erro inteiro: a URL leva a chave
        except (OSError, ValueError) as e:
            erro = type(e).__name__
        print(f"[kills] {caminho.split('/')[0]}: {erro} (tentativa {tent + 1})", flush=True)
        time.sleep(20 * (tent + 1))
    raise CotaAcabou("OpenDota nao respondeu")


def ler_feitas() -> set:
    feitas = set()
    for arq in PASTA.glob("*_kills_jogadores.csv"):
        with arq.open(encoding="utf-8", newline="") as f:
            feitas.update(int(x["match_id"]) for x in csv.DictReader(f))
    return feitas


def gravar(novas: dict, base: dict) -> None:
    """Acrescenta no arquivo do ano (append: o git guarda so a diferenca)."""
    PASTA.mkdir(exist_ok=True)
    por_ano = defaultdict(list)
    for mid in sorted(novas):
        por_ano[base[mid][0]] += novas[mid]
    for ano, ls in por_ano.items():
        arq = PASTA / f"{ano}_kills_jogadores.csv"
        novo = not arq.exists()
        with arq.open("a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, CAMPOS, lineterminator="\n")
            if novo:
                w.writeheader()
            w.writerows(ls)


def do_sidecar(quero: set) -> dict:
    fora = {}
    if RAW.exists():
        for l in RAW.open(encoding="utf-8"):
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if d.get("match_id") in quero and d.get("players"):
                fora[d["match_id"]] = d["players"]
    return fora


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--uma-a-uma", type=int, default=0, help="teto de chamadas /matches/{id} nesta rodada")
    ap.add_argument("--deixar-cota", type=int, default=600, help="para quando sobrar isto da cota do dia")
    ap.add_argument("--minutos", type=float, default=20)
    a = ap.parse_args()
    fim = time.monotonic() + a.minutos * 60
    base, feitas = partidas_da_base(), ler_feitas()
    faltas = json.loads(FALTAS.read_text(encoding="utf-8")) if FALTAS.exists() else {}
    falta = sorted((m for m in base if m not in feitas), reverse=True)     # as mais novas primeiro
    print(f"[kills] base {len(base)} partidas, {len(feitas)} com jogadores, faltam {len(falta)}", flush=True)
    cont = Counter()

    def tratar(achadas: dict, fonte: str) -> None:
        novas = {}
        for mid, js in achadas.items():
            ls = linhas(mid, js)
            motivo = conferir(ls, base[mid][1])
            if motivo:
                faltas.setdefault(str(mid), {"n": 0}).update(motivo=motivo, fonte=fonte)
            else:
                novas[mid] = ls
                feitas.add(mid)
                faltas.pop(str(mid), None)
        gravar(novas, base)
        cont[fonte] += len(novas)

    try:
        tratar(do_sidecar(set(falta)), "robo")
        # o explorer so e perguntado de novo por partida recente (as velhas que ele nao tem, nao tera)
        pede = [m for m in falta if m not in feitas and (faltas.get(str(m)) or {}).get("explorer", 0) < MAX_TENTATIVAS]
        for i in range(0, len(pede), LOTE):
            if time.monotonic() > fim:
                break
            lote = pede[i:i + LOTE]
            sql = ("select match_id,account_id,player_slot,hero_id,kills,deaths,assists,gold_per_min "
                   f"from player_matches where match_id in ({','.join(map(str, lote))})")
            d, _ = _get("explorer", {"sql": sql})
            por = defaultdict(list)
            for x in (d or {}).get("rows") or []:
                por[int(x["match_id"])].append(x)
            tratar(por, "explorer")
            for m in lote:
                if m not in por:
                    f = faltas.setdefault(str(m), {"n": 0, "motivo": "a consulta em lote da OpenDota nao tem"})
                    f["explorer"] = f.get("explorer", 0) + 1
            time.sleep(2)
        uma = [m for m in falta if m not in feitas and (faltas.get(str(m)) or {}).get("n", 0) < MAX_TENTATIVAS]
        for m in uma[:a.uma_a_uma]:
            if time.monotonic() > fim:
                break
            d, resto = _get(f"matches/{m}", timeout=40)
            js = (d or {}).get("players") or []
            f = faltas.setdefault(str(m), {"n": 0})
            f["n"] += 1
            if js:
                tratar({m: js}, "uma a uma")
            else:
                f["motivo"] = "a OpenDota nao tem os jogadores desta partida"
            if resto is not None and resto < a.deixar_cota:
                print(f"[kills] cota do dia em {resto}; paro aqui", flush=True)
                break
            time.sleep(0.5)
    except CotaAcabou as e:
        print(f"[kills] {e}; o resto fica para a proxima rodada", flush=True)
    faltas = {m: v for m, v in sorted(faltas.items()) if int(m) not in feitas and int(m) in base}
    PASTA.mkdir(exist_ok=True)
    FALTAS.write_text(json.dumps(faltas, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"[kills] novas: {dict(cont)}; com jogadores {len(feitas & set(base))}/{len(base)}; "
          f"faltas {Counter(v.get('motivo', '')[:45] for v in faltas.values()).most_common(5)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
