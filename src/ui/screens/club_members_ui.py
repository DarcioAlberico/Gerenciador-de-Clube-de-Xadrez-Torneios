"""Fachada de compatibilidade (B-6): a tela de membros saiu deste arquivo.

Ela agora mora em [`members/`](members/__init__.py), com estado, controlador,
view, abas e arquivos. ``club.py`` continua compondo ``ClubMembersMixin``.
"""
from __future__ import annotations

from .members import MembersMixin


class ClubMembersMixin(MembersMixin):
    """Sub-mixin do clube: cadastro de membros."""
