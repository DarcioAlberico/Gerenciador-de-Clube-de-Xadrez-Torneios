"""O formulário depois de salvar: a regra é uma só, e mora aqui.

- **Criou** → o formulário fica limpo para o próximo. Reaberto, o segundo
  cadastro digitado por cima trocava o primeiro, sem aviso.
- **Editou** → continua no registro, relido do banco (`select_row`).

Quando o registro criado precisa ficar aberto — a chamada da aula, os
exercícios da lista, os empréstimos do item, as turmas da unidade —, a tela usa
``select_row`` direto e o botão de salvar diz o que vai alterar
(``SaveLabel``). O botão "Novo" da própria tela começa outro.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ...i18n import t
from .tables import select_row

# "Salvar alterações de " + isto cabe num botão de 260px na fonte padrão.
NAME_LIMIT = 18


def after_save(
    tree: Any,
    saved_id: int,
    *,
    editing: int | None,
    reopen: Callable[[], None],
    clear: Callable[[], None],
) -> None:
    """Fecha o ciclo do "Salvar". ``editing`` é o id que estava aberto ANTES de gravar."""
    if editing:
        select_row(tree, saved_id, reopen, clear)
        return
    clear()
    for item in tree.get_children():
        if int(tree.item(item, "values")[0]) == saved_id:
            tree.see(item)  # à vista, mas sem selecionar: selecionar abre
            return


def save_button_text(create_text: str, editing_name: str | None) -> str:
    """O texto do botão: criando, o de sempre; com registro aberto, o nome dele."""
    if editing_name is None:
        return create_text
    nome = " ".join(str(editing_name).split())
    if len(nome) > NAME_LIMIT:
        nome = nome[: NAME_LIMIT - 1].rstrip() + "…"
    return t("shared.form.save_changes_of", nome=nome) if nome else t("shared.form.save_changes")


class SaveLabel:
    """O botão de salvar de uma tela que mantém aberto o que acabou de criar."""

    def __init__(self, button: Any, create_text: str) -> None:
        self.button = button
        self.create_text = create_text

    def show(self, editing_name: str | None) -> None:
        """``None``: formulário de um novo registro."""
        self.button.configure(text=save_button_text(self.create_text, editing_name))
