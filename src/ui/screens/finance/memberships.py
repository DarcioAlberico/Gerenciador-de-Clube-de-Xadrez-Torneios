"""Financeiro — aba "Mensalidades e Planos" (B-6): planos, lançamentos, resumo e recibo.

Correções que vieram com a migração:

- "Imprimir recibo" chamava ``selected_payment_id()`` — um ``dict`` — e quebrava
  com ``TypeError`` antes de qualquer coisa;
- o resumo mostrava "R$ 1,500.00" (formato americano); agora ``format_brl``;
- exportar e imprimir desabilitam o próprio botão enquanto o PDF é gerado
  (``busy_widget``, F5.9).
"""
from __future__ import annotations

import os
import tempfile
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog
from typing import Any

import customtkinter as ctk

from src.services.constants import BILLING_CYCLES, PAYMENT_STATUSES

from ...components import FormStack, WrapRow, debounce, secondary_button
from ...i18n import t
from ...support import (
    BILLING_CYCLE_VALUES,
    PAYMENT_STATUS_VALUES,
    THEME_APP_BG,
    THEME_DANGER,
    THEME_TEXT_SUB,
    font_kpi_value,
)
from ..training.state import OptionMenuState
from .controller import FinanceController
from .state import (
    DEFAULT_CYCLE,
    DEFAULT_PAYMENT_STATUS,
    LATE,
    PAYMENT_DATE_FIELDS,
    FinanceState,
    PaymentForm,
    PlanForm,
    form_texts,
    payment_columns,
    payment_fields,
    plan_columns,
    plan_fields,
    plan_option_label,
    receipt_file_name,
    recurring_message,
    summary_items,
    summary_texts,
)

FIELD_WIDTH = 260


def make_tree(host: Any, area: Any, row: int, columns: tuple[tuple[str, str, int], ...], pady: Any = 0) -> Any:
    """Painel + tabela na linha ``row`` da coluna ``area`` (as três abas usam)."""
    holder = host._make_panel(area)
    holder.grid(row=row, column=0, sticky="nsew", pady=pady)
    holder.grid_columnconfigure(0, weight=1)
    holder.grid_rowconfigure(0, weight=1)
    return host._make_tree(
        holder,
        [code for code, _, _ in columns],
        {code: titulo for code, titulo, _ in columns},
        {code: largura for code, _, largura in columns},
    )


def select_row(tree: Any, item_id: int, on_select: Callable[[], None]) -> None:
    """Seleciona a linha cujo primeiro valor é ``item_id`` e repete o efeito do clique."""
    for item in tree.get_children():
        valores = tree.item(item, "values")
        if valores and int(valores[0]) == item_id:
            tree.selection_set(item)
            tree.see(item)
            on_select()
            return


def selected_id(tree: Any) -> int | None:
    selecionado = tree.selection()
    if not selecionado:
        return None
    return int(tree.item(selecionado[0], "values")[0])


def fill_entries(entries: dict[str, Any], texts: dict[str, str]) -> None:
    for chave, entrada in entries.items():
        entrada.delete(0, "end")
        valor = texts.get(chave, "")
        if valor:
            entrada.insert(0, valor)


def button_column(form: Any, pilha: FormStack) -> ctk.CTkFrame:
    """Coluna transparente na pilha para ``_grid_form_buttons`` — a pilha segue contando as linhas."""
    coluna = ctk.CTkFrame(form, fg_color="transparent")
    coluna.grid_columnconfigure(0, weight=1)
    pilha.widget(coluna)
    return coluna


