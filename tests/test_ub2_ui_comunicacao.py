"""Comunicação: a turma certa, a porta que abre de novo e a conta que acabou de ser salva."""
from __future__ import annotations

from typing import Any
from unittest import mock

import customtkinter as ctk
import pytest

from src.services.message_service import MessageService
from src.ui import mail_settings
from tests.support.janela import JanelaTestCase, descendentes


def test_porta_em_branco_ou_ilegivel_vira_587() -> None:
    for gravado in ({}, {"smtp_port": ""}, {"smtp_port": " "}, {"smtp_port": "abc"}, {"smtp_port": "0"}):
        assert 587 == mail_settings.mail_service(gravado).smtp_port, gravado
    assert 465 == mail_settings.mail_service({"smtp_port": " 465 "}).smtp_port


def test_so_porta_de_verdade_e_aceita() -> None:
    assert [465, 1, 65535] == [mail_settings.parse_port(p) for p in ("465", " 1 ", "65535")]
    assert [None] * 6 == [mail_settings.parse_port(p) for p in ("", "abc", "0", "65536", "-25", None)]


@pytest.mark.gui
class ComunicacaoTest(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.enviados: list[tuple[str, str, int]] = []

        def envia(servico: MessageService, para: str, _assunto: str, _corpo: str) -> bool:
            self.enviados.append((para, servico.smtp_server, servico.smtp_port))
            return True

        remendo = mock.patch.object(MessageService, "send_email", envia)
        remendo.start()
        self.addCleanup(remendo.stop)

    def _aba(self, botao: str) -> Any:
        """O quadro da aba que tem o ``botao``."""
        return next(
            w.master for w in descendentes(self.app.content)
            if isinstance(w, ctk.CTkButton) and w.cget("text") == botao
        )

    @staticmethod
    def _campos(aba: Any, tipo: type) -> list[Any]:
        return [w for w in descendentes(aba) if isinstance(w, tipo)]

    def _salva_smtp(self, servidor: str, porta: str) -> None:
        aba = self._aba("Salvar Configurações")
        campo_servidor, campo_porta, usuario, _senha = self._campos(aba, ctk.CTkEntry)
        self.escreve(campo_servidor, servidor)
        self.escreve(campo_porta, porta)
        self.escreve(usuario, "clube@exemplo.org")
        self.clica("Salvar Configurações")

    def test_turmas_com_o_mesmo_nome_continuam_duas(self) -> None:
        for nome in ("Ana", "Beto"):
            turma = self.db.create_class(1, "Iniciantes")
            self.app.member_service.create_member(
                {"name": nome, "club_id": 1, "class_id": turma, "email": f"{nome.lower()}@exemplo.org"}
            )
        self.app.show_communication()
        aba = self._aba("Enviar / Agendar")
        publico, turmas = self._campos(aba, ctk.CTkOptionMenu)[:2]
        self.escreve(self._campos(aba, ctk.CTkEntry)[0], "Aula cancelada")
        self._campos(aba, ctk.CTkTextbox)[0].insert("1.0", "Hoje não tem aula.")
        publico.set("Por turma")
        publico._dropdown_callback("Por turma")
        self.assertEqual(2, len(turmas.cget("values")))
        for rotulo in turmas.cget("values"):
            turmas.set(rotulo)
            self.clica("Enviar / Agendar")
        self.assertEqual([], self.erros)
        self.assertEqual({"ana@exemplo.org", "beto@exemplo.org"}, {para for para, _s, _p in self.enviados})

    def test_porta_em_branco_e_recusada_e_a_anterior_fica(self) -> None:
        self.app.show_communication()
        self._salva_smtp("smtp.exemplo.org", "465")
        self._salva_smtp("smtp.exemplo.org", "")
        self.assertEqual(1, len(self.erros))
        self.assertIn("porta", self.erros[0].lower())
        self.assertEqual("465", self.db.get_app_settings()["smtp_port"])

    def test_banco_com_a_porta_vazia_abre_a_tela_com_587(self) -> None:
        self.db.save_app_settings({"smtp_server": "smtp.exemplo.org", "smtp_port": ""})
        self.app.show_communication()
        self.assertEqual("587", self._campos(self._aba("Salvar Configurações"), ctk.CTkEntry)[1].get())

    def test_o_envio_usa_a_conta_que_acabou_de_ser_salva(self) -> None:
        self.app.show_communication()
        self._salva_smtp("smtp.exemplo.org", "465")
        aba = self._aba("Enviar E-mail")
        para, assunto = self._campos(aba, ctk.CTkEntry)
        self.escreve(para, "pai@exemplo.org")
        self.escreve(assunto, "Oi")
        self._campos(aba, ctk.CTkTextbox)[0].insert("1.0", "Corpo")
        self.clica("Enviar E-mail")
        self.assertEqual([], self.erros)
        self.assertEqual([("pai@exemplo.org", "smtp.exemplo.org", 465)], self.enviados)
        self.assertEqual(1, len(self.db.list_audit_logs(action="email_sent")), "o avulso passa pelo serviço")
