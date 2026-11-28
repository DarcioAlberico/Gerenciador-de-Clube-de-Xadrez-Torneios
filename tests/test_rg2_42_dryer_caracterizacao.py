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
from unittest import mock

from src.services.integration_service import IntegrationService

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


if __name__ == "__main__":
    unittest.main()
