"""Aulas e presenças + Financeiro migradas pela B-6 — estado e controladores, sem janela.

Os defeitos que a migração corrigiu têm teste próprio aqui:

- "Imprimir recibo" chamava um ``dict`` e quebrava antes de começar;
- a aba "Fluxo de Caixa" não tinha botão (salvar/excluir existiam e ninguém chamava);
- o resumo saía em formato americano ("R$ 1,500.00");
- o tipo da transação aparecia cru ("income"/"expense").
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path
from typing import Any

from src.services.constants import AppError
from src.ui.screens.finance.controller import FinanceController
from src.ui.screens.finance.state import (
    FinanceState,
    PaymentForm,
    PlanForm,
    SponsorForm,
    TransactionForm,
    payment_matches,
    payment_row,
    payment_tags,
    plan_option_label,
    plan_row,
    receipt_file_name,
    recurring_message,
    summary_texts,
    transaction_row,
    transaction_type,
    transaction_type_label,
)
from src.ui.screens.shared.options import OptionMenuState, club_label
from src.ui.screens.training.controller import TrainingController
from src.ui.screens.training.state import (
    SessionForm,
    TrainingState,
    attendance_row,
    session_matches,
    session_row,
)

RAIZ = Path(__file__).resolve().parents[1]
TELAS = RAIZ / "src" / "ui" / "screens"


# ---- Aulas e presenças ------------------------------------------------------ #


SESSAO = {
    "id": 7,
    "title": "Finais de torre",
    "session_date": "2026-03-10",
    "start_time": "14:00",
    "end_time": "",
    "club_name": "Clube Centro",
    "class_name": "Turma A",
    "learning_level_name": None,
    "training_list_name": "Lista 1",
    "instructor": "Ana",
    "session_type": "treino",
    "status": "done",
    "present_count": 5,
    "absent_count": 1,
}


class TrainingStateTest(unittest.TestCase):
    def test_linha_traduz_tipo_e_status_e_junta_horario(self) -> None:
        linha = session_row(SESSAO)
        self.assertEqual((7, "Finais de torre", "2026-03-10", "14:00"), linha[:4])
        self.assertEqual(("Treino", "Realizada", 5, 1), linha[8:])
        self.assertEqual("", linha[6])  # nível ausente vira vazio, não "None"

    def test_busca_sem_caixa_em_qualquer_campo(self) -> None:
        self.assertTrue(session_matches(SESSAO, "  ANA "))
        self.assertTrue(session_matches(SESSAO, "turma a"))
        self.assertTrue(session_matches(SESSAO, ""))
        self.assertFalse(session_matches(SESSAO, "abertura"))

    def test_chamada_sem_marcacao(self) -> None:
        linha = attendance_row({"id": 3, "name": "Rui", "category": "Sub-12", "attendance_status": None})
        self.assertEqual((3, "Rui", "", "Sub-12", "Não marcado", ""), linha)
        marcada = attendance_row({"id": 3, "name": "Rui", "category": "", "attendance_status": "absent"})
        self.assertEqual("Falta", marcada[4])

    def test_menu_com_opcao_vazia(self) -> None:
        menu = OptionMenuState(none_label="Sem turma")
        valores = menu.load([{"id": 4, "name": "A"}, {"id": 9, "name": "B"}], lambda c: f"{c['id']} - {c['name']}")
        self.assertEqual(["Sem turma", "4 - A", "9 - B"], valores)
        self.assertEqual("9 - B", menu.label_for(9))
        self.assertEqual("9 - B", menu.label_for("9"))
        self.assertEqual("Sem turma", menu.label_for(None))
        self.assertEqual("Sem turma", menu.label_for(77))  # sumiu do menu: primeiro item
        self.assertIsNone(menu.id_for("Sem turma"))
        self.assertEqual(4, menu.id_for("4 - A"))

    def test_menu_sem_itens_usa_o_reserva(self) -> None:
        menu = OptionMenuState(fallback=("1 - Clube padrão (Clube)", 1))
        self.assertEqual(["1 - Clube padrão (Clube)"], menu.load([], str))
        self.assertEqual(1, menu.id_for("1 - Clube padrão (Clube)"))

    def test_rotulo_do_clube(self) -> None:
        self.assertEqual("2 - X (Escola)", club_label({"id": 2, "name": "X", "kind": "school"}, {"school": "Escola"}))
        self.assertEqual("2 - X (novo)", club_label({"id": 2, "name": "X", "kind": "novo"}, {}))

    def test_payload_da_aula(self) -> None:
        form = SessionForm(texts={"title": "Aula 1"}, session_type="aula", club_id=None, class_id=3)
        payload = form.payload()
        self.assertEqual("Aula 1", payload["title"])
        self.assertEqual("", payload["homework"])
        self.assertEqual(1, payload["club_id"])  # sem clube: o padrão
        self.assertEqual(3, payload["class_id"])

    def test_trocar_de_aula_esquece_a_chamada(self) -> None:
        estado = TrainingState(session_id=1, attendance_members={"I001": 5})
        estado.select_session(2)
        self.assertEqual((2, {}), (estado.session_id, estado.attendance_members))


class _TrainingDb:
    def __init__(self) -> None:
        self.sessions = [SESSAO, {**SESSAO, "id": 8, "title": "Abertura", "instructor": "Bia"}]
        self.chamada: list[dict[str, Any]] = []

    def list_session_members_for_attendance(self, _session_id: int) -> list[dict[str, Any]]:
        return self.chamada

    def list_training_sessions(self, start_date: str, end_date: str) -> list[dict[str, Any]]:
        self.filtro = (start_date, end_date)
        return self.sessions

    def list_classes(self, club_id: int, active_only: bool) -> list[dict[str, Any]]:
        return [{"id": 1, "name": "A"}]


class _TrainingService:
    def __init__(self) -> None:
        self.chamadas: list[tuple[int, list[dict[str, Any]]]] = []

    def record_attendance(self, session_id: int, rows: list[dict[str, Any]]) -> None:
        self.chamadas.append((session_id, rows))


class TrainingControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.db = _TrainingDb()
        self.service = _TrainingService()
        self.controller = TrainingController(self.db, self.service)

    def test_linhas_filtradas_pela_busca_e_datas_aparadas(self) -> None:
        linhas = self.controller.session_rows("bia", " 2026-01-01 ", "")
        self.assertEqual([8], [linha[0] for linha in linhas])
        self.assertEqual(("2026-01-01", ""), self.db.filtro)

    def test_turmas_sem_clube_nem_consulta(self) -> None:
        self.assertEqual([], self.controller.classes(None))
        self.assertEqual([{"id": 1, "name": "A"}], self.controller.classes(2))

    def test_marcar_exige_aula_e_membro(self) -> None:
        with self.assertRaises(AppError):
            self.controller.mark_attendance(None, 3, "present", "")
        with self.assertRaises(AppError):
            self.controller.mark_attendance(7, None, "present", "")
        self.controller.mark_attendance(7, 3, "justified", "atestado")
        self.assertEqual([(7, [{"member_id": 3, "status": "justified", "notes": "atestado"}])], self.service.chamadas)

    def test_todos_presentes(self) -> None:
        with self.assertRaises(AppError):
            self.controller.mark_all_present(None)
        with self.assertRaises(AppError):
            self.controller.mark_all_present(7)
        self.db.chamada = [
            {"id": 1, "attendance_status": None, "attendance_notes": None},
            {"id": 2, "attendance_status": "absent", "attendance_notes": "chegou às 10h"},
            {"id": 3, "attendance_status": "justified", "attendance_notes": "atestado"},
        ]
        self.controller.mark_all_present(7)
        self.assertEqual(
            [
                {"member_id": 1, "status": "present", "notes": ""},
                {"member_id": 2, "status": "present", "notes": "chegou às 10h"},
            ],
            self.service.chamadas[0][1],
        )


# ---- Financeiro ------------------------------------------------------------- #


PAGAMENTO = {
    "id": 11,
    "member_name": "Rui Costa",
    "description": "Mensalidade",
    "reference_period": "2026-03",
    "due_date": "2026-03-10",
    "payment_date": None,
    "amount": 1500.0,
    "effective_status": "late",
    "plan_name": "Plano Ouro",
}


class FinanceStateTest(unittest.TestCase):
    def test_resumo_em_reais(self) -> None:
        textos = summary_texts({"net_balance": -1234.5, "paid_amount": 1500, "late_amount": None})
        self.assertEqual("-R$ 1.234,50", textos["net_balance"])
        self.assertEqual("R$ 1.500,00", textos["paid_amount"])
        self.assertEqual("R$ 0,00", textos["late_amount"])
        self.assertEqual("R$ 0,00", textos["income_amount"])  # chave ausente

    def test_linha_de_pagamento_em_reais_e_marcada_quando_atrasada(self) -> None:
        linha = payment_row(PAGAMENTO)
        self.assertEqual("R$ 1.500,00", linha[6])
        self.assertEqual("", linha[5])
        self.assertEqual(("late",), payment_tags(PAGAMENTO))
        self.assertEqual((), payment_tags({**PAGAMENTO, "effective_status": "paid"}))

    def test_filtro_por_status_e_busca(self) -> None:
        self.assertTrue(payment_matches(PAGAMENTO, "", None))
        self.assertTrue(payment_matches(PAGAMENTO, "OURO", "late"))
        self.assertFalse(payment_matches(PAGAMENTO, "", "paid"))
        self.assertFalse(payment_matches(PAGAMENTO, "prata", None))

    def test_plano(self) -> None:
        plano = {"id": 2, "name": "Ouro", "amount": 99.9, "billing_cycle": "monthly", "active": 0, "payments_count": 3}
        self.assertEqual((2, "Ouro", "R$ 99,90", "Mensal", "Não", 3), plan_row(plano))
        self.assertEqual("2 - Ouro (R$ 99,90)", plan_option_label(plano))
        self.assertEqual(1, PlanForm(name="x", active=True).payload()["active"])
        self.assertEqual(0, PlanForm(name="x", active=False).payload()["active"])

    def test_tipo_da_transacao_vai_e_volta(self) -> None:
        self.assertEqual("Receita", transaction_type_label("income"))
        self.assertEqual("Despesa", transaction_type_label("expense"))
        self.assertEqual("expense", transaction_type("Despesa"))
        self.assertEqual("income", transaction_type("???"))
        linha = transaction_row({"id": 1, "transaction_date": "2026-01-02", "type": "expense", "amount": 50})
        self.assertEqual("Despesa", linha[2])
        self.assertEqual("R$ 50,00", linha[5])

    def test_payloads(self) -> None:
        self.assertEqual(
            {"description": "Luz", "amount": "120,50", "transaction_date": "", "category": "",
             "payment_method": "", "notes": "", "type": "expense"},
            TransactionForm({"description": "Luz", "amount": "120,50"}, type="expense").payload(),
        )
        pagamento = PaymentForm({"amount": "1.500"}, member_id=4, plan_id=None, status="paid").payload()
        self.assertEqual((4, None, "paid", "1.500"), (
            pagamento["member_id"], pagamento["plan_id"], pagamento["status"], pagamento["amount"]
        ))
        self.assertEqual("ACME", SponsorForm({"name": "ACME"}).payload()["name"])

    def test_mensagens(self) -> None:
        texto = recurring_message({"plan_name": "Ouro", "reference_period": "2026-04", "created": 3, "skipped": 1})
        self.assertIn("Plano: Ouro", texto)
        self.assertIn("Criadas: 3", texto)
        self.assertEqual("recibo_000042.pdf", receipt_file_name(42))


class _FinanceService:
    def __init__(self) -> None:
        self.apagadas: list[int] = []
        self.salvas: list[tuple[dict[str, Any], int | None]] = []

    def payments_report(self, start: str, end: str) -> list[dict[str, Any]]:
        return [PAGAMENTO, {**PAGAMENTO, "id": 12, "effective_status": "paid", "member_name": "Ana"}]

    def list_transactions(self) -> list[dict[str, Any]]:
        return [{"id": 5, "transaction_date": "2026-01-01", "type": "income", "description": "Doação", "amount": 10}]

    def save_transaction(self, payload: dict[str, Any], transaction_id: int | None) -> int:
        self.salvas.append((payload, transaction_id))
        return transaction_id or 6

    def delete_transaction(self, transaction_id: int) -> None:
        self.apagadas.append(transaction_id)

    def toggle_plan_active(self, plan_id: int) -> None:
        self.alternado = plan_id


class FinanceControllerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.service = _FinanceService()
        self.controller = FinanceController(db=None, finance_service=self.service, export_service=None)

    def test_linhas_de_pagamento_com_filtro_e_marca(self) -> None:
        linhas = self.controller.payment_rows("", "", "", "late")
        self.assertEqual([(11, ("late",))], [(valores[0], marcas) for valores, marcas in linhas])
        self.assertEqual(2, len(self.controller.payment_rows("", "", "", None)))

    def test_exigencias_de_selecao(self) -> None:
        for exigir in (
            self.controller.require_plan,
            self.controller.require_payment,
            self.controller.require_transaction,
            self.controller.require_sponsor,
        ):
            with self.subTest(exigir=exigir.__name__), self.assertRaises(AppError):
                exigir(None)
        self.assertEqual(3, self.controller.require_payment(3))

    def test_alternar_plano_exige_selecao(self) -> None:
        with self.assertRaises(AppError):
            self.controller.toggle_plan(None)
        self.assertEqual(4, self.controller.toggle_plan(4))
        self.assertEqual(4, self.service.alternado)

    def test_plano_das_mensalidades_recorrentes(self) -> None:
        self.assertEqual(2, self.controller.recurring_plan(2, 9))
        self.assertEqual(9, self.controller.recurring_plan(None, 9))
        with self.assertRaises(AppError):
            self.controller.recurring_plan(None, None)

    def test_fluxo_de_caixa_salva_e_exclui(self) -> None:
        self.assertEqual("Receita", self.controller.transaction_rows()[0][2])
        novo = self.controller.save_transaction(TransactionForm({"description": "x"}), None)
        self.assertEqual(6, novo)
        self.controller.delete_transaction(5)
        self.assertEqual([5], self.service.apagadas)

    def test_estado_guarda_uma_selecao_por_tabela(self) -> None:
        estado = FinanceState(transaction_id=3)
        self.assertEqual((None, None, 3, None), (estado.plan_id, estado.payment_id, estado.transaction_id, estado.sponsor_id))


# ---- Estrutura -------------------------------------------------------------- #


def _chamadas(arquivo: Path) -> set[str]:
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
    return {
        getattr(no.func, "attr", getattr(no.func, "id", ""))
        for no in ast.walk(arvore)
        if isinstance(no, ast.Call)
    }


class EstruturaTest(unittest.TestCase):
    def test_fachada_continua_compondo_as_duas_telas(self) -> None:
        from src.ui.screens.admin_training_finance import TrainingFinanceMixin

        self.assertTrue(callable(TrainingFinanceMixin.show_training))
        self.assertTrue(callable(TrainingFinanceMixin.show_finance))

    def test_estado_e_controlador_nao_importam_tk(self) -> None:
        for pacote in ("training", "finance"):
            for nome in ("state.py", "controller.py"):
                texto = (TELAS / pacote / nome).read_text(encoding="utf-8")
                with self.subTest(arquivo=f"{pacote}/{nome}"):
                    self.assertNotIn("customtkinter", texto)
                    self.assertNotIn("tkinter", texto)

    def test_fluxo_de_caixa_tem_os_tres_botoes(self) -> None:
        """A aba existia sem botão nenhum: o molde liga salvar, novo e excluir (com confirmação)."""
        from src.ui.screens.finance.cashflow import CashflowTab
        from src.ui.screens.finance.records import RecordTab

        self.assertTrue(issubclass(CashflowTab, RecordTab))
        chamadas = _chamadas(TELAS / "finance" / "records.py")
        self.assertIn("_grid_form_buttons", chamadas)
        self.assertIn("DangerAction", chamadas)
        self.assertIn("_confirm_action", chamadas)

    def test_imprimir_recibo_nao_chama_o_estado_como_funcao(self) -> None:
        arquivo = TELAS / "finance" / "memberships.py"
        self.assertNotIn("selected_payment_id", _chamadas(arquivo))
        texto = arquivo.read_text(encoding="utf-8")
        self.assertIn("busy_widget=self.print_button", texto)

    def test_nenhum_dinheiro_em_formato_americano(self) -> None:
        """Nenhum ``f"{valor:,.2f}"`` (a docstring pode citá-lo; o código, não)."""
        for arquivo in (TELAS / "finance").glob("*.py"):
            especificacoes = [
                ast.unparse(no.format_spec)
                for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8")))
                if isinstance(no, ast.FormattedValue) and no.format_spec is not None
            ]
            with self.subTest(arquivo=arquivo.name):
                self.assertFalse([e for e in especificacoes if ",." in e], especificacoes)


if __name__ == "__main__":
    unittest.main()
