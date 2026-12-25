"""Portal ao vivo e site: 0 ponto e desempate 0 aparecem; rating 0 (sem rating) fica em branco (A8)."""
from __future__ import annotations

import re
from pathlib import Path

from src.core.database import Database
from src.core.services import ExportService, PairingService


def _linhas(pagina: str) -> list[list[str]]:
    return [
        re.findall(r"<td[^>]*>(.*?)</td>", linha, re.S) for linha in re.findall(r"<tr>(.*?)</tr>", pagina, re.S)
    ]


def test_zero_e_rating_em_branco(tmp_path: Path) -> None:
    db = Database(tmp_path / "a.db", backup_dir=tmp_path / "bk")
    exportador = ExportService(db, PairingService(db))
    torneio = db.create_tournament("T", rounds_count=3)
    ana = db.create_player(torneio, name="Ana", rating=0)
    bia = db.create_player(torneio, name="Bia", rating=1500)
    mesa = {"board_number": 1, "white_player_id": ana, "black_player_id": bia, "result": "0-1", "is_bye": 0}
    db.close_round(db.create_round_with_pairings(torneio, 1, [mesa]))

    portal = _linhas(exportador.live_portal_html(torneio))
    assert ["1", "Bia", "Sub-1800", "1.0", "0.0"] in portal
    assert ["2", "Ana", "", "0.0", "1.0"] in portal
    assert ["Ana", "", "", ""] in portal and ["Bia", "", "Sub-1800", "1500"] in portal

    exportador.export_site(torneio, tmp_path / "site")
    site = _linhas((tmp_path / "site" / "index.html").read_text(encoding="utf-8"))
    assert ["1", "Ana", "", "0-1", "Bia", "1500", ""] in site
    assert next(linha for linha in site if linha and linha[0] == "Ana")[5] == ""
