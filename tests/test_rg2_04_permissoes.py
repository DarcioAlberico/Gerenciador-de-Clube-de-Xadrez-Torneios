"""RG2-04 — a permissão mora no serviço, lendo o operador do banco.

Só ``SecurityService`` checava permissão; a tela fazia o resto, handler a
handler, e o painel do árbitro, os ajustes e o QR gravavam sem checar nada.
Logado como ``viewer``, a sonda da R4 lançou 1-0, adiou mesa e criou ajuste de
+1 ponto.

A varredura (``tests/support/varredura_escrita.py``) deduz do código quais
métodos públicos de ``src/services`` gravam — a partir dos métodos do
``Database`` que têm SQL de escrita, também por método privado — e reprova o que
não tem ``@requires(...)``, não chama ``require_permission`` nem está isento com
motivo. Antes ela reconhecia a gravação por uma lista de verbos, e o que tinha
outro nome (vincular responsável, duplicar torneio, revogar diploma) ou gravava
por um método privado (emitir diploma, importar jogadores) passava sem ser visto.
"""
from __future__ import annotations

import ast
import re
import textwrap
import unittest
from pathlib import Path

from src.core.operator import Operator
from src.services.certificate_service import CertificateService
from src.services.constants import AppError
from src.services.tournament_service import RefereeService
from tests.support.core_service_base import CoreServiceTestCase
from tests.support.varredura_escrita import Varredura

VARREDURA = Varredura(Path(__file__).resolve().parents[1] / "src")
ISENTOS = {
    "dashboard_service.py::CommunicationService.dispatch_due_scheduled_messages": "fila do relógio do app: quem autorizou foi quem agendou",
    "column_layout_service.py::ColumnLayoutService.remember": "largura de coluna: preferência de tela do próprio usuário",
    "column_layout_service.py::ColumnLayoutService.reset": "largura de coluna: preferência de tela do próprio usuário",
    "security_service.py::SecurityService.audit": "é a própria trilha de auditoria (inclusive da recusa)",
    "security_service.py::SecurityService.login": "vem antes do operador: é o login que o define",
    "security_service.py::SecurityService.set_first_password": "primeiro acesso, antes do login; só aceita usuário ainda sem senha",
    "security_service.py::SecurityService.change_password": "troca da própria senha na tela de login, conferindo a atual",
    "qr_result_service.py::QRResultService.submit_result": "entrada pública do QR, autorizada pelo token da mesa",
    "pairing_service.py::PairingService.tiebreak_report": "relatório: grava só o cache dos componentes de desempate",
    "pairing_service.py::PairingService.tiebreak_narrative": "relatório: grava só o cache dos componentes de desempate",
    "pairing_service.py::PairingService.preview_next_round": "prévia: fixa o sorteio de números e a escala, que a geração (com permissão) reaproveita",
    "pairing_service.py::PairingService.arbitration_dashboard": "consulta do painel: chega à escrita só pela prévia da rodada",
    "pairing_service.py::PairingService.closing_checklist": "consulta do painel: chega à escrita só pela prévia da rodada",
    "pairing_service.py::PairingService.reconcile_pending_snapshots": "trabalhador do sistema: termina o retrato que uma correção (com permissão) deixou marcado",
    "pairing/gacrux_engine.py::GacruxEngine.pair_round": "motor chamado pela geração (com permissão) e pela prévia: só sorteia a cor inicial que faltar",
    "pairing/gacrux_engine.py::GacruxEngine.write_pairing_trf": "arquivo de entrada do motor: só sorteia a cor inicial que faltar",
    "tournament_service.py::TournamentService.plan_configuration": "ensaio do salvamento (que exige permissão): só sorteia a cor inicial que faltar",
    "export_service.py::ExportService.export_fide_rating_report": "relatório: guarda só o retrato do que foi impresso",
}


def _metodos_que_gravam(corpo: str) -> set[str]:
    classe = ast.parse("class Servico:\n" + textwrap.indent(textwrap.dedent(corpo), "    ")).body[0]
    assert isinstance(classe, ast.ClassDef)
    return VARREDURA.gravam_na_classe(classe)


