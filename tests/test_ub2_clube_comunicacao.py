"""Comunicação: quem só consulta não grava, e o agendado que falhou não vira "enviado"."""
from __future__ import annotations

from src.core.operator import Operator
from src.services.constants import AppError
from src.services.dashboard_service import CommunicationService
from src.services.event_service import CalendarService
from src.services.message_service import MessageService
from tests.support.core_service_base import CoreServiceTestCase


class _Carteiro:
    """Entrega a todos, menos aos e-mails em ``recusa``."""

    def __init__(self, *recusa: str) -> None:
        self.recusa = recusa

    def send_email(self, to_email, subject, body):
        if to_email in self.recusa:
            raise RuntimeError("caixa cheia")
        self.avulsos = [*getattr(self, "avulsos", []), to_email]
        return True

    def send_bulk_email(self, recipients, subject, body):
        sent = [r for r in recipients if r["email"] not in self.recusa]
        failed = [{"recipient": r, "error": "caixa cheia"} for r in recipients if r["email"] in self.recusa]
        return {"sent": sent, "failed": failed, "sent_count": len(sent), "failed_count": len(failed)}


class _Comunicacao(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.comunicacao = CommunicationService(self.db)
        self.calendario = CalendarService(self.db)
        self.membro = self.member_service.create_member({"name": "Ana", "email": "ana@x.test"})

    def _como(self, papel: str) -> None:
        self.db.set_operator(Operator(user_id=9, name=f"u_{papel}", role=papel))


class EmailAvulsoTest(_Comunicacao):
    """O avulso saía da tela direto para o SMTP do clube: sem permissão e sem rastro."""

    def _envia(self, carteiro: _Carteiro, para: str) -> None:
        self.comunicacao.send_single_email(carteiro, para, "Reunião", "Sábado às 10h")

    def test_viewer_nao_envia_pela_conta_do_clube(self) -> None:
        carteiro = _Carteiro()
        self._como("viewer")
        with self.assertRaisesRegex(AppError, "Permissão negada"):
            self._envia(carteiro, "ana@x.test")
        self.assertFalse(hasattr(carteiro, "avulsos"))

    def test_enviado_entra_na_auditoria_e_no_historico_do_membro(self) -> None:
        carteiro = _Carteiro()
        self._como("teacher")
        self._envia(carteiro, "ANA@x.test")
        self._envia(carteiro, "fornecedor@x.test")
        self.assertEqual(["ANA@x.test", "fornecedor@x.test"], carteiro.avulsos)
        self.assertEqual(["Reunião"], [c["subject"] for c in self.comunicacao.list_member_communications(self.membro)])
        registros = self.db.list_audit_logs(action="email_sent")
        self.assertEqual({"u_teacher"}, {r["actor"] for r in registros})
        self.assertEqual(2, len(registros))

    def test_o_que_falhou_nao_entra_como_enviado(self) -> None:
        with self.assertRaises(RuntimeError):
            self._envia(_Carteiro("ana@x.test"), "ana@x.test")
        self.assertEqual([], self.comunicacao.list_member_communications(self.membro))
        self.assertEqual([], self.db.list_audit_logs(action="email_sent"))


class PermissaoTest(_Comunicacao):
    def test_viewer_nao_grava_nem_dispara(self) -> None:
        aviso = self.comunicacao.save_announcement({"title": "Aula", "content": "Sábado"})
        agendada = self.comunicacao.schedule_email("A", "B", "2999-01-01 08:00")
        evento = self.calendario.save_event({"title": "Festival", "date_start": "2999-01-01"})
        self._como("viewer")
        chamadas = {
            "aviso": lambda: self.comunicacao.save_announcement({"title": "X", "content": "Y"}),
            "excluir aviso": lambda: self.comunicacao.delete_announcement(aviso),
            "agendar": lambda: self.comunicacao.schedule_email("X", "Y", "2999-01-01 08:00"),
            "cancelar": lambda: self.comunicacao.cancel_scheduled_message(agendada),
            "disparo em massa": lambda: self.comunicacao.bulk_email_members(_Carteiro(), "X", "Y"),
            "registro de contato": lambda: self.comunicacao.log_communication(self.membro, "X"),
            "evento": lambda: self.calendario.save_event({"title": "X", "date_start": "2999-01-01"}),
            "confirmação": lambda: self.calendario.save_rsvp({"event_id": evento, "member_id": self.membro}),
            "excluir evento": lambda: self.calendario.delete_event(evento),
        }
        for nome, chamada in chamadas.items():
            with self.subTest(nome), self.assertRaisesRegex(AppError, "Permissão negada"):
                chamada()
        self.assertEqual([aviso], [a["id"] for a in self.comunicacao.get_active_announcements()])
        self.assertEqual([agendada], [m["id"] for m in self.comunicacao.list_scheduled_messages("pending")])
        self.assertEqual([], self.comunicacao.list_member_communications(self.membro))

    def test_quem_cuida_dos_membros_usa_a_tela(self) -> None:
        for papel in ("arbiter", "teacher", "assistant"):
            with self.subTest(papel):
                self._como(papel)
                self.comunicacao.delete_announcement(
                    self.comunicacao.save_announcement({"title": "X", "content": "Y"})
                )
                self.assertEqual(1, self.comunicacao.bulk_email_members(_Carteiro(), "X", "Y")["sent_count"])

    def test_agendado_sai_com_o_app_aberto_por_um_viewer(self) -> None:
        """O relógio do app é do sistema: quem autorizou foi quem agendou."""
        self.comunicacao.schedule_email("A", "B", "2000-01-01 08:00")
        self._como("viewer")
        (feito,) = self.comunicacao.dispatch_due_scheduled_messages(_Carteiro())
        self.assertEqual(("sent", 1), (feito["status"], feito["summary"]["sent_count"]))
        self.assertEqual(1, len(self.comunicacao.list_member_communications(self.membro)))


class AgendadoQueFalhouTest(_Comunicacao):
    def _despachar(self, carteiro) -> dict:
        self.comunicacao.schedule_email("Aviso", "Aula cancelada", "2000-01-01 08:00")
        (feito,) = self.comunicacao.dispatch_due_scheduled_messages(carteiro)
        (gravado,) = self.comunicacao.list_scheduled_messages()
        self.assertEqual(feito["status"], gravado["status"])
        return gravado

    def test_sem_smtp_fica_como_falha_com_o_motivo(self) -> None:
        gravado = self._despachar(MessageService())
        self.assertEqual("failed", gravado["status"])
        self.assertIn("SMTP não configurado", gravado["error"])
        self.assertIn("falhas=1", gravado["result_summary"])

    def test_falha_parcial_fica_entre_as_que_falharam_com_a_contagem(self) -> None:
        self.member_service.create_member({"name": "Bia", "email": "bia@x.test"})
        gravado = self._despachar(_Carteiro("bia@x.test"))
        self.assertEqual(("failed", "enviados=1 falhas=1 sem_email=0"), (gravado["status"], gravado["result_summary"]))

    def test_sem_destinatario_nao_e_falha(self) -> None:
        self.member_service.deactivate_member(self.membro, "mudou", "2026-01-01")
        self.assertEqual("sent", self._despachar(_Carteiro())["status"])
