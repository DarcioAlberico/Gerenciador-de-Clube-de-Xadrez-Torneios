"""Exercícios e listas — a tela (B-6): monta widgets e faz a ponte com o controlador.

Antes: um método de 585 linhas em ``admin_exercises_inventory.py``. A faixa de
campos da lista continua em ``WrapRow`` (é ela que mantém a tela abaixo de
1.272px, B-8); o que saiu daqui foi a regra — filtros, linhas, formulários.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

from src.services.constants import EXERCISE_DIFFICULTIES, TRAINING_LIST_STATUSES

from ...components import FormStack, WrapRow, debounce, primary_button, secondary_button
from ...i18n import t
from ...support import CLUB_KIND_LABELS, EXERCISE_DIFFICULTY_VALUES, TRAINING_LIST_STATUS_VALUES
from ..shared.options import OptionMenuState, club_label, id_name_label
from ..shared.record_form import SaveLabel
from ..shared.tables import fill_entries, make_tree, select_row, selected_id
from .controller import ExercisesController
from .state import (
    DEFAULT_CLUB_ID,
    DEFAULT_DIFFICULTY,
    DEFAULT_LIST_STATUS,
    ExerciseForm,
    ExercisesState,
    TrainingListForm,
    active_label,
    active_labels,
    difficulty_filter_key,
    difficulty_filter_values,
    exercise_columns,
    exercise_fields,
    is_active,
    item_columns,
    list_columns,
    scope_filter_values,
    scope_is_active_only,
)

FIELD_WIDTH = 260


def _clubs_menu() -> OptionMenuState:
    return OptionMenuState(fallback=(t("exercises.club.default"), DEFAULT_CLUB_ID))


class ExercisesMixin:
    def show_exercises(self) -> None:
        self._exercises_view = ExercisesView(self)
        self._exercises_view.build()


class ExercisesView:
    def __init__(self, host: Any) -> None:
        self.host = host
        self.state = ExercisesState()
        self.controller = ExercisesController(host.db, host.exercise_service)
        self.exercise_clubs = _clubs_menu()
        self.exercise_levels = OptionMenuState(none_label=t("exercises.option.no_level"))
        self.list_clubs = _clubs_menu()
        self.list_classes = OptionMenuState(none_label=t("exercises.option.no_class"))
        self.list_levels = OptionMenuState(none_label=t("exercises.option.no_level"))

    # ---- Montagem --------------------------------------------------------- #

    def build(self) -> None:
        host = self.host
        host._clear_content()
        host._page_title(t("exercises.title"), t("exercises.subtitle"))
        body = ctk.CTkFrame(host.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self._build_form(body)
        self._build_right(body)
        self.clear_exercise_form()
        self.clear_list_form()
        self.refresh_all()

    def _build_form(self, body: ctk.CTkFrame) -> None:
        host = self.host
        form = host._make_scrollable_panel(body)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 16))
        pilha = FormStack(form)
        self.entries: dict[str, Any] = {}
        for chave, rotulo in exercise_fields():
            self.entries[chave] = pilha.text(rotulo, width=FIELD_WIDTH)
        self.difficulty_option = pilha.select(
            t("exercises.field.difficulty"), list(EXERCISE_DIFFICULTY_VALUES), width=FIELD_WIDTH
        )
        self.active_option = pilha.select(t("exercises.field.status"), list(active_labels()), width=FIELD_WIDTH)
        self.club_option = pilha.select(t("exercises.field.club"), [""], width=FIELD_WIDTH)
        self.level_option = pilha.select(
            t("exercises.field.level"), [t("exercises.option.no_level")], width=FIELD_WIDTH
        )
        pilha.submit(self._save_exercise)
        acoes = [
            (t("exercises.action.new"), self.clear_exercise_form),
            (t("exercises.action.save"), self._save_exercise),
            (t("exercises.action.toggle"), self._toggle_exercise),
        ]
        _novo, salvar, _alternar = host._grid_form_buttons(form, acoes, pilha.row)
        self.save_label = SaveLabel(salvar, t("exercises.action.save"))

    def _build_right(self, body: ctk.CTkFrame) -> None:
        host = self.host
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=2)
        right.grid_rowconfigure(3, weight=1)
        right.grid_rowconfigure(5, weight=1)

        controls = WrapRow(right)
        controls.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.search_entry = controls.add(
            ctk.CTkEntry(controls.frame, placeholder_text=t("exercises.filter.search")), width=240, grow=True
        )
        self.difficulty_filter = controls.add(
            ctk.CTkOptionMenu(
                controls.frame, values=difficulty_filter_values(), width=145, command=lambda _v: self.refresh_all()
            ),
            width=145,
        )
        self.scope_filter = controls.add(
            ctk.CTkOptionMenu(
                controls.frame, values=scope_filter_values(), width=105, command=lambda _v: self.refresh_all()
            ),
            width=105,
        )
        controls.add(
            secondary_button(controls.frame, t("exercises.action.filter"), self.refresh_all, width=100), width=100
        )
        controls.bind_to(host.content)

        self.exercises_tree = make_tree(host, right, 1, exercise_columns(), pady=(0, 10))
        self._build_list_form(right)
        self.lists_tree = make_tree(host, right, 3, list_columns(), pady=(0, 10))

        acoes = WrapRow(right)
        acoes.grid(row=4, column=0, sticky="ew", pady=(0, 8))
        acoes.add(
            secondary_button(acoes.frame, t("exercises.item.action.add"), self._add_selected, width=240), width=240
        )
        acoes.add(
            secondary_button(acoes.frame, t("exercises.item.action.remove"), self._remove_selected, width=150),
            width=150,
        )
        acoes.bind_to(host.content)
        self.items_tree = make_tree(host, right, 5, item_columns())

        self.exercises_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_exercise_select())
        self.lists_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_list_select())
        self.search_entry.bind("<KeyRelease>", debounce(self.search_entry, self.refresh_all))

    def _build_list_form(self, right: ctk.CTkFrame) -> None:
        host = self.host
        painel = host._make_panel(right)
        painel.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        painel.grid_columnconfigure(0, weight=1)
        # Seis campos numa linha rígida seguravam a tela em 1.272px (B-8): quebram.
        campos = WrapRow(painel)
        campos.grid(row=0, column=0, padx=12, pady=(10, 4), sticky="ew")
        self.list_name_entry = campos.add(
            ctk.CTkEntry(campos.frame, placeholder_text=t("exercises.list.field.name")), width=200, grow=True
        )
        self.list_date_entry = campos.add(host._make_date_entry(campos.frame, width=12), width=120)
        self.list_status_option = campos.add(
            ctk.CTkOptionMenu(campos.frame, values=list(TRAINING_LIST_STATUS_VALUES), width=130), width=130
        )
        self.list_club_option = campos.add(
            ctk.CTkOptionMenu(
                campos.frame, values=[""], width=180, command=lambda _v: self.reload_list_classes()
            ),
            width=180,
        )
        self.list_class_option = campos.add(
            ctk.CTkOptionMenu(campos.frame, values=[t("exercises.option.no_class")], width=150), width=150
        )
        self.list_level_option = campos.add(
            ctk.CTkOptionMenu(campos.frame, values=[t("exercises.option.no_level")], width=150), width=150
        )
        campos.bind_to(host.content)
        # Os botões ficam ao lado da descrição, fora da faixa: nela o de salvar,
        # largo por causa de "Salvar alterações de ...", alargava a coluna de
        # todos os campos, cada um ia para uma linha e as tabelas sumiam.
        rodape = ctk.CTkFrame(painel, fg_color="transparent")
        rodape.grid(row=1, column=0, padx=12, pady=(4, 10), sticky="ew")
        rodape.grid_columnconfigure(0, weight=1)
        self.list_description_entry = ctk.CTkEntry(rodape, placeholder_text=t("exercises.list.field.description"))
        self.list_description_entry.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        secondary_button(rodape, t("exercises.list.action.new"), self.clear_list_form, width=70).grid(
            row=0, column=1, padx=(0, 4)
        )
        salvar = primary_button(rodape, t("exercises.list.action.save"), self._save_list, width=250)
        salvar.grid(row=0, column=2)
        self.list_save_label = SaveLabel(salvar, t("exercises.list.action.save"))

    # ---- Menus ------------------------------------------------------------ #

    def _fill_clubs(self, menu: Any, state: OptionMenuState, selected: Any) -> None:
        state.fill(
            menu, self.controller.clubs(), lambda c: club_label(c, CLUB_KIND_LABELS), selected, self.controller.club
        )

    def _fill_levels(self, menu: Any, state: OptionMenuState, selected: Any) -> None:
        state.fill(menu, self.controller.levels(), id_name_label, selected, self.controller.level)

    def reload_exercise_menus(self, club_id: Any = None, level_id: Any = None) -> None:
        self._fill_clubs(self.club_option, self.exercise_clubs, club_id)
        self._fill_levels(self.level_option, self.exercise_levels, level_id)

    def reload_list_menus(self, club_id: Any = None, class_id: Any = None, level_id: Any = None) -> None:
        self._fill_clubs(self.list_club_option, self.list_clubs, club_id)
        self.reload_list_classes(class_id)
        self._fill_levels(self.list_level_option, self.list_levels, level_id)

    def reload_list_classes(self, selected: Any = None) -> None:
        clube = self.list_clubs.id_for(self.list_club_option.get())
        self.list_classes.fill(
            self.list_class_option, self.controller.classes(clube), id_name_label, selected, self.controller.class_info
        )

    # ---- Ponte com o estado ----------------------------------------------- #

    def current_exercise_form(self) -> ExerciseForm:
        return ExerciseForm(
            texts={chave: entrada.get() for chave, entrada in self.entries.items()},
            difficulty=EXERCISE_DIFFICULTY_VALUES[self.difficulty_option.get()],
            active=is_active(self.active_option.get()),
            club_id=self.exercise_clubs.id_for(self.club_option.get()),
            learning_level_id=self.exercise_levels.id_for(self.level_option.get()),
        )

    def current_list_form(self) -> TrainingListForm:
        self.host._refuse_invalid_dates(self.list_date_entry)
        return TrainingListForm(
            name=self.list_name_entry.get(),
            description=self.list_description_entry.get(),
            target_date=self.list_date_entry.get(),
            status=TRAINING_LIST_STATUS_VALUES[self.list_status_option.get()],
            club_id=self.list_clubs.id_for(self.list_club_option.get()),
            class_id=self.list_classes.id_for(self.list_class_option.get()),
            learning_level_id=self.list_levels.id_for(self.list_level_option.get()),
        )

    def clear_exercise_form(self) -> None:
        self.state.exercise_id = None
        self.save_label.show(None)
        fill_entries(self.entries, {})
        self.difficulty_option.set(EXERCISE_DIFFICULTIES[DEFAULT_DIFFICULTY])
        self.active_option.set(active_label(True))
        self.reload_exercise_menus()

    def clear_list_form(self) -> None:
        self.state.list_id = None
        self.list_save_label.show(None)
        for entrada in (self.list_name_entry, self.list_date_entry, self.list_description_entry):
            entrada.delete(0, "end")
        self.list_status_option.set(TRAINING_LIST_STATUSES[DEFAULT_LIST_STATUS])
        self.reload_list_menus()
        self.items_tree.delete(*self.items_tree.get_children())

    def _fill_tree(self, tree: Any, rows: list[tuple[Any, ...]]) -> None:
        tree.delete(*tree.get_children())
        for valores in rows:
            tree.insert("", "end", values=valores)

    def reload_exercises(self) -> None:
        self._fill_tree(
            self.exercises_tree,
            self.controller.exercise_rows(
                self.search_entry.get(),
                difficulty_filter_key(self.difficulty_filter.get()),
                scope_is_active_only(self.scope_filter.get()),
            ),
        )

    def reload_lists(self) -> None:
        self._fill_tree(self.lists_tree, self.controller.list_rows(self.search_entry.get()))

    def reload_items(self) -> None:
        self._fill_tree(self.items_tree, self.controller.item_rows(self.state.list_id))

    def refresh_all(self) -> None:
        self.reload_exercises()
        self.reload_lists()
        self.reload_items()

    # ---- Seleção ---------------------------------------------------------- #

    def _on_exercise_select(self) -> None:
        exercise_id = selected_id(self.exercises_tree)
        exercicio = self.controller.exercise(exercise_id) if exercise_id else None
        if exercicio:
            self._show_exercise(exercicio)

    def _show_exercise(self, exercicio: dict[str, Any]) -> None:
        self.state.exercise_id = int(exercicio["id"])
        self.save_label.show(str(exercicio.get("title") or ""))
        fill_entries(self.entries, {chave: str(exercicio.get(chave) or "") for chave, _ in exercise_fields()})
        self.difficulty_option.set(
            EXERCISE_DIFFICULTIES.get(str(exercicio.get("difficulty")), EXERCISE_DIFFICULTIES[DEFAULT_DIFFICULTY])
        )
        self.active_option.set(active_label(exercicio.get("active")))
        self.reload_exercise_menus(int(exercicio.get("club_id") or DEFAULT_CLUB_ID), exercicio.get("learning_level_id"))

    def _on_list_select(self) -> None:
        list_id = selected_id(self.lists_tree)
        lista = self.controller.training_list(list_id) if list_id else None
        if not lista:
            return
        self.state.list_id = int(lista["id"])
        self.list_save_label.show(str(lista.get("name") or ""))
        for entrada, chave in (
            (self.list_name_entry, "name"),
            (self.list_date_entry, "target_date"),
            (self.list_description_entry, "description"),
        ):
            entrada.delete(0, "end")
            if lista.get(chave):
                entrada.insert(0, str(lista[chave]))
        self.list_status_option.set(
            TRAINING_LIST_STATUSES.get(str(lista.get("status")), TRAINING_LIST_STATUSES[DEFAULT_LIST_STATUS])
        )
        self.reload_list_menus(
            int(lista.get("club_id") or DEFAULT_CLUB_ID), lista.get("class_id"), lista.get("learning_level_id")
        )
        self.reload_items()

    # ---- Ações ------------------------------------------------------------ #

    def _attempt(self, acao: Any) -> Any:
        try:
            return acao()
        except Exception as exc:
            self.host._show_error(exc)
            return None

    def _save_exercise(self) -> None:
        exercise_id = self._attempt(
            lambda: self.controller.save_exercise(self.current_exercise_form(), self.state.exercise_id)
        )
        if exercise_id:
            self.refresh_all()
            select_row(self.exercises_tree, exercise_id, self._on_exercise_select, self.clear_exercise_form)

    def _toggle_exercise(self) -> None:
        exercise_id = self._attempt(lambda: self.controller.toggle_exercise(self.state.exercise_id))
        if not exercise_id:
            return
        self.reload_exercises()
        # Inativado some da tabela (filtro "Ativos") e o formulário ficava dizendo
        # "Ativo": salvar de novo reativava calado. O formulário relê do banco, e
        # fica no exercício para o mesmo botão desfazer um clique errado.
        select_row(
            self.exercises_tree, exercise_id, self._on_exercise_select,
            lambda: self._show_exercise(self.controller.exercise(exercise_id)),
        )

    def _save_list(self) -> None:
        list_id = self._attempt(lambda: self.controller.save_list(self.current_list_form(), self.state.list_id))
        if list_id:
            self.reload_lists()
            select_row(self.lists_tree, list_id, self._on_list_select, self.clear_list_form)

    def _after_items_change(self, list_id: int) -> None:
        self.refresh_all()
        # Aqui a busca costuma estar no nome do EXERCÍCIO a acrescentar: a lista
        # sai da tabela, mas continua sendo a que se está montando.
        select_row(self.lists_tree, list_id, self._on_list_select, self.reload_items)

    def _add_selected(self) -> None:
        list_id = self._attempt(
            lambda: self.controller.add_to_list(self.state.list_id, selected_id(self.exercises_tree))
        )
        if list_id:
            self._after_items_change(list_id)

    def _remove_selected(self) -> None:
        def remover() -> int:
            selecionado = self.items_tree.selection()
            exercise_id = int(self.items_tree.item(selecionado[0], "values")[1]) if selecionado else None
            return self.controller.remove_from_list(self.state.list_id, exercise_id)

        list_id = self._attempt(remover)
        if list_id:
            self._after_items_change(list_id)