class VarreduraTest(unittest.TestCase):
    def test_todo_metodo_que_grava_checa_permissao(self) -> None:
        self.assertEqual([], [m for m in VARREDURA.gravam_sem_checar() if m not in ISENTOS])

    def test_o_que_conta_como_gravar(self) -> None:
        """Pelo que o método do banco faz, não pelo nome — e por referência também.

        Passar ``self.db.update_x`` a um ajudante é gravar, como chamá-lo direto:
        sem isso, juntar cópias num ajudante comum tiraria o método da varredura.
        """
        casos = {
            "referência": "def m(self, d, i):\n    return save_record(d, i, update=self.db.update_membership_plan)\n",
            "genérico": "def m(self, d):\n    return self.db._insert('announcements', d)\n",
            "nome sem verbo da lista antiga": "def m(self, a, b):\n    self.db.link_guardian_to_member(a, b)\n",
            "SQL próprio": "def m(self, c):\n    c.execute('UPDATE users SET role = 1')\n",
            "função de módulo": "def m(self, t):\n    return resolve_initial_color(self.db, t)\n",
        }
        for caso, corpo in casos.items():
            with self.subTest(caso):
                self.assertEqual({"m"}, _metodos_que_gravam(corpo))
        so_leitura = "def ver(self, i):\n    return mostrar(self.db.get_membership_plan, self.db.get_tournament_settings(i))\n"
        self.assertEqual(set(), _metodos_que_gravam(so_leitura))

    def test_gravar_por_metodo_privado_conta_ate_quem_checa(self) -> None:
        privado = """
            def exporta(self):
                return self._monta()
            def _monta(self):
                self.db.create_certificate_issuances([])
            """
        self.assertEqual({"exporta", "_monta"}, _metodos_que_gravam(privado))
        protegido = privado.replace("def _monta", '@requires("member_write")\n            def _monta')
        self.assertEqual(set(), _metodos_que_gravam(protegido))

    def test_isencao_que_nao_precisa_mais_sai_da_lista(self) -> None:
        self.assertEqual(set(), set(ISENTOS) - set(VARREDURA.gravam_sem_checar()), "a isenção só encolhe")

    def test_tela_nao_grava_direto_no_banco(self) -> None:
        """A tela passa pelo serviço — senão a permissão dele não vale nada.

        Fica de fora só ``save_app_settings``: preferência de tela e
        configuração do aplicativo, que as próprias telas de configuração
        protegem.
        """
        escrita = re.compile(
            r"(?:self|host)(?:\.host)?\.db\.((?:create|update|delete|replace|save|add|close|set|insert|"
            r"remove|mark|upsert|toggle|record|apply|register)_\w*)\("
        )
        achados = []
        for arquivo in sorted((VARREDURA.src / "ui").rglob("*.py")):
            for numero, linha in enumerate(arquivo.read_text(encoding="utf-8").splitlines(), start=1):
                for chamada in escrita.findall(linha):
                    if chamada != "save_app_settings":
                        achados.append(f"{arquivo.name}:{numero}: {chamada}")
        self.assertEqual([], achados)


