"""Diplomas (B-6): modelos, destinatários por contexto, emissão e verificação.

- [`state.py`](state.py) — dado puro: contextos, modos de destinatário, payloads, mensagens;
- [`controller.py`](controller.py) — lê o banco e fala com o ``CertificateService``, sem Tk;
- [`view.py`](view.py) — a tela;
- [`style.py`](style.py) — estilo, paleta e marca d'água do modelo.
"""
from __future__ import annotations

from .view import CertificatesMixin, CertificatesView

__all__ = ["CertificatesMixin", "CertificatesView"]
