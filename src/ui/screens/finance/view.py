"""Financeiro — a tela (B-6): o cabeçalho e as três abas.

Antes: um método de 750 linhas em ``admin_training_finance.py``. Agora cada
aba é um módulo — [`memberships.py`](memberships.py), [`cashflow.py`](cashflow.py)
e [`sponsors.py`](sponsors.py) — sobre o mesmo ``FinanceController`` e o mesmo
``FinanceState``. O resumo (na aba de mensalidades) soma o fluxo de caixa, por
isso salvar ou excluir transação o redesenha.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

from ...i18n import t
from .cashflow import CashflowTab
from .controller import FinanceController
from .memberships import MembershipsTab
from .sponsors import SponsorsTab
from .state import FinanceState


class FinanceMixin:
    def show_finance(self) -> None:
        self._finance_view = FinanceView(self)
        self._finance_view.build()


class FinanceView:
    def __init__(self, host: Any) -> None:
        self.host = host
        self.state = FinanceState()
        self.controller = FinanceController(host.db, host.finance_service, host.export_service)
        self.memberships = MembershipsTab(host, self.controller, self.state)
        self.cashflow = CashflowTab(host, self.controller, self.state, on_change=self.memberships.reload_summary)
        self.sponsors = SponsorsTab(host, self.controller, self.state)

    def build(self) -> None:
        host = self.host
        host._clear_content()
        host._page_title(t("finance.title"), t("finance.subtitle"))
        self.tabs = ctk.CTkTabview(host.content)
        self.tabs.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        self.memberships.build(self.tabs.add(t("finance.tab.memberships")))
        self.cashflow.build(self.tabs.add(t("finance.tab.cashflow")))
        self.sponsors.build(self.tabs.add(t("finance.tab.sponsors")))
