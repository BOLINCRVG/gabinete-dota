"""Aba Players do Dota (23/12/2026): so os cartoes de kills; a Visao Geral so aponta para ela."""
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


class TestAbaPlayersDota(unittest.TestCase):
    def test_app_mostra_players_e_esconde_so_campeoes(self):
        s = (RAIZ / "gabinete_dota_app.py").read_text(encoding="utf-8")
        self.assertIn('"Players": lambda: core_render_kills_dota_tab(st, time_a=teamA, time_b=teamB)', s)
        self.assertIn('_active_tabs = [t for t in _active_tabs if _tab_norm(t) != _tab_norm("Campeões")]', s)

    def test_visao_nao_desenha_mais_os_cartoes(self):
        s = (RAIZ / "app_core" / "visao_tab_core.py").read_text(encoding="utf-8")
        self.assertNotIn("_kc.render(", s)
        self.assertIn("aba **Players**", s)

    def test_aba_desenha_cartoes_do_confronto(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(
            "import streamlit as st\n"
            "from app_core.kills_dota_tab_core import render\n"
            "st.session_state['_p_map_used'] = 0.6\n"
            "render(st, time_a=st.session_state.get('ta','A'), time_b=st.session_state.get('tb','B'))\n",
            default_timeout=120)
        at.run()
        self.assertEqual(len(at.exception), 0, at.exception)
        txt = " ".join(m.value for m in at.markdown)
        self.assertIn("Kills de jogadores", txt)

    def test_sem_confronto_avisa(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_string(
            "import streamlit as st\n"
            "from app_core.kills_dota_tab_core import render\n"
            "render(st, time_a='', time_b='')\n", default_timeout=60)
        at.run()
        self.assertEqual(len(at.exception), 0, at.exception)
        self.assertTrue(any("Escolha o confronto" in i.value for i in at.info))


if __name__ == "__main__":
    unittest.main()