class MembershipsTab:
    def __init__(self, host: Any, controller: FinanceController, state: FinanceState) -> None:
        self.host = host
        self.controller = controller
        self.state = state
        self.plans = OptionMenuState(none_label=t("finance.option.no_plan"))

    # ---- Montagem --------------------------------------------------------- #

    def build(self, parent: Any) -> None:
        body = ctk.CTkFrame(parent, fg_color="transparent")
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self._build_form(body)
        self._build_right(body)
        self.reload_member_options()
        self.reload_plan_options()
        self.clear_plan_form()
        self.clear_payment_form()
        self.status_filter.set(t("finance.filter.all_statuses"))
        self.reload_plans()
        self.reload_payments()

    def _build_form(self, body: ctk.CTkFrame) -> None:
        host = self.host
        form = host._make_scrollable_panel(body)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 16))
        pilha = FormStack(form)

        pilha.section(t("finance.plan.section"))
        self.plan_entries: dict[str, Any] = {}
        for chave, rotulo in plan_fields():
            self.plan_entries[chave] = pilha.text(rotulo, width=FIELD_WIDTH)
        self.cycle_option = pilha.select(t("finance.plan.field.cycle"), list(BILLING_CYCLE_VALUES), width=FIELD_WIDTH)
        self.active_check = pilha.widget(ctk.CTkCheckBox(form, text=t("finance.plan.field.active")))
        host._grid_form_buttons(
            button_column(form, pilha),
            [
                (t("finance.plan.action.new"), self.clear_plan_form),
                (t("finance.plan.action.save"), self._save_plan),
                (t("finance.plan.action.toggle"), self._toggle_plan),
            ],
            0,
            padx=0,
        )

        pilha.section(t("finance.payment.section"))
        self.member_option = pilha.select(
            t("finance.payment.field.member"), [t("finance.option.no_members")], width=FIELD_WIDTH
        )
        self.plan_option = pilha.select(
            t("finance.payment.field.plan"), [t("finance.option.no_plan")], width=FIELD_WIDTH
        )
        self.payment_entries: dict[str, Any] = {}
        for chave, rotulo in payment_fields():
            if chave in PAYMENT_DATE_FIELDS:
                self.payment_entries[chave] = pilha.field(rotulo, lambda box: host._make_date_entry(box, width=30))
            else:
                self.payment_entries[chave] = pilha.text(rotulo, width=FIELD_WIDTH)
        self.payment_status_option = pilha.select(
            t("finance.payment.field.status"), list(PAYMENT_STATUS_VALUES), width=FIELD_WIDTH
        )
        coluna = button_column(form, pilha)
        acoes = [
            (t("finance.payment.action.new"), self.clear_payment_form),
            (t("finance.payment.action.save"), self._save_payment),
            (t("finance.payment.action.mark_paid"), self._mark_paid),
            (t("finance.payment.action.generate"), self._generate_recurring),
        ]
        host._grid_form_buttons(coluna, acoes, 0, padx=0)
        # Recibo fora do ``_grid_form_buttons``: o botão precisa existir aqui para
        # ser o ``busy_widget`` da geração do PDF.
        self.export_button = secondary_button(coluna, t("finance.payment.action.export_receipt"), self._export_receipt)
        self.export_button.grid(row=len(acoes), column=0, pady=(4, 0), sticky="ew")
        self.print_button = secondary_button(coluna, t("finance.payment.action.print_receipt"), self._print_receipt)
        self.print_button.grid(row=len(acoes) + 1, column=0, pady=(4, 0), sticky="ew")

    def _build_right(self, body: ctk.CTkFrame) -> None:
        host = self.host
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(2, weight=2)
        right.grid_rowconfigure(3, weight=1)

        resumo = host._make_panel(right)
        resumo.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.summary_labels: dict[str, ctk.CTkLabel] = {}
        for indice, (chave, rotulo) in enumerate(summary_items()):
            resumo.grid_columnconfigure(indice, weight=1)
            cartao = ctk.CTkFrame(resumo, fg_color=THEME_APP_BG, corner_radius=8)
            cartao.grid(row=0, column=indice, padx=8, pady=10, sticky="ew")
            valor = ctk.CTkLabel(cartao, text="", font=font_kpi_value())
            valor.pack(anchor="w", padx=12, pady=(10, 0))
            ctk.CTkLabel(cartao, text=rotulo, text_color=THEME_TEXT_SUB).pack(anchor="w", padx=12, pady=(0, 10))
            self.summary_labels[chave] = valor

        controls = WrapRow(right)
        controls.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.search_entry = controls.add(
            ctk.CTkEntry(controls.frame, placeholder_text=t("finance.filter.search")), width=240, grow=True
        )
        self.start_filter = controls.add(
            ctk.CTkEntry(controls.frame, placeholder_text=t("finance.filter.start"), width=120), width=120
        )
        self.end_filter = controls.add(
            ctk.CTkEntry(controls.frame, placeholder_text=t("finance.filter.end"), width=120), width=120
        )
        self.status_filter = controls.add(
            ctk.CTkOptionMenu(
                controls.frame,
                values=[t("finance.filter.all_statuses"), *PAYMENT_STATUS_VALUES],
                width=140,
                command=lambda _v: self.reload_payments(),
            ),
            width=140,
        )
        controls.add(
            secondary_button(controls.frame, t("finance.action.filter"), self.reload_payments, width=100), width=100
        )
        controls.bind_to(host.content)

        self.payments_tree = make_tree(host, right, 2, payment_columns(), pady=(0, 12))
        perigo = THEME_DANGER[0] if ctk.get_appearance_mode() == "Light" else THEME_DANGER[1]
        self.payments_tree.tag_configure(LATE, foreground=perigo)
        self.plans_tree = make_tree(host, right, 3, plan_columns())

        self.plans_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_plan_select())
        self.payments_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_payment_select())
        for filtro in (self.search_entry, self.start_filter, self.end_filter):
            filtro.bind("<KeyRelease>", debounce(filtro, self.reload_payments))

    # ---- Leitura ---------------------------------------------------------- #

    def status_filter_value(self) -> str | None:
        return PAYMENT_STATUS_VALUES.get(self.status_filter.get())

    def reload_member_options(self, selected: int | None = None) -> None:
        self.state.members = {
            f"{membro['id']} - {self.host._member_display_name(membro)}": int(membro["id"])
            for membro in self.controller.members()
        }
        valores = list(self.state.members) or [t("finance.option.no_members")]
        self.member_option.configure(values=valores)
        escolhido = next((rotulo for rotulo, mid in self.state.members.items() if mid == selected), valores[0])
        self.member_option.set(escolhido)

    def reload_plan_options(self, selected: int | None = None) -> None:
        valores = self.plans.load(self.controller.active_plans(), plan_option_label)
        self.plan_option.configure(values=valores)
        self.plan_option.set(self.plans.label_for(selected))

    def reload_summary(self) -> None:
        try:
            resumo = self.controller.summary(self.start_filter.get(), self.end_filter.get())
        except Exception as exc:
            self.host._show_error(exc)
            return
        for chave, texto in summary_texts(resumo).items():
            self.summary_labels[chave].configure(text=texto)

    def reload_plans(self) -> None:
        self.plans_tree.delete(*self.plans_tree.get_children())
        for valores in self.controller.plan_rows():
            self.plans_tree.insert("", "end", values=valores)

    def reload_payments(self) -> None:
        self.payments_tree.delete(*self.payments_tree.get_children())
        try:
            linhas = self.controller.payment_rows(
                self.search_entry.get(), self.start_filter.get(), self.end_filter.get(), self.status_filter_value()
            )
        except Exception as exc:  # data de filtro inválida: o serviço recusa e a tela avisa
            self.host._show_error(exc)
            return
        for valores, marcas in linhas:
            self.payments_tree.insert("", "end", values=valores, tags=marcas)
        self.reload_summary()

    # ---- Formulários ------------------------------------------------------ #

    def current_plan_form(self) -> PlanForm:
        return PlanForm(
            name=self.plan_entries["name"].get(),
            amount=self.plan_entries["amount"].get(),
            notes=self.plan_entries["notes"].get(),
            billing_cycle=BILLING_CYCLE_VALUES[self.cycle_option.get()],
            active=bool(self.active_check.get()),
        )

    def current_payment_form(self) -> PaymentForm:
        self.host._refuse_invalid_dates(self.payment_entries)
        return PaymentForm(
            texts={chave: entrada.get() for chave, entrada in self.payment_entries.items()},
            member_id=self.state.members.get(self.member_option.get()),
            plan_id=self.plans.id_for(self.plan_option.get()),
            status=PAYMENT_STATUS_VALUES[self.payment_status_option.get()],
        )

    def clear_plan_form(self) -> None:
        self.state.plan_id = None
        fill_entries(self.plan_entries, {})
        self.cycle_option.set(BILLING_CYCLES[DEFAULT_CYCLE])
        self.active_check.select()

    def clear_payment_form(self) -> None:
        self.state.payment_id = None
        fill_entries(self.payment_entries, {})
        self.payment_status_option.set(PAYMENT_STATUSES[DEFAULT_PAYMENT_STATUS])
        if self.state.members:
            self.member_option.set(next(iter(self.state.members)))
        self.plan_option.set(t("finance.option.no_plan"))

    def _on_plan_select(self) -> None:
        plan_id = selected_id(self.plans_tree)
        plano = self.controller.plan(plan_id) if plan_id else None
        if not plano:
            return
        self.state.plan_id = int(plano["id"])
        fill_entries(self.plan_entries, form_texts(plano, plan_fields()))
        self.cycle_option.set(BILLING_CYCLES.get(str(plano.get("billing_cycle")), BILLING_CYCLES[DEFAULT_CYCLE]))
        if plano.get("active"):
            self.active_check.select()
        else:
            self.active_check.deselect()

    def _on_payment_select(self) -> None:
        payment_id = selected_id(self.payments_tree)
        lancamento = self.controller.payment(payment_id) if payment_id else None
        if not lancamento:
            return
        self.state.payment_id = int(lancamento["id"])
        self.reload_member_options(int(lancamento["member_id"]))
        self.reload_plan_options(lancamento.get("plan_id"))
        fill_entries(self.payment_entries, form_texts(lancamento, payment_fields()))
        self.payment_status_option.set(
            PAYMENT_STATUSES.get(str(lancamento.get("status")), PAYMENT_STATUSES[DEFAULT_PAYMENT_STATUS])
        )

    # ---- Ações ------------------------------------------------------------ #

    def _attempt(self, acao: Callable[[], Any]) -> Any:
        """Roda ``acao``; erro vira o diálogo de erro e devolve ``None``."""
        try:
            return acao()
        except Exception as exc:
            self.host._show_error(exc)
            return None

    def _save_plan(self) -> None:
        plan_id = self._attempt(lambda: self.controller.save_plan(self.current_plan_form(), self.state.plan_id))
        if plan_id:
            self._after_plan_change(plan_id)

    def _toggle_plan(self) -> None:
        plan_id = self._attempt(lambda: self.controller.toggle_plan(self.state.plan_id))
        if plan_id:
            self._after_plan_change(plan_id)

    def _after_plan_change(self, plan_id: int) -> None:
        self.reload_plans()
        self.reload_plan_options()
        select_row(self.plans_tree, plan_id, self._on_plan_select)

    def _after_payment_change(self, payment_id: int | None) -> None:
        self.reload_payments()
        self.reload_plans()
        if payment_id:
            select_row(self.payments_tree, payment_id, self._on_payment_select)

    def _save_payment(self) -> None:
        payment_id = self._attempt(
            lambda: self.controller.save_payment(self.current_payment_form(), self.state.payment_id)
        )
        if payment_id:
            self._after_payment_change(payment_id)

    def _mark_paid(self) -> None:
        def marcar() -> int:
            self.controller.require_payment(self.state.payment_id)
            self.host._refuse_invalid_dates(self.payment_entries["payment_date"])
            return self.controller.mark_paid(
                self.state.payment_id,
                self.payment_entries["payment_date"].get(),
                self.payment_entries["method"].get(),
            )

        payment_id = self._attempt(marcar)
        if payment_id:
            self._after_payment_change(payment_id)

    def _generate_recurring(self) -> None:
        def preparar() -> int:
            plan_id = self.controller.recurring_plan(self.plans.id_for(self.plan_option.get()), self.state.plan_id)
            self.host._refuse_invalid_dates(self.payment_entries["due_date"])
            return plan_id

        plan_id = self._attempt(preparar)
        if not plan_id:
            return
        if not self.host._confirm_action(t("finance.recurring.title"), t("finance.recurring.confirm")):
            return
        resultado = self._attempt(
            lambda: self.controller.generate_recurring(
                plan_id,
                self.payment_entries["reference_period"].get(),
                self.payment_entries["due_date"].get(),
            )
        )
        if resultado is None:
            return
        ids = resultado.get("payment_ids") or []
        self._after_payment_change(int(ids[0]) if ids else None)
        self.host._show_info(recurring_message(resultado))

    def _export_receipt(self) -> None:
        payment_id = self._attempt(lambda: self.controller.require_payment(self.state.payment_id))
        if not payment_id:
            return
        caminho = filedialog.asksaveasfilename(
            title=t("finance.receipt.export_title"),
            initialdir=str(self.host._default_export_dir()),
            initialfile=receipt_file_name(payment_id),
            defaultextension=".pdf",
            filetypes=[
                ("PDF", "*.pdf"),
                ("Excel", "*.xlsx"),
                ("CSV", "*.csv"),
                (t("finance.receipt.all_files"), "*.*"),
            ],
        )
        if not caminho:
            return
        self.host._run_background(
            lambda: self.controller.export_receipt(payment_id, Path(caminho)),
            lambda resultado: self.host._show_info(t("finance.receipt.exported", path=resultado)),
            t("finance.receipt.exporting"),
            busy_widget=self.export_button,
        )

    def _print_receipt(self) -> None:
        payment_id = self._attempt(lambda: self.controller.require_payment(self.state.payment_id))
        if not payment_id:
            return
        descritor, nome = tempfile.mkstemp(suffix=".pdf")
        os.close(descritor)
        caminho = Path(nome)
        self.host._run_background(
            lambda: self.controller.export_receipt(payment_id, caminho),
            lambda _resultado: self.host._print_document(caminho),
            t("finance.receipt.preparing_print"),
            busy_widget=self.print_button,
        )
