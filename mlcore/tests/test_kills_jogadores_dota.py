# -*- coding: utf-8 -*-
"""Coletor de kills por jogador do Dota: so entra partida que bate com a linha do time."""
import unittest

from tools import kills_jogadores_dota as kj


def _js(ka=(5, 4, 3, 2, 1), kb=(1, 1, 1, 1, 1)):
    return [{"account_id": 10 + i, "player_slot": i if i < 5 else 123 + i, "hero_id": i + 1, "kills": k,
             "deaths": 0, "assists": 0, "gold_per_min": 400} for i, k in enumerate((*ka, *kb))]


class TestColetor(unittest.TestCase):
    def test_lados_e_soma(self):
        ls = kj.linhas(1, _js())
        self.assertEqual([x["lado"] for x in ls], ["Blue"] * 5 + ["Red"] * 5)
        self.assertEqual(kj.conferir(ls, {"Blue": 15, "Red": 5}), "")
        self.assertEqual(kj.conferir(ls, {"Blue": 17, "Red": 5}), "")        # 2 mortes para torre/creep

    def test_reprova_o_que_nao_bate(self):
        ls = kj.linhas(1, _js())
        self.assertIn("nao bate", kj.conferir(ls, {"Blue": 14, "Red": 5}))   # jogadores acima do time
        self.assertIn("nao bate", kj.conferir(ls, {"Blue": 5, "Red": 15}))   # lados trocados
        self.assertIn("9 jogadores", kj.conferir(ls[:9], {"Blue": 15, "Red": 5}))
        ls[0]["kills"] = None
        self.assertIn("sem kills", kj.conferir(ls, {"Blue": 15, "Red": 5}))

    def test_sidecar_usa_isRadiant(self):
        self.assertEqual(kj.linhas(1, [{"isRadiant": False, "kills": 1}])[0]["lado"], "Red")


if __name__ == "__main__":
    unittest.main()
