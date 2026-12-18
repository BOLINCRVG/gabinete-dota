# -*- coding: utf-8 -*-
"""O motor de kills por jogador do Dota (18/12/2026) nos cartoes do confronto."""
import unittest

import pandas as pd

from app_core import kills_jogadores_dota_core as k


def _partidas(n=4):
    jog, tim = [], []
    for m in range(1, n + 1):
        for lado, time, base in (("Blue", "Alfa", 100), ("Red", "Beta", 200)):
            tim.append({"match_id": m, "lado": lado, "teamname": time, "date": f"2026-11-0{m} 10:00:00"})
            for i in range(5):
                # o jogador i de cada time: gpm decrescente (posicao i+1), kills 5,4,3,2,1
                jog.append({"match_id": m, "lado": lado, "conta": base + i, "kills": 5 - i, "gpm": 700 - 100 * i})
    return pd.DataFrame(jog), pd.DataFrame(tim)


class TestMotorDota(unittest.TestCase):
    def setUp(self):
        self.e = k.montar(*_partidas())
        self.e["nomes"] = {"100": "Carry"}

    def test_estado(self):
        self.assertEqual(len(self.e["pl"]["100"]), 4)
        self.assertEqual(list(self.e["tot"]["Alfa"]), [30, 30, 30, 30])     # 15 + 15 por partida
        self.assertEqual(k.posicao(self.e, "100"), 1)
        self.assertEqual(k.posicao(self.e, "104"), 5)
        self.assertEqual(sorted(self.e["elenco"]["Beta"][1]), [str(200 + i) for i in range(5)])

    def test_partida_incompleta_fica_de_fora(self):
        j, t = _partidas()
        j = j[~((j.match_id == 4) & (j.conta == 104))]
        self.assertEqual(len(k.montar(j, t)["pl"]["100"]), 3)

    def test_lam_e_a_conta_medida(self):
        f = self.e["f"][1]
        fatia = (4 * 5 + k.PRIOR * f) / (4 * 15 + k.PRIOR)
        lam, n = k.lam(self.e, "100", 30.0, 0.6)
        self.assertAlmostEqual(lam, fatia * 30.0 * (k.Q0 + k.Q1 * 0.1))
        self.assertEqual(n, 4)

    def test_projecoes(self):
        pr = k.projecoes(self.e, "Alfa", "Beta", 0.6)
        self.assertTrue(pr["ok"])
        self.assertAlmostEqual(pr["total"], 30.0)
        (ta, ja), (tb, jb) = pr["times"]
        self.assertEqual((ta, tb), ("Alfa", "Beta"))
        self.assertEqual([p for p, *_ in ja], ["P1", "P2", "P3", "P4", "P5"])
        self.assertEqual(ja[0][1], "Carry")                                   # nome profissional quando ha
        self.assertGreater(ja[0][2], jb[0][2])                                # o time favorito mata mais
        self.assertFalse(k.projecoes(self.e, "Alfa", "Gama", 0.6)["ok"])
        self.assertFalse(k.projecoes(self.e, "Alfa", "Beta", None)["ok"])
        self.assertFalse(k.projecoes(None, "Alfa", "Beta", 0.6)["ok"])


if __name__ == "__main__":
    unittest.main()
