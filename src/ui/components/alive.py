"""Atualização de tela que espera uma tarefa longa (e a tela pode não estar mais lá)."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any


def while_alive(widget: Any, action: Callable[..., Any]) -> Callable[..., None]:
    """``action`` que só age enquanto ``widget`` existir.

    O fim de uma tarefa em segundo plano costuma recarregar a tabela e mostrar
    o resultado. Se o usuário trocou de tela, a recarga estourava no Tk e o
    resultado (o caminho do backup, o resumo da importação) nunca aparecia.
    """

    def agir(*args: Any, **kwargs: Any) -> None:
        if widget.winfo_exists():
            action(*args, **kwargs)

    return agir
