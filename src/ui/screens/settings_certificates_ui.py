"""Fachada de compatibilidade (B-6): a tela de diplomas saiu deste arquivo.

Ela agora mora em [`certificates/`](certificates/__init__.py), com estado,
controlador, view e o bloco de estilo. ``settings.py`` continua compondo
``SettingsCertificatesMixin``.
"""
from __future__ import annotations

from .certificates import CertificatesMixin
from .certificates.state import DIPLOMA_COR_DESTAQUE_PADRAO, DIPLOMA_COR_PRIMARIA_PADRAO

__all__ = ["DIPLOMA_COR_DESTAQUE_PADRAO", "DIPLOMA_COR_PRIMARIA_PADRAO", "SettingsCertificatesMixin"]


class SettingsCertificatesMixin(CertificatesMixin):
    """Sub-mixin das configurações: diplomas."""
