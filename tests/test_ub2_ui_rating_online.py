"""O rating online buscado para um membro não cai no formulário de outro.

A consulta ao Lichess/Chess.com roda em segundo plano. Quem clicava em outro
membro enquanto ela andava via o rating do primeiro preencher o cadastro do
segundo, e o próximo "Atualizar" o gravava lá.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any
from unittest import mock

import pytest

from tests.support.janela import JanelaTestCase


@pytest.mark.gui
class RatingOnlineTest(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.durante: Callable[[], None] = lambda: None
        self.ana, self.rui = (
            self.app.member_service.create_member({"name": nome, "lichess_username": usuario})
            for nome, usuario in (("Ana", "ana_l"), ("Rui", "rui_l"))
        )
        self.app.show_members()
        self.tela = self.app._members_view
        self.seleciona(self.tela.tree, self.ana)

    def _roda_agora(self, work: Callable[[], Any], on_success: Any = None, *_a: Any, **_k: Any) -> None:
        resultado = work()
        self.durante()
        on_success(resultado)

    def _sincroniza(self) -> None:
        with mock.patch(
            "src.services.integration_service.IntegrationService.fetch_lichess_ratings",
            return_value={"blitz": 1850, "rapid": 1900},
        ):
            self.clica("Sincronizar Rating Online")

    def _blitz(self) -> str:
        return self.tela.entries["online_blitz_rating"].get()

    def test_preenche_quem_foi_consultado(self) -> None:
        self._sincroniza()
        self.assertEqual("1850", self._blitz())

    def test_outro_membro_selecionado_durante_a_busca_fica_intacto(self) -> None:
        self.durante = lambda: self.seleciona(self.tela.tree, self.rui)
        self._sincroniza()
        self.assertNotEqual("1850", self._blitz())
        self.assertIn("ana_l", self.avisos[-1])

    def test_sair_da_tela_durante_a_busca_avisa_sem_erro(self) -> None:
        self.durante = self.app.show_club
        self._sincroniza()
        self.assertEqual([], self.erros)
        self.assertIn("ana_l", self.avisos[-1])
