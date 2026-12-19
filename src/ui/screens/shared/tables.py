"""Tabela em painel, seleção por id e preenchimento de campos (B-6).

Os mesmos cinco gestos apareciam em toda tela administrativa, cada cópia com
uma variação pequena; aqui ficam uma vez.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import customtkinter as ctk

from ...components import FormStack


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


def select_row(
    tree: Any, item_id: int, on_select: Callable[[], None], on_missing: Callable[[], None]
) -> None:
    """Seleciona a linha cujo primeiro valor é ``item_id`` e repete o efeito do clique.

    ``on_missing`` é obrigatório: o que acabou de ser salvo pode ter saído do
    filtro da tabela, e um formulário preso nele com os dados de antes desfaz o
    que foi salvo no próximo "Salvar". Cada tela diz o que fazer (limpar o
    formulário, na maioria).
    """
    for item in tree.get_children():
        valores = tree.item(item, "values")
        if valores and int(valores[0]) == item_id:
            tree.selection_set(item)
            tree.see(item)
            on_select()
            return
    on_missing()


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
