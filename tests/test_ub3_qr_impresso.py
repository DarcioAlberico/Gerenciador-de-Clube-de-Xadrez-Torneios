"""O QR impresso vale até a mesa mudar, e não até a próxima exportação.

Cada boletim, site ou mural cancelava os QR já impressos, sem aviso: o cartão na
mesa parava de funcionar. Com vários QR da mesma mesa valendo juntos, o que
cancela um tem de cancelar todos: um que escapasse da troca de cores traria de
volta a vitória lançada para o adversário.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

from src.services.constants import AppError
from src.services.qr_result_service import QRResultService
from tests.support.core_service_base import CoreServiceTestCase


class QrImpressoTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self._create_players(4)
        self.rodada = int(self.service.generate_next_round(self.tournament_id)["id"])
        self.mesas = [int(m["id"]) for m in self.db.get_pairings_for_round(self.rodada)]
        self.mesa = self.mesas[0]
        self.saida = Path(self.temp_dir.name) / "saida"
        self.saida.mkdir()

    def _exportacoes(self) -> dict[str, Callable[[], object]]:
        servico, saida = self.export_service, self.saida
        return {
            "cartões": lambda: servico.export_table_cards(saida / "c.pdf", 1, 2, self.rodada, True),
            "boletim": lambda: servico.export_round_bulletin(self.rodada, saida / "b.pdf"),
            "site": lambda: servico.export_site(self.tournament_id, saida / "site"),
            "mural": lambda: servico.export_pairings(self.rodada, saida / "m.pdf"),
            "planilha": lambda: servico.export_pairings(self.rodada, saida / "m.xlsx"),
        }

    def _exportar(self, exportar: Callable[[], object]) -> str:
        """Roda a exportação de verdade e devolve o token impresso para ``self.mesa``."""
        urls: list[str] = []
        montar = QRResultService._token_payload

        def anota(token_row, token, base_url):
            payload = montar(token_row, token, base_url)
            if int(token_row.get("pairing_id") or 0) == self.mesa:
                urls.append(payload["url"])
            return payload

        with mock.patch.object(QRResultService, "_token_payload", staticmethod(anota)):
            exportar()
        self.assertTrue(urls, "a exportação não trouxe QR para a mesa")
        return parse_qs(urlparse(urls[-1]).query)["token"][0]

    def _todos_os_qr(self) -> dict[str, str]:
        return {nome: self._exportar(exportar) for nome, exportar in self._exportacoes().items()}

    def _recusados(self, tokens: dict[str, str]) -> None:
        for nome, token in tokens.items():
            with self.subTest(nome), self.assertRaises(AppError):
                self.qr_result_service.submit_result(token, "1-0")

    def test_cartao_impresso_segue_valido_depois_de_cada_exportacao(self) -> None:
        cartao = self._exportar(self._exportacoes()["cartões"])
        for nome, exportar in self._exportacoes().items():
            exportar()
            with self.subTest(nome):
                self.qr_result_service._validate_token(cartao)
        self.assertEqual("submitted", self.qr_result_service.submit_result(cartao, "1-0")["status"])

    def test_trocar_cores_cancela_todos_os_qr_da_mesa(self) -> None:
        tokens = self._todos_os_qr()
        self.service.swap_pairing_colors(
            self.tournament_id, self.rodada, self.mesa, reason="cores trocadas na mesa"
        )
        self._recusados(tokens)
        novo = self._exportar(self._exportacoes()["cartões"])
        self.assertEqual("submitted", self.qr_result_service.submit_result(novo, "0-1")["status"])

    def test_trocar_jogador_cancela_todos_os_qr_da_mesa(self) -> None:
        tokens = self._todos_os_qr()
        substituto = int(self.db.get_pairing(self.mesas[1])["white_player_id"])
        self.service.adjust_pairing_player(
            self.tournament_id, self.rodada, self.mesa, "white", substituto, reason="sentaram trocados"
        )
        self._recusados(tokens)

    def test_corrigir_o_resultado_ou_excluir_a_rodada_nao_deixa_qr_valendo(self) -> None:
        tokens = self._todos_os_qr()
        for mesa in self.mesas:
            self.service.update_result(self.tournament_id, mesa, "1-0")
        self.service.close_round(self.tournament_id, self.rodada)
        self.service.correct_result(self.tournament_id, self.mesa, "0-1", "Súmula trocada pelo árbitro")
        self._recusados(tokens)
        self.db.delete_round(self.rodada)
        self._recusados(tokens)

    def test_segundo_envio_por_outro_qr_da_mesma_mesa_e_recusado(self) -> None:
        tokens = list(self._todos_os_qr().values())
        self.qr_result_service.submit_result(tokens[0], "1-0", "Brancas")
        with self.assertRaisesRegex(AppError, "envio pendente"):
            self.qr_result_service.submit_result(tokens[1], "0-1", "Pretas")

    def test_aprovar_usa_todos_os_qr_da_mesa_e_so_dela(self) -> None:
        tokens = self._todos_os_qr()
        outra = self.qr_result_service.result_url_for_pairing(self.tournament_id, self.mesas[1])["token"]
        envio = self.qr_result_service.submit_result(tokens["mural"], "1-0")
        self.qr_result_service.approve_submission(int(envio["id"]))
        for nome, token in tokens.items():
            with self.subTest(nome):
                linha = self.db.get_public_token_by_hash(self.qr_result_service._token_hash(token))
                self.assertEqual("used", linha["status"])
        # O árbitro limpou o resultado: um QR que sobrasse lançaria de novo.
        self.service.update_result(self.tournament_id, self.mesa, "")
        self._recusados(tokens)
        self.assertEqual("submitted", self.qr_result_service.submit_result(outra, "1-0")["status"])

    def test_o_link_pedido_na_tela_cancela_todos_os_impressos(self) -> None:
        """É a saída para o QR vazado: não se sabe qual dos impressos vazou."""
        tokens = self._todos_os_qr()
        novo = self.qr_result_service.result_url_for_pairing(self.tournament_id, self.mesa)["token"]
        self._recusados(tokens)
        self.assertEqual("submitted", self.qr_result_service.submit_result(novo, "1-0")["status"])
