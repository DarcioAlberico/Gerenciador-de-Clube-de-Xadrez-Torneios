"""Financeiro do clube: caixa pela data do pagamento, valor digitado e cobrança única."""
from __future__ import annotations

from datetime import date, timedelta

from src.services.constants import AppError
from src.services.report_engine import ReportEngine
from src.ui.home import HomeSnapshot, build_pendencies
from src.ui.screens.finance.state import PaymentForm, TransactionForm
from tests.support.core_service_base import CoreServiceTestCase


class _Financeiro(CoreServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.membro = self.member_service.create_member({"name": "Ana", "member_type": "socio"})

    def _lancar(self, *, plano: int | None = None, status: str = "paid", **textos: str) -> int:
        return self.finance_service.save_payment(
            PaymentForm(textos, member_id=self.membro, plan_id=plano, status=status).payload()
        )

    def _movimentar(self, tipo: str, **textos: str) -> int:
        return self.finance_service.save_transaction(TransactionForm(textos, type=tipo).payload())


class RegimeDeCaixaTest(_Financeiro):
    """Pago entra no dia em que o dinheiro entrou; o que falta receber, no vencimento."""

    def setUp(self) -> None:
        super().setUp()
        self.atrasada = self._lancar(amount="100", due_date="2025-12-10", payment_date="2026-01-15")
        self.adiantada = self._lancar(amount="70", due_date="2026-02-10", payment_date="2026-01-20")
        self.avulsa = self._lancar(amount="50", payment_date="2026-01-18")
        self.pendente = self._lancar(amount="30", due_date="2026-01-25", status="pending")
        self._movimentar("expense", amount="80", transaction_date="2026-01-16", description="Luz")

    def _dre(self, inicio: str, fim: str) -> tuple[float, float]:
        dre = ReportEngine(self.db, self.finance_service).calculate_dre(inicio, fim)
        return dre["total_income"], dre["net_balance"]

    def test_dre_do_mes_soma_o_que_entrou_no_mes(self) -> None:
        self.assertEqual((220.0, 140.0), self._dre("2026-01-01", "2026-01-31"))
        self.assertEqual((0, 0), self._dre("2025-12-01", "2025-12-31"))
        self.assertEqual((0, 0), self._dre("2026-02-01", "2026-02-28"))

    def test_resumo_e_tabela_da_tela_fecham_com_o_dre(self) -> None:
        resumo = self.finance_service.finance_summary("2026-01-01", "2026-01-31")
        linhas = self.finance_service.payments_report("2026-01-01", "2026-01-31")
        self.assertEqual((220.0, 140.0, 3), (resumo["paid_amount"], resumo["net_balance"], resumo["paid"]))
        self.assertEqual(
            {self.atrasada, self.adiantada, self.avulsa, self.pendente}, {linha["id"] for linha in linhas}
        )

    def test_pendente_continua_pelo_vencimento(self) -> None:
        self.assertEqual([], self.finance_service.payments_report("2026-01-26", "2026-01-31"))
        (linha,) = self.finance_service.payments_report("2026-01-25", "2026-01-25")
        self.assertEqual(self.pendente, linha["id"])

    def test_pago_antigo_sem_data_de_pagamento_usa_o_vencimento(self) -> None:
        self.db.create_payment(self.membro, amount=10, status="paid", due_date="2024-03-10")
        self.assertEqual((10.0, 10.0), self._dre("2024-03-01", "2024-03-31"))


class InadimplentesDoPainelTest(_Financeiro):
    def test_conta_cada_membro_atrasado_uma_vez(self) -> None:
        vencida = (date.today() - timedelta(days=40)).isoformat()
        self._lancar(amount="100", due_date=vencida, status="pending")
        self._lancar(amount="100", due_date=vencida, status="pending")
        em_dia = self.member_service.create_member({"name": "Bia"})
        self.finance_service.save_payment(
            {"member_id": em_dia, "amount": "100", "due_date": date.today().isoformat(), "status": "pending"}
        )
        self.finance_service.save_payment({"member_id": em_dia, "amount": "100", "status": "pending"})

        atrasados = self.dashboard_service.overview()["defaulters_count"]

        self.assertEqual(1, atrasados)
        (aviso,) = [p for p in build_pendencies(HomeSnapshot(defaulters=atrasados)) if p.key == "financeiro"]
        self.assertEqual("1 membro com mensalidade em atraso", aviso.title)


class CobrancaUnicaTest(_Financeiro):
    def setUp(self) -> None:
        super().setUp()
        self.plano = self.finance_service.save_plan({"name": "Mensal", "amount": "100"})

    def _gerar(self) -> tuple[int, int]:
        feito = self.finance_service.generate_recurring_payments(self.plano, "2026-01", "2026-01-10")
        return feito["created"], feito["skipped"]

    def _referencia(self, digitado: str) -> str:
        lancamento = self._lancar(plano=self.plano, amount="100", reference_period=digitado, status="pending")
        return self.db.get_payment(lancamento)["reference_period"]

    def test_mes_lancado_a_mao_nao_e_cobrado_de_novo(self) -> None:
        self.assertEqual("2026-01", self._referencia("01/2026"))
        self.assertEqual((0, 1), self._gerar())

    def test_referencia_gravada_antes_da_regra_tambem_conta(self) -> None:
        self.db.create_payment(self.membro, self.plano, reference_period="1/2026", amount=100)
        self.assertEqual((0, 1), self._gerar())

    def test_formas_aceitas_e_texto_livre(self) -> None:
        casos = {
            "1/2026": "2026-01", "12-2026": "2026-12", " 2026-01 ": "2026-01",
            "13/2026": "13/2026", "0/2026": "0/2026", "10/01/2026": "10/01/2026", "01/26": "01/26",
            "Janeiro/2026": "Janeiro/2026", "Curso de férias": "Curso de férias", "": "",
        }
        for digitado, esperado in casos.items():
            with self.subTest(digitado):
                self.assertEqual(esperado, self._referencia(digitado))


class ValorDigitadoTest(_Financeiro):
    def setUp(self) -> None:
        super().setUp()
        self.plano = self.finance_service.save_plan({"name": "Mensal", "amount": "100"})

    def _valor(self, digitado: str) -> float:
        return self.db.get_payment(self._lancar(plano=self.plano, amount=digitado, status="pending"))["amount"]

    def test_em_branco_vale_o_do_plano(self) -> None:
        self.assertEqual((100.0, 100.0), (self._valor(""), self._valor("  ")))

    def test_zero_digitado_e_zero(self) -> None:
        self.assertEqual((0.0, 0.0), (self._valor("0"), self._valor("0,00")))

    def test_marcar_pago_mantem_o_zero(self) -> None:
        lancamento = self._lancar(plano=self.plano, amount="0", status="pending")
        self.finance_service.mark_payment_paid(lancamento)
        self.assertEqual(0.0, self.db.get_payment(lancamento)["amount"])

    def test_negativo_e_recusado_com_plano_ou_sem(self) -> None:
        for plano in (self.plano, None):
            with self.subTest(plano=plano), self.assertRaisesRegex(AppError, "não pode ser negativo"):
                self._lancar(plano=plano, amount="-30")


class FluxoDeCaixaTest(_Financeiro):
    def test_despesa_negativa_e_recusada(self) -> None:
        with self.assertRaisesRegex(AppError, "não pode ser negativo"):
            self._movimentar("expense", amount="-200", transaction_date="2026-01-06", description="Aluguel")
        self.assertEqual([], self.finance_service.list_transactions())

    def test_data_em_branco_vale_hoje(self) -> None:
        hoje = date.today().isoformat()
        self._movimentar("expense", amount="300", transaction_date="", description="Troféus")
        self.assertEqual(300.0, self.finance_service.finance_summary(hoje, hoje)["expense_amount"])

    def test_data_impossivel_e_recusada(self) -> None:
        with self.assertRaisesRegex(AppError, "Data da transação inválida"):
            self._movimentar("income", amount="1", transaction_date="31/02/2026", description="Rifa")
