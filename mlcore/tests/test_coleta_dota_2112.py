# -*- coding: utf-8 -*-
"""Porteiro da coleta, segundo nome dos times e motivos da completude (21/12/2026)."""
import unittest
from datetime import datetime, timedelta, timezone

import pandas as pd

from tools.completude_dota import conferir
from tools.nomes_unidos_dota import mesmos_jogadores, outros_nomes
from tools.porteiro_coleta import decidir

AGORA = datetime(2026, 12, 21, 18, 0, tzinfo=timezone.utc)


def _ha(h):
    return (AGORA - timedelta(hours=h)).isoformat()


class TestPorteiro(unittest.TestCase):
    def test_coleta_velha_segue_e_recente_nao(self):
        self.assertTrue(decidir({"ultimo_sucesso": _ha(16), "quando": _ha(16)}, "workflow_run", AGORA)[0])
        self.assertFalse(decidir({"ultimo_sucesso": _ha(4), "quando": _ha(4)}, "workflow_run", AGORA)[0])
        self.assertFalse(decidir({"ultimo_sucesso": _ha(4), "quando": _ha(4)}, "schedule", AGORA)[0])

    def test_falha_recente_nao_e_repetida_a_cada_hora(self):
        self.assertFalse(decidir({"ultimo_sucesso": _ha(20), "quando": _ha(1)}, "workflow_run", AGORA)[0])
        self.assertTrue(decidir({"ultimo_sucesso": _ha(20), "quando": _ha(4)}, "workflow_run", AGORA)[0])

    def test_na_mao_ou_sem_status_sempre_coleta(self):
        self.assertTrue(decidir({"ultimo_sucesso": _ha(1), "quando": _ha(1)}, "workflow_dispatch", AGORA)[0])
        self.assertTrue(decidir({}, "schedule", AGORA)[0])


class TestOutrosNomes(unittest.TestCase):
    def test_so_entra_nome_que_caiu_sempre_no_mesmo_time(self):
        bruto = pd.DataFrame([(1, "radiant", "Monaspa"), (1, "dire", "MODUS"), (2, "radiant", "Mix"),
                              (3, "radiant", "Mix"), (4, "radiant", "MODUS"), (5, "radiant", "HEROIC")],
                             columns=["match_id", "side", "teamname"])
        bruto["date"] = ["2026-12-16"] * 5 + ["2026-08-01"]  # HEROIC: nome antigo, pode ter mudado de dono
        base = pd.DataFrame([("DOTA_1", "Blue", "V"), ("DOTA_1", "Red", "MODUS"), ("DOTA_2", "Blue", "A"),
                             ("DOTA_3", "Blue", "B"), ("DOTA_4", "Blue", "V"),
                             ("DOTA_5", "Blue", "LGD")], columns=["gameid", "side", "teamname"])
        self.assertEqual(outros_nomes(bruto, base), {"monaspa": "V"})


    def test_id_reaproveitado_por_outros_jogadores_nao_vira_o_mesmo_time(self):
        b = pd.DataFrame([(1, "2026-12-16", 10, "monaspa"), (2, "2026-12-10", 11, "v"), (3, "2026-12-16", 12, "iran"),
                          (4, "2026-07-16", 12, "newzealand")], columns=["match_id", "date", "team_id", "k"])
        e = {"1": {"10": [1, 2, 3, 4, 5]}, "2": {"11": [1, 2, 3, 4, 9]}, "3": {"12": [1, 2, 3, 4, 5]},
             "4": {"12": [6, 7, 8, 9, 0]}}
        self.assertTrue(mesmos_jogadores("monaspa", "V", b, e))
        self.assertFalse(mesmos_jogadores("iran", "New Zealand", b, e))
        self.assertFalse(mesmos_jogadores("monaspa", "Sem Escalacao", b, e))


class TestMotivos(unittest.TestCase):
    BASE = pd.DataFrame([("g", "2026-12-01 10:00", t, "team") for t in ("A", "B")],
                        columns=["gameid", "date", "teamname", "position"])

    def _motivo(self, **kw):
        s = {"time_a": "Novo", "time_b": "A", "inicio_utc": "2026-12-20 10:00:00+00", "torneio": "Copa",
             "placar": "2-0", "leitor": 2, **kw}
        return conferir([s], self.BASE, lambda n: n if n in ("A", "B") else "", agora=pd.Timestamp(AGORA))[0]["motivo"]

    def test_cada_caso_diz_o_que_e(self):
        self.assertIn("ainda não trouxe", self._motivo())
        self.assertIn("Novo", self._motivo())
        self.assertIn("sem fonte gratuita", self._motivo(inicio_utc="2026-12-05 10:00:00+00"))
        self.assertIn("sem jogo para coletar", self._motivo(placar=""))
        self.assertIn("1x1", self._motivo(torneio="Aurora 1x1 Solo Mid Cup"))


if __name__ == "__main__":
    unittest.main()
