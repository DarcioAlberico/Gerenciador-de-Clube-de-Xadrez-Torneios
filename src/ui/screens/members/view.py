"""Membros — a tela (B-6): formulário com abas, filtros, lista e histórico.

Antes: um método de 1.015 linhas em ``club_members_ui.py``. Agora a regra
(filtros, linhas, mensagens) é ``state``, a conversa com os serviços é o
``MembersController``, as abas laterais são [`tabs.py`](tabs.py) e os arquivos
(importar/exportar) são [`files.py`](files.py).

O filtro "Turma" agora acompanha o filtro "Clube": antes listava as turmas de
todos os clubes mesmo com um clube escolhido.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

from src.services.rating.history import rating_history_lines

from ...components import FormStack, debounce, secondary_button, while_alive
from ...i18n import t
from ...support import (
    CLUB_KIND_LABELS,
    FIDE_CATEGORIES,
    MEMBER_STATUS_LABELS,
    MEMBER_STATUS_VALUES,
    MEMBER_TYPE_LABELS,
    MEMBER_TYPE_VALUES,
    SIZE_PAGE_SUBTITLE,
    THEME_DANGER,
)
from ..shared.options import OptionMenuState, club_label, id_name_label
from ..shared.tables import button_column, select_row, selected_id
from .controller import MembersController
from .files import MemberFiles
from .state import (
    CATEGORY_FIELD,
    DATE_FIELDS,
    DEFAULT_CLUB_ID,
    DEFAULT_STATUS,
    DEFAULT_TYPE,
    SEX_FIELD,
    SEX_VALUES,
    MemberFilters,
    MemberForm,
    MembersState,
    financial_alert,
    form_texts,
    history_columns,
    history_detail_lines,
    member_columns,
    member_fields,
    member_row,
)
from .tabs import ContactTab, DepartureTab, IntegrationTab, LoansTab, PresenceTab, TitlesTab

FIELD_WIDTH = 250


class MembersMixin:
    def show_members(self, initial_class_id: int | None = None) -> None:
        self._members_view = MembersView(self, initial_class_id)
        self._members_view.build()


class MembersView:
    def __init__(self, host: Any, initial_class_id: int | None = None) -> None:
        self.host = host
        self.initial_class_id = initial_class_id
        self.state = MembersState()
        self.controller = MembersController(host)
        self.entries: dict[str, Any] = {}
        self.clubs = OptionMenuState(fallback=(t("members.club.default"), DEFAULT_CLUB_ID))
        self.classes = OptionMenuState(none_label=t("members.option.no_class"))
        self.levels = OptionMenuState(none_label=t("members.option.no_level"))
        self.club_filter_menu = OptionMenuState(none_label=t("members.filter.all_clubs"))
        self.class_filter_menu = OptionMenuState(none_label=t("members.filter.all_classes"))
        self.level_filter_menu = OptionMenuState(none_label=t("members.filter.all_levels"))
        self.files = MemberFiles(host, self.controller, on_imported=self._after_import)
        argumentos = (host, self.controller, lambda: self.state.member_id)
        self.tabs = [
            PresenceTab(*argumentos),
            TitlesTab(*argumentos),
            DepartureTab(*argumentos, on_done=self._after_departure),
            LoansTab(*argumentos),
            IntegrationTab(*argumentos, entries=self.entries),
            ContactTab(*argumentos, entries=self.entries),
        ]

    # ---- Montagem --------------------------------------------------------- #

    def build(self) -> None:
        host = self.host
        host._clear_content()
        host._page_title(t("members.title"), t("members.subtitle"))
        body = ctk.CTkFrame(host.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        abas = ctk.CTkTabview(body, width=320)
        abas.grid(row=0, column=0, sticky="ns", padx=(0, 16))
        dados = abas.add(t("members.tab.personal"))
        paginas = [
            abas.add(t("members.tab.presence")),
            abas.add(t("members.tab.titles")),
            abas.add(t("members.tab.departure")),
            abas.add(t("members.tab.loans")),
            abas.add(t("members.tab.integration")),
            abas.add(t("members.tab.contact")),
        ]
        self._build_form(dados)
        for aba, pagina in zip(self.tabs, paginas, strict=True):
            aba.build(pagina)
        self._build_list(body)

        self.clear_form()
        self.type_filter.set(t("members.filter.all_types"))
        self.status_filter.set(t("members.filter.all_statuses"))
        self.reload_categories()
        self.reload_level_filter()
        self._initialize_filters()

    def _build_form(self, parent: Any) -> None:
        host = self.host
        form = host._make_scrollable_panel(parent)
        form.pack(fill="both", expand=True)
        pilha = FormStack(form)
        self.alert_label = pilha.widget(
            ctk.CTkLabel(
                form, text="", text_color=THEME_DANGER, font=ctk.CTkFont(size=SIZE_PAGE_SUBTITLE, weight="bold")
            )
        )
        self.alert_label.grid_remove()  # aparece só com atraso
        for chave, rotulo in member_fields():
            if chave in DATE_FIELDS:
                # Cadastro importado da lista da FIDE traz só o ano (RGS-33).
                self.entries[chave] = pilha.field(
                    rotulo, lambda box: host._make_date_entry(box, width=30, permite_ano=True)
                )
            elif chave == CATEGORY_FIELD:
                self.entries[chave] = pilha.select(rotulo, list(FIDE_CATEGORIES), width=FIELD_WIDTH)
            elif chave == SEX_FIELD:
                # RG2-47: vai junto na inscrição — sem ele a categoria Feminino sai vazia.
                self.entries[chave] = pilha.select(rotulo, list(SEX_VALUES), width=FIELD_WIDTH)
            else:
                self.entries[chave] = pilha.text(rotulo, width=FIELD_WIDTH)
        self.type_option = pilha.select(t("members.field.type"), list(MEMBER_TYPE_VALUES), width=FIELD_WIDTH)
        self.status_option = pilha.select(t("members.field.status"), list(MEMBER_STATUS_VALUES), width=FIELD_WIDTH)
        self.club_option = pilha.select(
            t("members.field.club"), [""], width=FIELD_WIDTH, command=lambda _v: self.reload_classes()
        )
        self.class_option = pilha.select(
            t("members.field.class"), [t("members.option.no_class")], width=FIELD_WIDTH
        )
        self.level_option = pilha.select(
            t("members.field.level"), [t("members.option.no_level")], width=FIELD_WIDTH
        )

        coluna = button_column(form, pilha)
        acoes = [
            (t("members.action.add"), self._add),
            (t("members.action.update"), self._update),
            (t("members.action.toggle"), self._toggle),
            (t("members.action.rating_history"), self._rating_history),
            (t("members.action.clear"), self.clear_form),
        ]
        host._grid_form_buttons(coluna, acoes, 0, padx=0)
        # Arquivos fora do ``_grid_form_buttons``: cada botão é o ``busy_widget`` do seu trabalho.
        arquivos = [
            ("evolution", t("members.action.export_evolution"), lambda: self.files.export_evolution(self._member())),
            ("template", t("members.action.template"), self.files.export_template),
            ("import", t("members.action.import"), self.files.import_members),
        ]
        for deslocamento, (chave, rotulo, comando) in enumerate(arquivos, start=len(acoes)):
            botao = secondary_button(coluna, rotulo, comando)
            botao.grid(row=deslocamento, column=0, pady=(4, 0), sticky="ew")
            self.files.buttons[chave] = botao

    def _build_list(self, body: ctk.CTkFrame) -> None:
        host = self.host
        painel = host._make_panel(body)
        painel.grid(row=0, column=1, sticky="nsew")
        painel.grid_columnconfigure(0, weight=1)
        painel.grid_rowconfigure(1, weight=2)
        painel.grid_rowconfigure(3, weight=1)

        filtros = ctk.CTkFrame(painel, fg_color="transparent")
        filtros.grid(row=0, column=0, padx=12, pady=12, sticky="ew")
        filtros.grid_columnconfigure(0, weight=1)
        filtros.grid_columnconfigure(1, weight=1)
        self.search_entry = ctk.CTkEntry(filtros, placeholder_text=t("members.filter.search"))
        self.search_entry.grid(row=0, column=0, columnspan=2, pady=(0, 8), sticky="ew")
        recarregar = lambda _v=None: self.reload_members()  # noqa: E731
        self.type_filter = ctk.CTkOptionMenu(
            filtros, values=[t("members.filter.all_types"), *MEMBER_TYPE_VALUES], width=150, command=recarregar
        )
        self.type_filter.grid(row=1, column=0, padx=(0, 4), pady=(0, 8), sticky="ew")
        self.status_filter = ctk.CTkOptionMenu(
            filtros, values=[t("members.filter.all_statuses"), *MEMBER_STATUS_VALUES], width=150, command=recarregar
        )
        self.status_filter.grid(row=1, column=1, padx=(4, 0), pady=(0, 8), sticky="ew")
        self.category_filter = ctk.CTkOptionMenu(
            filtros, values=[t("members.filter.all_categories")], width=170, command=recarregar
        )
        self.category_filter.grid(row=2, column=0, padx=(0, 4), pady=(0, 8), sticky="ew")
        self.club_filter = ctk.CTkOptionMenu(
            filtros, values=[t("members.filter.all_clubs")], width=180, command=lambda _v: self._on_club_filter()
        )
        self.club_filter.grid(row=2, column=1, padx=(4, 0), pady=(0, 8), sticky="ew")
        self.class_filter = ctk.CTkOptionMenu(
            filtros, values=[t("members.filter.all_classes")], width=170, command=recarregar
        )
        self.class_filter.grid(row=3, column=0, columnspan=2, sticky="ew")
        self.level_filter = ctk.CTkOptionMenu(
            filtros, values=[t("members.filter.all_levels")], width=170, command=recarregar
        )
        self.level_filter.grid(row=4, column=0, columnspan=2, pady=(8, 0), sticky="ew")

        self.tree = self._tree(painel, 1, member_columns())
        cabecalho = ctk.CTkFrame(painel, fg_color="transparent")
        cabecalho.grid(row=2, column=0, padx=12, pady=(0, 8), sticky="ew")
        cabecalho.grid_columnconfigure(0, weight=1)
        host._section_title(cabecalho, t("members.history.section")).grid(row=0, column=0, sticky="w")
        self.history_tree = self._tree(painel, 3, history_columns())

        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._on_select())
        self.history_tree.bind("<Double-1>", lambda _e: self._show_history_details())
        self.search_entry.bind("<KeyRelease>", debounce(self.search_entry, self.reload_members))

    def _tree(self, painel: Any, row: int, columns: tuple[tuple[str, str, int], ...]) -> Any:
        holder = ctk.CTkFrame(painel, fg_color="transparent")
        holder.grid(row=row, column=0, padx=12, pady=(0, 12), sticky="nsew")
        holder.grid_columnconfigure(0, weight=1)
        holder.grid_rowconfigure(0, weight=1)
        return self.host._make_tree(
            holder,
            [code for code, _, _ in columns],
            {code: titulo for code, titulo, _ in columns},
            {code: largura for code, _, largura in columns},
        )

    # ---- Menus ------------------------------------------------------------ #

    @staticmethod
    def _keep(menu: Any, state: OptionMenuState, values: list[str]) -> None:
        """Recarrega um filtro mantendo a escolha atual se ela ainda existir."""
        atual = menu.get()
        menu.configure(values=values)
        menu.set(atual if atual in values else state.label_for(None))

    def reload_clubs(self, selected: Any = None, class_id: Any = None) -> None:
        clubes = self.controller.clubs()
        rotulo = lambda c: club_label(c, CLUB_KIND_LABELS)  # noqa: E731
        self.clubs.fill(self.club_option, clubes, rotulo, selected, self.controller.club)
        self.reload_classes(class_id)
        self._keep(self.club_filter, self.club_filter_menu, self.club_filter_menu.load(clubes, rotulo))
        self.reload_class_filter()

    def reload_classes(self, selected: Any = None) -> None:
        clube = self.clubs.id_for(self.club_option.get())
        turmas = self.controller.classes(clube) if clube else []
        self.classes.fill(self.class_option, turmas, id_name_label, selected, self.controller.class_info)

    def reload_levels(self, selected: Any = None) -> None:
        self.levels.fill(
            self.level_option, self.controller.levels(), id_name_label, selected, self.controller.level
        )

    def reload_class_filter(self, selected: int | None = None) -> None:
        clube = self.club_filter_menu.id_for(self.club_filter.get())
        turmas = self.controller.classes(clube)
        if selected is not None:
            self.class_filter_menu.fill(
                self.class_filter, turmas, id_name_label, selected, self.controller.class_info
            )
        else:
            self._keep(self.class_filter, self.class_filter_menu, self.class_filter_menu.load(turmas, id_name_label))

    def reload_level_filter(self) -> None:
        valores = self.level_filter_menu.load(self.controller.levels(), id_name_label)
        self._keep(self.level_filter, self.level_filter_menu, valores)

    def reload_categories(self) -> None:
        valores = [t("members.filter.all_categories"), *self.controller.categories()]
        atual = self.category_filter.get()
        self.category_filter.configure(values=valores)
        self.category_filter.set(atual if atual in valores else valores[0])

    def _on_club_filter(self) -> None:
        self.reload_class_filter()
        self.reload_members()

    def _initialize_filters(self) -> None:
        """Vindo de uma turma (tela do clube), abre filtrado nela."""
        turma = self.controller.class_info(self.initial_class_id) if self.initial_class_id else None
        if turma:
            self.club_filter.set(self.club_filter_menu.label_for(int(turma["club_id"])))
            self.reload_class_filter(selected=int(turma["id"]))
        else:
            self.reload_class_filter()
        self.reload_members()

    # ---- Lista ------------------------------------------------------------ #

    def current_filters(self) -> MemberFilters:
        categoria = self.category_filter.get()
        return MemberFilters(
            query=self.search_entry.get(),
            member_type=MEMBER_TYPE_VALUES.get(self.type_filter.get()),
            status=MEMBER_STATUS_VALUES.get(self.status_filter.get()),
            category=None if categoria == t("members.filter.all_categories") else categoria,
            club_id=self.club_filter_menu.id_for(self.club_filter.get()),
            class_id=self.class_filter_menu.id_for(self.class_filter.get()),
            learning_level_id=self.level_filter_menu.id_for(self.level_filter.get()),
        )

    def reload_members(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for membro in self.controller.members(self.current_filters()):
            self.tree.insert("", "end", values=member_row(membro, MEMBER_TYPE_LABELS, MEMBER_STATUS_LABELS))

    def reload_history(self) -> None:
        self.history_tree.delete(*self.history_tree.get_children())
        self.state.history_tournaments = {}
        try:
            linhas = self.controller.history(self.state.member_id)
        except Exception as exc:
            self.host._show_error(exc)
            return
        for torneio, valores in linhas:
            self.state.history_tournaments[self.history_tree.insert("", "end", values=valores)] = torneio

    # ---- Formulário ------------------------------------------------------- #

    def current_form(self) -> MemberForm:
        self.host._refuse_invalid_dates(self.entries)
        return MemberForm(
            texts={chave: entrada.get() for chave, entrada in self.entries.items()},
            member_type=MEMBER_TYPE_VALUES[self.type_option.get()],
            status=MEMBER_STATUS_VALUES[self.status_option.get()],
            club_id=self.clubs.id_for(self.club_option.get()),
            class_id=self.classes.id_for(self.class_option.get()),
            learning_level_id=self.levels.id_for(self.level_option.get()),
        )

    def _fill_entries(self, textos: dict[str, str]) -> None:
        for chave, entrada in self.entries.items():
            valor = textos.get(chave, "")
            if isinstance(entrada, ctk.CTkOptionMenu):
                entrada.set(valor)
            else:
                entrada.delete(0, "end")
                if valor:
                    entrada.insert(0, valor)

    def clear_form(self) -> None:
        self.state.select_member(None)
        self.alert_label.grid_remove()
        self._fill_entries({})
        self.type_option.set(MEMBER_TYPE_LABELS[DEFAULT_TYPE])
        self.status_option.set(MEMBER_STATUS_LABELS[DEFAULT_STATUS])
        self.reload_clubs()
        self.reload_levels()
        self.tree.selection_remove(*self.tree.selection())
        self.reload_history()
        for aba in self.tabs:
            aba.load(None)

    def _member(self) -> dict[str, Any] | None:
        return self.controller.member(self.state.member_id) if self.state.member_id else None

    def _on_select(self) -> None:
        member_id = selected_id(self.tree)
        membro = self.controller.member(member_id) if member_id else None
        if not membro:
            return
        self.state.select_member(int(membro["id"]))
        self._fill_entries(form_texts(membro))
        self.type_option.set(MEMBER_TYPE_LABELS.get(str(membro.get("member_type")), MEMBER_TYPE_LABELS[DEFAULT_TYPE]))
        self.status_option.set(
            MEMBER_STATUS_LABELS.get(str(membro.get("status")), MEMBER_STATUS_LABELS[DEFAULT_STATUS])
        )
        self._show_financial_alert(int(membro["id"]))
        self.reload_clubs(int(membro.get("club_id") or DEFAULT_CLUB_ID), membro.get("active_class_id"))
        self.reload_levels(membro.get("learning_level_id"))
        self.reload_history()
        for aba in self.tabs:
            aba.load(membro)

    def _show_financial_alert(self, member_id: int) -> None:
        try:
            texto = financial_alert(self.controller.financial_status(member_id))
        except Exception as exc:  # o alerta é aviso: falhar nele não pode travar a seleção
            self.host._show_error(exc)
            texto = ""
        if texto:
            self.alert_label.configure(text=texto)
            self.alert_label.grid()
        else:
            self.alert_label.grid_remove()

    def _show_history_details(self) -> None:
        selecionado = self.history_tree.selection()
        torneio = self.state.history_tournaments.get(selecionado[0]) if selecionado else None
        if not self.state.member_id or not torneio:
            return
        try:
            resultados = self.controller.tournament_results(self.state.member_id, torneio)
        except Exception as exc:
            self.host._show_error(exc)
            return
        if not resultados:
            self.host._show_warning(t("members.history.no_results"))
            return
        self.host._show_info("\n".join(history_detail_lines(resultados)))

    # ---- Ações ------------------------------------------------------------ #

    def _attempt(self, acao: Any) -> Any:
        try:
            return acao()
        except Exception as exc:
            self.host._show_error(exc)
            return None

    def _after_change(self) -> None:
        self.reload_categories()
        self.reload_members()

    def _add(self) -> None:
        if self._attempt(lambda: self.controller.create(self.current_form())):
            self.clear_form()
            self._after_change()

    def _update(self) -> None:
        member_id = self._attempt(lambda: self.controller.update(self.state.member_id, self.current_form()))
        if member_id:
            self._after_change()
            select_row(self.tree, member_id, self._on_select, self.clear_form)

    def _toggle(self) -> None:
        def alternar() -> bool:
            self.controller.toggle(self.state.member_id)
            return True

        if self._attempt(alternar):
            self.clear_form()
            self._after_change()

    def _rating_history(self) -> None:
        historico = self._attempt(lambda: self.controller.rating_history(self.state.member_id))
        if historico is None:
            return
        if not historico:
            self.host._show_warning(t("members.rating_history.empty"))
            return
        self.host._show_info("\n".join(rating_history_lines(historico)))

    def _after_departure(self) -> None:
        member_id = self.state.member_id
        self.reload_members()
        if member_id:
            select_row(self.tree, member_id, self._on_select, self.clear_form)

    def _after_import(self) -> None:
        while_alive(self.tree, self._reload_everything)()

    def _reload_everything(self) -> None:
        self.reload_categories()
        self.reload_level_filter()
        self.reload_class_filter()
        self.reload_members()
