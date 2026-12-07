# -*- coding: utf-8 -*-
"""Conferente de ligas (OpenDota + Valve) e o filtro de salas fantasma (07/12/2026)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))
sys.path.insert(0, str(RAIZ))
import indice_valve_dota as IV  # noqa: E402
from eval_whr_dota import salas_fantasma  # noqa: E402

# medidos na OpenDota em 07/12/2026
FANTASMA = {"match_id": 9107613832, "radiant_win": True, "duration": 3537, "radiant_score": 0, "dire_score": 0,
            "radiant_team_id": 10182357, "dire_team_id": 9964962}
REAL = {"match_id": 9100301435, "radiant_win": True, "duration": 1614, "radiant_score": 47, "dire_score": 51,
        "radiant_team_id": 8261500, "dire_team_id": 7119388}


class TestClassificar(unittest.TestCase):

    def test_jogo_real(self):
        self.assertEqual(IV.classificar(REAL)[0], "ok")

    def test_sala_fantasma(self):
        sit, motivo = IV.classificar(FANTASMA)
        self.assertEqual(sit, "fantasma")
        self.assertIn("0 abates", motivo)

    def test_sem_dados(self):
        self.assertEqual(IV.classificar(None)[0], "sem_dados")
        self.assertEqual(IV.classificar({"error": "Not Found"})[0], "sem_dados")
        self.assertEqual(IV.classificar({**REAL, "dire_team_id": 0})[0], "sem_dados")

    def test_jogo_curto_com_zero_abates_nao_e_fantasma(self):
        # GG cedo / remake de 5 min: nao chamar de fantasma (o corte e 10 min)
        self.assertEqual(IV.classificar({**FANTASMA, "duration": 300})[0], "ok")


class TestFaltantes(unittest.TestCase):

    def test_pula_base_e_decididos(self):
        estado = {"5": {"situacao": "fantasma"}, "6": {"situacao": "ok"}, "7": {"situacao": "desistiu"},
                  "8": {"situacao": "sem_dados", "tentativas": 2}, "9": {"situacao": "sem_dados", "tentativas": 5}}
        self.assertEqual(IV.faltantes([1, 2, 3, 5, 6, 7, 8, 9], {1, 2}, estado), [8, 3])

    def test_registrar_desiste_no_limite(self):
        e = {}
        for _ in range(IV.TENTATIVAS_MAX):
            IV.registrar(e, 42, 1, "sem_dados", "a OpenDota não tem", ["valve"], "t")
        self.assertEqual(e["42"]["situacao"], "desistiu")
        self.assertIn("desisti", e["42"]["motivo"])
        IV.registrar(e, 43, 1, "fantasma", "sala", ["opendota", "valve"], "t")
        self.assertEqual(e["43"]["fontes"], ["opendota", "valve"])


class TestSalasFantasma(unittest.TestCase):

    def test_filtro_da_base(self):
        m = pd.DataFrame({"teamkills": [0, 0, 12, None, 0], "oppkills": [0, 0, 30, None, 3],
                          "duration": [3537, 300, 1800, 3000, 2500]})
        self.assertEqual(salas_fantasma(m).tolist(), [True, False, False, False, False])


if __name__ == "__main__":
    unittest.main()
