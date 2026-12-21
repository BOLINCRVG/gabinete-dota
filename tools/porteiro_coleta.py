# -*- coding: utf-8 -*-
"""PORTEIRO DA COLETA (21/12/2026): decide se a rodada chamada agora deve mesmo coletar.

Varios gatilhos chamam o robo (relogio do GitHub, fim de outros robos). Ele coleta quando a ultima coleta
BOA tem 10 h ou mais, e nao repete antes de 3 h depois de uma tentativa que falhou. Disparo na mao sempre passa.
Escreve "seguir=sim" ou "seguir=nao" (saida do GitHub Actions); o motivo vai para o log.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Optional, Tuple

HORAS_ENTRE_COLETAS = 10.0
HORAS_ENTRE_TENTATIVAS = 3.0


def _horas(iso: Any, agora: datetime) -> Optional[float]:
    try:
        d = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (agora - (d if d.tzinfo else d.replace(tzinfo=timezone.utc))).total_seconds() / 3600.0


def decidir(status: Mapping[str, Any], evento: str, agora: datetime) -> Tuple[bool, str]:
    """Pura. Sem data legivel, coleta: ficar sem dado e pior que coletar a mais."""
    if evento == "workflow_dispatch":
        return True, "disparo na mao"
    boa, tent = _horas(status.get("ultimo_sucesso"), agora), _horas(status.get("quando"), agora)
    if boa is not None and boa < HORAS_ENTRE_COLETAS:
        return False, f"ultima coleta boa ha {boa:.1f} h"
    if tent is not None and tent < HORAS_ENTRE_TENTATIVAS:
        return False, f"ultima tentativa ha {tent:.1f} h"
    return True, "ultima coleta boa " + (f"ha {boa:.1f} h" if boa is not None else "sem data")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arquivo", required=True)
    ap.add_argument("--evento", default="")
    a = ap.parse_args()
    try:
        st = json.loads(Path(a.arquivo).read_text(encoding="utf-8")) or {}
    except (OSError, ValueError):
        st = {}
    ok, porque = decidir(st, a.evento, datetime.now(timezone.utc))
    print("porteiro:", "segue" if ok else "nao coleta agora", "--", porque, file=sys.stderr)
    print("seguir=" + ("sim" if ok else "nao"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
