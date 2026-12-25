"""Jogador e Capitão não são oferecidos na criação de usuário.

As telas de Membros e Finanças não filtram pelo dono do dado: quem entrava com
um desses perfis via o clube inteiro. Até o filtro existir, o perfil não é
oferecido; a conta que já existe continua entrando.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk
import pytest

from src.config.permissions import ROLE_PERMISSIONS
from src.services.constants import OPERATOR_ROLES
from tests.support.core_service_base import CoreServiceTestCase
from tests.support.janela import JanelaTestCase, descendentes


class ContaJaCriadaTest(CoreServiceTestCase):
    def test_jogador_e_capitao_ja_criados_continuam_entrando(self) -> None:
        for papel in ("jogador", "capitao"):
            with self.subTest(papel):
                self.security_service.create_user(username=f"u_{papel}", password_raw="Torre2026", role=papel)
                self.assertTrue(self.security_service.login(f"u_{papel}", "Torre2026"))
                self.assertIn(papel, OPERATOR_ROLES)
                self.assertIn(papel, ROLE_PERMISSIONS)
                self.db.set_operator(None)


@pytest.mark.gui
class NovoUsuarioTest(JanelaTestCase):
    def _dialogo(self, dentro: Any, titulo: str) -> Any:
        return next(
            w for w in descendentes(dentro) if isinstance(w, ctk.CTkToplevel) and w.title() == titulo
        )

    def test_a_lista_de_perfis_nao_oferece_jogador_nem_capitao(self) -> None:
        self.app._show_users_manager()
        self.app.update()
        gerente = self._dialogo(self.app, "Gerenciar Usuários")
        self.clica("Novo", dentro=gerente)
        novo = self._dialogo(self.app, "Novo Usuário")
        (perfis,) = [w for w in descendentes(novo) if isinstance(w, ctk.CTkOptionMenu)]
        self.assertEqual(
            ["Administrador", "Arbitragem", "Professor", "Assistente", "Consulta"], list(perfis.cget("values"))
        )