class _ComPapel(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.jogadores = self._create_players(4)
        self.rodada = self.service.generate_next_round(self.tournament_id)
        self.mesa = next(p for p in self.db.get_pairings_for_round(self.rodada["id"]) if not p["is_bye"])

    def _como(self, papel: str) -> None:
        self.db.set_operator(Operator(user_id=9, name=f"u_{papel}", role=papel))


class ViewerNaoGravaTest(_ComPapel):
    def _recusa(self, chamada) -> None:
        with self.assertRaisesRegex(AppError, "Permissão negada"):
            chamada()

    def test_resultado_e_adiamento(self) -> None:
        self._como("viewer")
        self._recusa(lambda: self.service.update_result(self.tournament_id, int(self.mesa["id"]), "1-0"))
        self._recusa(lambda: self.service.postpone_pairing(self.tournament_id, int(self.mesa["id"]), "chuva"))
        mesa = next(p for p in self.db.get_pairings_for_round(self.rodada["id"]) if p["id"] == self.mesa["id"])
        self.assertEqual("", mesa["result"] or "")
        self.assertFalse(mesa.get("postponed"))

    def test_aprovar_qr(self) -> None:
        token = self.qr_result_service.result_url_for_pairing(self.tournament_id, int(self.mesa["id"]))
        envio = self.qr_result_service.submit_result(token["token"], "1-0", submitter="Mesa 1")
        self._como("viewer")
        self._recusa(lambda: self.qr_result_service.approve_submission(int(envio["id"])))
        self.assertEqual("submitted", self.db.get_result_submission(int(envio["id"]))["status"])

    def test_excluir_torneio_e_lancamento(self) -> None:
        lancamento = self.finance_service.save_transaction(
            {"transaction_type": "income", "description": "Inscrição", "amount": "50", "transaction_date": "2026-11-01"}
        )
        self._como("viewer")
        self._recusa(lambda: self.tournament_service.delete_tournament(self.tournament_id))
        self._recusa(lambda: self.finance_service.delete_transaction(lancamento))
        self.assertIsNotNone(self.db.get_tournament(self.tournament_id))
        self.assertIn(lancamento, [t["id"] for t in self.finance_service.list_transactions()])

    def test_ajuste_de_pontos(self) -> None:
        self._como("viewer")
        self._recusa(
            lambda: self.service.add_point_adjustment(
                self.tournament_id, {"round_number": 1, "player_id": self.jogadores[0], "match_points": 1.0, "reason": "x"}
            )
        )
        self.assertEqual([], self.db.list_point_adjustments(self.tournament_id))

    def test_clube_torneio_importacao_e_relogio(self) -> None:
        """O que a lista antiga de verbos não via: o viewer gravava tudo isto."""
        membro = self.member_service.create_member({"name": "Ana"})
        rosa = self.guardian_service.create_guardian({"name": "Rosa"})
        arbitros = RefereeService(self.db)
        lista = self.backup_dir.parent / "jogadores.csv"
        lista.write_text("nome,rating\nIntruso,1500\n", encoding="utf-8")
        inscritos = len(self.db.list_players(self.tournament_id))
        self._como("viewer")
        for chamada in (
            lambda: self.guardian_service.link_guardian_to_member({"member_id": membro, "guardian_id": rosa}),
            lambda: self.guardian_service.unlink_guardian_from_member(membro, rosa),
            lambda: arbitros.create_referee({"name": "Intruso"}),
            lambda: self.tournament_service.duplicate_tournament(self.tournament_id, "Cópia"),
            lambda: self.internal_rating_service.apply_tournament_ratings(self.tournament_id),
            lambda: self.import_service.import_players(self.tournament_id, lista),
            lambda: self.import_service.import_members(lista),
            lambda: self.service.unlock_round_for_correction(self.tournament_id, int(self.rodada["id"]), "sem motivo"),
            lambda: self.clock_integration_service.record_manual_event(self.tournament_id, "manual_note"),
        ):
            self._recusa(chamada)
        self.assertEqual([], self.db.list_member_guardians(membro))
        self.assertEqual([], arbitros.list_referees())
        self.assertEqual(1, len(self.db.list_tournaments()))
        self.assertEqual(inscritos, len(self.db.list_players(self.tournament_id)))
        self.assertEqual([], self.db.list_clock_events(self.tournament_id))

    def test_a_recusa_fica_na_auditoria_global(self) -> None:
        self._como("viewer")
        self._recusa(lambda: self.service.update_result(self.tournament_id, int(self.mesa["id"]), "1-0"))
        (registro,) = self.db.list_audit_logs(action="permission_denied")
        self.assertEqual(("u_viewer", "viewer"), (registro["actor"], registro["role"]))
        self.assertIn("tournament_write", registro["description"])


class DiplomaPeloContextoTest(_ComPapel):
    """Emitir diploma registra a emissão: pede o papel de quem cuida do que ele atesta."""

    def setUp(self) -> None:
        super().setUp()
        self.diplomas = CertificateService(self.db, self.service)
        self.membro = self.member_service.create_member({"name": "Ana"})
        self.aula = self.training_service.save_session({"title": "Finais", "session_date": "2026-11-01"})
        self.training_service.record_attendance(self.aula, [{"member_id": self.membro, "status": "present"}])
        self.evento = self.event_service.save_event({"title": "Simultânea", "start_date": "2026-11-02"})

    def _emite(self, contexto: str) -> None:
        pdf = self.backup_dir.parent / f"{contexto}.pdf"
        {
            "aula": lambda: self.diplomas.export_training_certificates(self.aula, pdf),
            "evento": lambda: self.diplomas.export_event_certificates(self.evento, pdf),
            "membros": lambda: self.diplomas.export_member_certificates(pdf),
            "ranking": lambda: self.diplomas.export_ranking_certificates(pdf),
            "torneio": lambda: self.diplomas.export_tournament_certificates(self.tournament_id, pdf),
        }[contexto]()

    def test_professor_emite_o_que_e_do_clube_e_o_viewer_nada(self) -> None:
        self._como("teacher")
        for contexto in ("aula", "evento", "membros", "ranking"):
            self._emite(contexto)
        self.assertEqual(4, len(self.diplomas.list_issuances()))
        with self.assertRaisesRegex(AppError, "Permissão negada"):
            self._emite("torneio")
        self._como("viewer")
        for contexto in ("aula", "evento", "membros", "ranking", "torneio"):
            with self.subTest(contexto), self.assertRaisesRegex(AppError, "Permissão negada"):
                self._emite(contexto)
        with self.assertRaisesRegex(AppError, "Permissão negada"):
            self.diplomas.revoke_issuance(int(self.diplomas.list_issuances()[0]["id"]))
        self.assertFalse(any(item["revoked"] for item in self.diplomas.list_issuances()))

    def test_arbitro_emite_o_do_torneio(self) -> None:
        self._como("arbiter")
        self._emite("torneio")
        self.assertEqual({"tournament"}, {item["context_type"] for item in self.diplomas.list_issuances()})


class RelogioSemOperadorTest(_ComPapel):
    def test_evento_do_dispositivo_entra_sem_ninguem_logado(self) -> None:
        self.db.save_app_settings({"device_integrations_enabled": "1"})
        self.assertIsNone(self.db.current_operator())
        self.clock_integration_service.record_plugin_event(
            "manual", {"tournament_id": self.tournament_id, "event_type": "flag_fall"}
        )
        self.assertEqual(["flag_fall"], [e["event_type"] for e in self.db.list_clock_events(self.tournament_id)])


class ConsultaDoViewerTest(_ComPapel):
    def test_painel_e_conferencia_continuam_abertos(self) -> None:
        """As isenções que chegam à escrita pela prévia não podem barrar quem só consulta."""
        self._como("viewer")
        self.service.arbitration_dashboard(self.tournament_id)
        self.service.closing_checklist(self.tournament_id)
        self.service.tiebreak_report(self.tournament_id)
        self.assertEqual([], self.db.list_audit_logs(action="permission_denied"))


class ArbitroTest(_ComPapel):
    def test_arbitro_exclui_rodada_mas_nao_o_torneio(self) -> None:
        self._como("arbiter")
        self.service.delete_generated_round(self.tournament_id, int(self.rodada["id"]))
        self.assertEqual([], self.db.list_rounds(self.tournament_id))
        with self.assertRaisesRegex(AppError, "Permissão negada"):
            self.tournament_service.delete_tournament(self.tournament_id)

    def test_arbitro_lanca_resultado(self) -> None:
        self._como("arbiter")
        self.service.update_result(self.tournament_id, int(self.mesa["id"]), "1-0")
        mesas = self.db.get_pairings_for_round(int(self.rodada["id"]))
        self.assertEqual("1-0", next(m for m in mesas if m["id"] == self.mesa["id"])["result"])

    def test_arbitro_lanca_ajuste_com_auditoria_junto(self) -> None:
        self._como("arbiter")
        ajuste = self.service.add_point_adjustment(
            self.tournament_id, {"round_number": 1, "player_id": self.jogadores[0], "match_points": 1.0, "reason": "x"},
            "J0 +1",
        )
        (evento,) = self.db.list_audit_events(self.tournament_id, action="point_adjustment_added")
        self.assertEqual((ajuste, "u_arbiter"), (evento["entity_id"], evento["actor"]))

    def test_ajuste_sem_trilha_nao_fica(self) -> None:
        """Ajuste e auditoria entram juntos (RG2-25): sem trilha, o ajuste não fica.

        Antes a tela gravava o ajuste e engolia a falha da auditoria — o ponto
        mexia na classificação sem rastro.
        """
        from unittest import mock

        self._como("arbiter")
        with mock.patch.object(self.db, "create_audit_event", side_effect=RuntimeError("banco ocupado")):
            with self.assertRaises(RuntimeError):
                self.service.add_point_adjustment(
                    self.tournament_id, {"round_number": 1, "player_id": self.jogadores[0], "match_points": 1.0}
                )
        self.assertEqual([], self.db.list_point_adjustments(self.tournament_id))


if __name__ == "__main__":
    unittest.main()
