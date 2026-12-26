"""Clube, etapa 3: o que a tela dizia ou gravava e não era verdade."""
from __future__ import annotations

from datetime import date, timedelta

from src.services.constants import AppError
from src.services.message_service import MessageService
from src.ui.screens.members.state import history_row, whatsapp_url
from src.ui.screens.training.controller import TrainingController
from tests.support.core_service_base import CoreServiceTestCase

HOJE = date.today()


class HistoricoEmTorneioPorEquipesTest(CoreServiceTestCase):
    """As mesas das equipes não entram na classificação individual, que dava 0 ponto e uma posição."""

    def test_nao_inventa_posicao_nem_campanha(self) -> None:
        interclubes = self.tournament_service.create_tournament(
            {"name": "Interclubes", "rounds_count": 1, "competition_type": "team", "boards_count": 1}
        )
        for nome in ("Ana", "Bia"):
            membro = self.member_service.create_member({"name": nome})
            self.db.add_player_to_team(
                self.db.create_team(interclubes, f"Equipe {nome}"),
                self.member_service.register_member_in_tournament(interclubes, membro),
                board_number=1,
            )
        (historico,) = self.member_service.tournament_history(membro)
        self.assertEqual("Interclubes", historico["name"])
        self.assertEqual(("", "", ""), (historico["points"], historico["position"], historico["performance"]))
        self.assertEqual(("", "", "", "", ""), history_row(historico)[2:])


class MenorSoComOAnoTest(CoreServiceTestCase):
    def test_quem_ainda_pode_ser_menor_entra_na_lista(self) -> None:
        criados = {
            anos: self.member_service.create_member({"name": f"Nascido há {anos}", "birth_date": str(HOJE.year - anos)})
            for anos in (10, 17, 18, 19)
        }
        achados = {m["id"] for m in self.guardian_service.minor_members_without_guardians()}
        # Quem faz 18 neste ano pode ainda não ter feito — só em 31/12 é certo que fez.
        esperados = {10, 17} if (HOJE.month, HOJE.day) == (12, 31) else {10, 17, 18}
        self.assertEqual({criados[anos] for anos in esperados}, achados)


