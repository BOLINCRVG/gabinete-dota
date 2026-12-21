# -*- coding: utf-8 -*-
"""O nome guardado de um ID vence por time, nao pela data do arquivo (21/12/2026: o Iran aparecia "New Zealand")."""
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import eval_whr_dota as e


class TestNomeVence(unittest.TestCase):
    def _rodar(self, cache, ids, env, resposta):
        p = Path(tempfile.mkdtemp()) / "c.json"
        p.write_text(json.dumps(cache), encoding="utf-8")
        with mock.patch.object(e, "TEAM_API_CACHE", p), mock.patch.dict(os.environ, env), \
                mock.patch.object(e, "_api_team_fetch", side_effect=resposta) as f:
            return e.team_api_info(ids), f.call_count

    def test_no_robo_o_vencido_e_renovado_e_o_novo_nao(self):
        cache = {"1": {"name": "New Zealand", "roster": []}, "2": {"name": "B", "roster": [], "em": time.time()}}
        r, n = self._rodar(cache, {1, 2}, {"DOTA_RENOVAR_NOMES": "1"}, lambda i: {"name": "Iran", "roster": []})
        self.assertEqual((r[1]["name"], r[2]["name"], n), ("Iran", "B", 1))

    def test_fora_do_robo_nao_vai_a_rede_pelo_vencido(self):
        r, n = self._rodar({"1": {"name": "A", "roster": []}}, {1}, {"DOTA_RENOVAR_NOMES": "0"}, None)
        self.assertEqual((r[1]["name"], n), ("A", 0))

    def test_resposta_vazia_nao_apaga_o_nome(self):
        r, _ = self._rodar({"1": {"name": "A", "roster": []}}, {1}, {"DOTA_RENOVAR_NOMES": "1"},
                           lambda i: {"name": "", "roster": []})
        self.assertEqual(r[1]["name"], "A")


if __name__ == "__main__":
    unittest.main()
