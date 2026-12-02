"""Membros (B-6): cadastro de sócios, alunos, visitantes e convidados.

- [`state.py`](state.py) — dado puro: campos, colunas, filtros, linhas, mensagens;
- [`controller.py`](controller.py) — lê o banco e fala com os serviços, sem Tk;
- [`view.py`](view.py) — a tela: formulário, filtros, lista e histórico;
- [`tabs.py`](tabs.py) — frequência, títulos, desligamento, patrimônio, integração, contato;
- [`files.py`](files.py) — exportar evolução, modelo de importação e importar planilha.
"""
from __future__ import annotations

from .view import MembersMixin, MembersView

__all__ = ["MembersMixin", "MembersView"]