class EstornoTest(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        membro = self.member_service.create_member({"name": "Ana"})
        self.lancamento = self.finance_service.save_payment(
            {"member_id": membro, "amount": "50", "status": "paid", "payment_date": "2026-01-15"}
        )

    def _situacao(self, status: str) -> str:
        gravado = self.db.get_payment(self.lancamento)
        self.finance_service.save_payment({**gravado, "status": status}, self.lancamento)
        return self.db.get_payment(self.lancamento)["payment_date"]

    def test_voltar_a_pendente_esquece_a_data_e_pagar_de_novo_usa_hoje(self) -> None:
        for status in ("pending", "late"):
            with self.subTest(status):
                self.assertEqual("", self._situacao(status))
                self.assertEqual(HOJE.isoformat(), self._situacao("paid"))

    def test_data_digitada_com_a_mensalidade_pendente_fica_gravada(self) -> None:
        membro = self.member_service.create_member({"name": "Bia"})
        dados = {"member_id": membro, "amount": "50", "status": "pending", "payment_date": "2026-12-24"}
        lancamento = self.finance_service.save_payment(dados)
        self.assertEqual("2026-12-24", self.db.get_payment(lancamento)["payment_date"])
        # Editar o que segue pendente não é estorno.
        self.finance_service.save_payment({**dados, "payment_date": "2026-12-23"}, lancamento)
        self.assertEqual("2026-12-23", self.db.get_payment(lancamento)["payment_date"])

    def test_cancelado_e_isento_guardam_a_data(self) -> None:
        for status in ("canceled", "exempt"):
            self.assertEqual("2026-01-15", self._situacao(status))


class ResumoFinanceiroTest(CoreServiceTestCase):
    def test_todo_total_sai_com_dois_decimais(self) -> None:
        membro = self.member_service.create_member({"name": "Ana"})
        for status in ("pending", "late", "exempt"):
            for valor in ("33.10", "33.10", "33.10"):
                self.finance_service.save_payment({"member_id": membro, "amount": valor, "status": status})
        resumo = self.finance_service.finance_summary()
        self.assertEqual(
            [99.3] * 3, [resumo[f"{status}_amount"] for status in ("pending", "late", "exempt")]
        )


class ManutencaoConcluidaTest(CoreServiceTestCase):
    def test_concluir_de_novo_mantem_a_data(self) -> None:
        item = self.inventory_service.save_item({"name": "Relógio"})
        conserto = self.inventory_service.save_maintenance(
            {"item_id": item, "description": "Bateria", "opened_date": "2026-05-01"}
        )
        self.inventory_service.close_maintenance(conserto, "2026-05-10")
        self.inventory_service.close_maintenance(conserto)
        self.assertEqual("2026-05-10", self.db.get_inventory_maintenance(conserto)["resolved_date"])


class PortalSemAulaCanceladaTest(CoreServiceTestCase):
    def test_canceladas_nao_aparecem_nem_ocupam_vaga(self) -> None:
        for dia in range(1, 12):
            self.training_service.save_session(
                {
                    "title": f"Aula {'cancelada' if dia <= 10 else 'mantida'} {dia}",
                    "session_date": (HOJE + timedelta(days=dia)).isoformat(),
                    "status": "canceled" if dia <= 10 else "planned",
                    "club_id": 1,
                }
            )
        pagina = self.export_service.export_club_portal(self.backup_dir.parent / "portal", club_id=1)
        texto = pagina.read_text(encoding="utf-8")
        self.assertNotIn("Aula cancelada", texto)
        self.assertIn("Aula mantida 11", texto)

    def test_as_dez_vagas_sao_das_aulas_mais_proximas(self) -> None:
        for dia in range(1, 13):
            self.training_service.save_session(
                {
                    "title": f"Aula do dia {dia:02d}",
                    "session_date": (HOJE + timedelta(days=dia)).isoformat(),
                    "club_id": 1,
                }
            )
        pagina = self.export_service.export_club_portal(self.backup_dir.parent / "portal", club_id=1)
        tabela = pagina.read_text(encoding="utf-8")
        # Só a tabela de aulas tem a célula com o título sozinho.
        achados = [dia for dia in range(1, 13) if f"<td>Aula do dia {dia:02d}</td>" in tabela]
        self.assertEqual(list(range(1, 11)), achados)
        self.assertLess(tabela.index("<td>Aula do dia 01</td>"), tabela.index("<td>Aula do dia 02</td>"))


class TodosPresentesTest(CoreServiceTestCase):
    def test_justificada_fica_e_a_nota_dos_outros_tambem(self) -> None:
        ana, bia, caio = (self.member_service.create_member({"name": nome}) for nome in ("Ana", "Bia", "Caio"))
        aula = self.training_service.save_session({"title": "Finais", "session_date": "2026-11-01", "club_id": 1})
        self.training_service.record_attendance(
            aula,
            [
                {"member_id": ana, "status": "justified", "notes": "atestado"},
                {"member_id": bia, "status": "absent", "notes": "saiu mais cedo"},
            ],
        )
        TrainingController(self.db, self.training_service).mark_all_present(aula)
        chamada = {
            m["id"]: (m["attendance_status"], m["attendance_notes"])
            for m in self.db.list_session_members_for_attendance(aula)
        }
        self.assertEqual(
            {ana: ("justified", "atestado"), bia: ("present", "saiu mais cedo"), caio: ("present", "")}, chamada
        )


class NumeroDoWhatsAppTest(CoreServiceTestCase):
    CASOS = {
        "(11) 98888-7777": "5511988887777",
        "(55) 99123-4567": "5555991234567",  # DDD 55 (Santa Maria/RS), não o código do país
        "55 3222-1234": "555532221234",
        "55 55 99123-4567": "5555991234567",
        "+55 11 98888-7777": "5511988887777",
        "+351 912 345 678": "351912345678",
        "+1 212 555 0100": "12125550100",
    }

    def test_mesma_regra_na_ficha_do_membro_e_na_comunicacao(self) -> None:
        for digitado, numero in self.CASOS.items():
            with self.subTest(digitado):
                self.assertEqual(f"https://wa.me/{numero}", whatsapp_url(digitado))
                self.assertEqual(
                    f"https://wa.me/{numero}?text=oi", MessageService().generate_whatsapp_link(digitado, "oi")
                )


class ReferenciaComOAnoNaFrenteTest(CoreServiceTestCase):
    def test_ano_primeiro_e_o_mesmo_mes(self) -> None:
        membro = self.member_service.create_member({"name": "Ana", "member_type": "socio"})
        plano = self.finance_service.save_plan({"name": "Mensal", "amount": "100"})
        for digitado, gravado in {"2026/12": "2026-12", "2026-1": "2026-01", "2026/3": "2026-03"}.items():
            with self.subTest(digitado):
                self.finance_service.save_payment(
                    {"member_id": membro, "plan_id": plano, "reference_period": digitado, "status": "pending"}
                )
                gerado = self.finance_service.generate_recurring_payments(plano, gravado, f"{gravado}-10")
                self.assertEqual((0, 1), (gerado["created"], gerado["skipped"]))
        with self.assertRaises(AppError):
            self.finance_service.generate_recurring_payments(plano, "2026/13", "2026-12-10")
