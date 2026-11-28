"""RG2-42 — caracterização dos pares do dryer antes de juntá-los.

Cada par de funções quase iguais (nota ≥ 0,8) vira uma só. Antes da troca, o
que cada metade faz fica fixado aqui — o que os testes antigos ainda não
conferiam — e depois da troca este arquivo tem de continuar verde sem mudança.
"""
from __future__ import annotations

import io
import json
import logging
import unittest
from pathlib import Path
from unittest import mock

from src.services.integration_service import IntegrationService
from src.services.rating.history import rating_history_lines

URLOPEN = "src.services.integration_service.urllib.request.urlopen"


def _resposta(payload: object) -> mock.MagicMock:
    resposta = mock.MagicMock()
    resposta.__enter__.return_value = io.BytesIO(json.dumps(payload).encode())
    return resposta


class RatingsOnlineTest(unittest.TestCase):
    """``fetch_lichess_ratings`` × ``fetch_chesscom_ratings`` (1,00)."""

    def _pedido(self, metodo: str, usuario: str) -> object:
        with mock.patch(URLOPEN, return_value=_resposta({})) as abrir:
            getattr(IntegrationService(), metodo)(usuario)
        pedido, = abrir.call_args.args
        self.assertEqual(5, abrir.call_args.kwargs["timeout"])
        self.assertIn("Albericus", pedido.get_header("User-agent"))
        return pedido.full_url

    def test_endereco_de_cada_site(self) -> None:
        self.assertEqual("https://lichess.org/api/user/ana", self._pedido("fetch_lichess_ratings", "ana"))
        self.assertEqual("https://api.chess.com/pub/player/bia/stats", self._pedido("fetch_chesscom_ratings", "bia"))

    def test_o_log_diz_o_site_e_o_usuario(self) -> None:
        for metodo, site in (("fetch_lichess_ratings", "Lichess"), ("fetch_chesscom_ratings", "Chess.com")):
            with self.subTest(site=site):
                with mock.patch(URLOPEN, side_effect=ValueError("boom")):
                    with self.assertLogs("src.services.integration_service", level=logging.WARNING) as registro:
                        self.assertEqual({"blitz": 0, "rapid": 0}, getattr(IntegrationService(), metodo)("ana"))
                self.assertIn(f"Falha ao buscar {site} para ana", registro.output[0])

    def test_rating_ausente_numa_modalidade_so(self) -> None:
        com_blitz = {"perfs": {"blitz": {"rating": 1800}}}
        with mock.patch(URLOPEN, return_value=_resposta(com_blitz)):
            self.assertEqual({"blitz": 1800, "rapid": 0}, IntegrationService().fetch_lichess_ratings("ana"))
        com_rapid = {"chess_rapid": {"last": {"rating": 1450}}}
        with mock.patch(URLOPEN, return_value=_resposta(com_rapid)):
            self.assertEqual({"blitz": 0, "rapid": 1450}, IntegrationService().fetch_chesscom_ratings("ana"))


class HistoricoDeRatingTest(unittest.TestCase):
    """``show_rating_history`` do clube × do ranking (0,98).

    As linhas esperadas foram tiradas do formato antigo das telas, rodado sobre
    estes mesmos dados antes da troca.
    """

    HISTORICO = [
        {"created_at": "2026-03-01 10:00", "tournament_name": "Aberto de Março", "old_rating": 1500,
         "new_rating": 1516, "performance": 1720, "games": 5, "points": 3.5},
        {"created_at": "2026-04-02 09:30", "tournament_name": None, "old_rating": 1516,
         "new_rating": 1500, "performance": 1400, "games": 4, "points": 1.0},
        {"created_at": "2026-05-03", "tournament_name": "", "old_rating": None,
         "new_rating": 1200, "performance": 1200, "games": 0, "points": None},
    ]

    def test_linhas_iguais_as_da_tela(self) -> None:
        self.assertEqual(
            [
                "2026-03-01 10:00 - Aberto de Março: 1500 -> 1516 (+16), perf. 1720, 5 partidas, 3.5 pts",
                "2026-04-02 09:30 - Torneio removido: 1516 -> 1500 (-16), perf. 1400, 4 partidas, 1 pts",
                "2026-05-03 - Torneio removido: 0 -> 1200 (+1200), perf. 1200, 0 partidas, 0 pts",
            ],
            rating_history_lines(self.HISTORICO),
        )

    def test_as_duas_telas_usam_o_mesmo_formato(self) -> None:
        raiz = Path(__file__).resolve().parents[1] / "src" / "ui" / "screens"
        for tela in ("club_members_ui.py", "admin_calendar_ranking.py"):
            with self.subTest(tela=tela):
                fonte = (raiz / tela).read_text(encoding="utf-8")
                self.assertIn("rating_history_lines(", fonte)
                self.assertNotIn("Torneio removido", fonte)


if __name__ == "__main__":
    unittest.main()
