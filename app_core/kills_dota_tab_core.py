"""Aba Players do Dota (23/12/2026, pedido dele): so os cartoes de kills de jogadores e o duelo.

A aba Players "cheia" (escalacao, laboratorio, props) depende do CSV de jogador do LoL e abria vazia no Dota,
por isso ficou escondida em 21/12. Os cartoes de kills usam o motor proprio do Dota
(app_core/kills_jogadores_dota_core.py, medido no cego) e moravam no fim da Visao Geral; agora moram aqui,
como no LoL (kills na aba Players). Nunca derruba a aba.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from app_core.lineup_state import safe_key
from app_core.tab_ui_core import render_tab_hero


def render(st: Any, *, time_a: str, time_b: str) -> None:
    render_tab_hero(
        st, title="Players",
        subtitle="Kills de cada jogador por mapa: linha justa do modelo, linha da Stake e duelo (quem mata mais).",
    )
    if not str(time_a or "").strip() or not str(time_b or "").strip():
        st.info("Escolha o confronto para ver as kills dos jogadores.")
        return
    try:
        from app_core import kills_cartoes_core as kc
        from app_core import kills_jogadores_dota_core as kjd
        try:
            p = float(st.session_state.get("_p_map_used", float("nan")))
        except (TypeError, ValueError):
            p = float("nan")
        p = p if math.isfinite(p) else 0.5   # % do mapa da Visao Geral (sempre calculada antes)
        motor = kjd.carregar(Path(__file__).resolve().parents[1])
        kc.render(st, df_pl=None, time_a=time_a, time_b=time_b, p_time_a=p, lineup_a=[], lineup_b=[],
                  chave=f"kc_{safe_key(str(time_a))}_{safe_key(str(time_b))}",
                  projecao=kjd.projecoes(motor, str(time_a), str(time_b), p), r_nb=kjd.R_NB, nota=kjd.NOTA)
    except Exception as exc:  # noqa: BLE001 - a aba nunca cai
        st.warning(f"Kills de jogadores indisponíveis ({type(exc).__name__}: {exc}).")
