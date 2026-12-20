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

    def test_serie_velha_diz_que_nao_ha_fonte(self):
        """20/12/2026: passados 7 dias, "ainda nao trouxe" vira "sem fonte gratuita"; antes disso, nao muda."""
        s = [{"time_a": "Aurora Gaming", "time_b": "LGD Gaming", "inicio_utc": "2026-11-23 16:50:00+00", "placar": "2-0"}]
        r = lambda n: RES(n) or ""
        nova = CD.conferir(s, BASE, r, agora=pd.Timestamp("2026-11-26", tz="UTC"))
        velha = CD.conferir(s, BASE, r, agora=pd.Timestamp("2026-12-05", tz="UTC"))
        self.assertIn("ainda não trouxe", nova[0]["motivo"])
        self.assertIn("sem fonte gratuita", velha[0]["motivo"])
        self.assertIn("ainda não trouxe", CD.conferir(s, BASE, r)[0]["motivo"])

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


class TestOutroNome(unittest.TestCase):
    """19/12/2026: 'V' na Liquipedia = 'Monaspa' na OpenDota; 'Level UP' = 'LVL UP'; streamers com '(liga)'."""

    @staticmethod
    def _base(jogos):
        return pd.DataFrame([{"gameid": g, "date": d, "teamname": t, "position": "team"}
                             for g, d, a, b in jogos for t in (a, b)])

    def test_adversario_com_outro_nome_sai_da_lista(self):
        base = self._base([("g1", "2026-12-08 16:02", "Zero Tenacity", "Monaspa"),
                           ("g2", "2026-12-08 17:11", "Monaspa", "Zero Tenacity"),
                           ("g3", "2026-12-08 18:11", "Monaspa", "Zero Tenacity")])
        res = {"Zero Tenacity": "Zero Tenacity"}.get
        s = [{"time_a": "Zero Tenacity", "time_b": "V", "inicio_utc": "2026-12-08 16:00:00+00", "placar": "1-2"}]
        outros = []
        self.assertEqual(CD.conferir(s, base, lambda n: res(n) or "", outros=outros), [])
        self.assertIn("'V' está na base como 'Monaspa'", outros[0]["nota"])

    def test_numero_de_mapas_diferente_continua_faltando(self):
        base = self._base([("g1", "2026-12-08 16:02", "Zero Tenacity", "Monaspa")])
        res = {"Zero Tenacity": "Zero Tenacity"}.get
        s = [{"time_a": "Zero Tenacity", "time_b": "V", "inicio_utc": "2026-12-08 16:00:00+00", "placar": "1-2"}]
        self.assertEqual(len(CD.conferir(s, base, lambda n: res(n) or "")), 1)

    def test_bo1_nunca_troca_adversario(self):
        base = self._base([("g1", "2026-12-16 07:01", "Greece", "New Zealand #9774206")])
        res = {"Greece": "Greece"}.get
        s = [{"time_a": "Greece", "time_b": "Iran", "inicio_utc": "2026-12-16 07:30:00+00", "placar": "0-1"}]
        self.assertEqual(len(CD.conferir(s, base, lambda n: res(n) or "")), 1)

    def test_adversario_com_serie_propria_na_agenda_nao_vale(self):
        base = self._base([("g1", "2026-12-08 16:02", "Zero Tenacity", "Red John"),
                           ("g2", "2026-12-08 17:11", "Red John", "Zero Tenacity")])
        res = {"Zero Tenacity": "Zero Tenacity", "Red John": "Red John"}.get
        s = [{"time_a": "Zero Tenacity", "time_b": "V", "inicio_utc": "2026-12-08 16:00:00+00", "placar": "2-0"},
             {"time_a": "Red John", "time_b": "Kalmychata", "inicio_utc": "2026-12-08 20:00:00+00", "placar": "2-0"}]
        self.assertIn("Zero Tenacity", [x["a"] for x in CD.conferir(s, base, lambda n: res(n) or "")])

    def test_nome_com_liga_entre_parenteses(self):
        base = self._base([("g1", "2026-12-18 20:00", "stariy_bog Team", "gpk Team"),
                           ("g2", "2026-12-18 21:00", "gpk Team", "stariy_bog Team")])
        s = [{"time_a": "Stariy Bog Team (1win Streamers League)", "time_b": "Gpk Team (1win Streamers League)",
              "inicio_utc": "2026-12-18 20:00:00+00", "placar": "0-2"}]
        self.assertEqual(CD.conferir(s, base, lambda n: ""), [])

    def test_mapa_inutilizavel_na_coleta_bruta_diz_o_motivo(self):
        base = self._base([("g1", "2026-12-08 05:01", "Su4 Gaming", "Yangon Galacticos"),
                           ("g2", "2026-12-08 05:54", "Su4 Gaming", "Yangon Galacticos")])
        res = {"Su4 Gaming": "Su4 Gaming", "Yangon Galacticos": "Yangon Galacticos"}.get
        s = [{"time_a": "Su4 Gaming", "time_b": "Yangon Galacticos", "inicio_utc": "2026-12-08 04:00:00+00", "placar": "1-2"}]
        ruins = [(pd.Timestamp("2026-12-08 04:24", tz="UTC"), {"su4gaming", "yangongalacticos"}, "sem estatísticas (0 a 0 de abates)")]
        m = CD.conferir(s, base, lambda n: res(n) or "", ruins=ruins)[0]["motivo"]
        self.assertIn("0 a 0 de abates", m)
        self.assertNotIn("próxima rodada", m)
