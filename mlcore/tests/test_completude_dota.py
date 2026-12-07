# -*- coding: utf-8 -*-
"""Completude da base do Dota contra a Liquipedia (24/11/2026)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import completude_dota as CD  # noqa: E402

BASE = pd.DataFrame([{"gameid": "g1", "date": "2026-11-18 18:31:04", "teamname": t, "position": "team"}
                     for t in ("Team Spirit", "PVISION")])
RES = {"Team Spirit": "Team Spirit", "PARIVISION": "PVISION", "Aurora Gaming": "Aurora Gaming",
       "LGD Gaming": "LGD Gaming"}.get


class TestCompletudeDota(unittest.TestCase):

    def test_acha_o_que_falta(self):
        series = [{"time_a": "Team Spirit", "time_b": "PARIVISION", "inicio_utc": "2026-11-18 17:00:00+00", "placar": "2-1"},
                  {"time_a": "Aurora Gaming", "time_b": "LGD Gaming", "inicio_utc": "2026-11-23 16:50:00+00", "placar": "2-0"},
                  {"time_a": "Time Novo", "time_b": "LGD Gaming", "inicio_utc": "2026-11-23 10:00:00+00", "placar": "2-0"}]
        f = CD.conferir(series, BASE, lambda n: RES(n) or "")
        # 07/12/2026: Spirit x PARIVISION terminou 2-1 e a base so tem 1 mapa -> faltam 2 de 3
        self.assertEqual([x["a"] for x in f], ["Team Spirit", "Aurora Gaming", "Time Novo"])
        self.assertIn("faltam 2 de 3 mapas", f[0]["motivo"])
        self.assertIn("ainda não trouxe", f[1]["motivo"])
        self.assertIn("Time Novo", f[2]["motivo"])

    def test_serie_com_todos_os_mapas_nao_falta(self):
        base = pd.DataFrame([{"gameid": g, "date": d, "teamname": t, "position": "team"}
                             for g, d in (("g1", "2026-11-21 18:07"), ("g2", "2026-11-21 19:14"), ("g3", "2026-11-21 22:34"))
                             for t in ("Team Spirit", "Xtreme Gaming")])
        res = {"Team Spirit": "Team Spirit", "Xtreme Gaming": "Xtreme Gaming"}.get
        s = [{"time_a": "Team Spirit", "time_b": "Xtreme Gaming", "inicio_utc": "2026-11-21 18:10:00+00", "placar": "1-2"}]
        self.assertEqual(CD.conferir(s, base, lambda n: res(n) or ""), [])
        self.assertIn("faltam 1 de 3", CD.conferir(s, base[base.gameid != "g3"], lambda n: res(n) or "")[0]["motivo"])

    def test_sem_placar_e_wo_ou_adiada(self):
        series = [{"time_a": "Aurora Gaming", "time_b": "LGD Gaming", "inicio_utc": "2026-11-23 16:50:00+00", "placar": "",
                   "leitor": 2}]
        f = CD.conferir(series, BASE, lambda n: RES(n) or "")
        self.assertIn("W.O. ou adiada", f[0]["motivo"])

    def test_sem_placar_do_leitor_antigo_nao_vira_wo(self):
        # 05/12/2026: entre 30/11 e 05/12 o leitor perdia o placar de jogo REAL
        series = [{"time_a": "Aurora Gaming", "time_b": "LGD Gaming", "inicio_utc": "2026-11-23 16:50:00+00", "placar": ""}]
        f = CD.conferir(series, BASE, lambda n: RES(n) or "")
        self.assertIn("ainda não trouxe", f[0]["motivo"])


if __name__ == "__main__":
    unittest.main()


class TestNomeComId(unittest.TestCase):
    def test_team_allied_casa_com_allied_hash_id(self):
        from app_core.schedule_import_core import resolve_schedule_team as r
        T = ["Allied #10331595", "Team Spirit", "Hokori", "Hokori #7119077"]
        self.assertEqual(r("Team Allied", T, {}), ("Allied #10331595", True))
        self.assertEqual(r("Hokori", T, {}), ("Hokori", True))      # o nome sem #id ganha
        self.assertEqual(r("V", T, {})[1], False)
