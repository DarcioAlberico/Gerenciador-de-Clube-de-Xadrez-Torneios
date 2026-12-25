"""Início e Fim do calendário e do ranking interno, digitados como se digita: 01122026.

Eram texto livre. No calendário cada pausa na digitação abria um erro de data;
no ranking a data brasileira era comparada como texto com a gravada.
"""
from __future__ import annotations

import time
from typing import Any

import customtkinter as ctk
import pytest

from tests.support.janela import JanelaTestCase, descendentes
from tests.support.recorte import cabe_ou_rola, redimensiona
from tests.support.ui_input import inner_entry


@pytest.mark.gui
class PeriodoTest(JanelaTestCase):
    def _campo(self, rotulo: str) -> Any:
        """O campo com ``rotulo`` por dentro (calendário) ou por cima (ranking)."""
        entradas = [w for w in descendentes(self.app.content) if isinstance(w, ctk.CTkEntry)]
        for campo in entradas:
            titulos = [w.cget("text") for w in campo.master.winfo_children() if isinstance(w, ctk.CTkLabel)]
            if campo.cget("placeholder_text") == rotulo or titulos == [rotulo]:
                return campo
        raise AssertionError(f"campo {rotulo!r} não está na tela")

    def _digita_com_pausas(self, campo: Any, digitos: str) -> None:
        """Uma tecla de cada vez, esperando a tela filtrar depois de cada uma."""
        interno = inner_entry(campo)
        self.app.update()
        interno.focus_force()
        self.app.update()
        for digito in digitos:
            interno.event_generate("<KeyPress>", keysym=digito, when="now")
            interno.event_generate("<KeyRelease>", keysym=digito, when="now")
            fim = time.monotonic() + 0.4
            while time.monotonic() < fim:
                self.app.update()
                time.sleep(0.01)

    def _linhas(self, coluna: int) -> list[str]:
        tabela = next(w for w in descendentes(self.app.content) if w.winfo_class() == "Treeview")
        return sorted(str(tabela.item(i, "values")[coluna]) for i in tabela.get_children())

    def test_calendario_filtra_sem_abrir_erro_a_cada_pausa(self) -> None:
        for dia in ("2026-11-05", "2026-12-05"):
            self.app.event_service.save_event({"title": f"Evento {dia}", "event_date": dia, "club_id": 1})
        self.app.show_calendar()
        self._digita_com_pausas(self._campo("Início"), "0112")
        self.assertEqual(["2026-11-05", "2026-12-05"], self._linhas(3), "data incompleta ainda não filtra")
        self._digita_com_pausas(self._campo("Início"), "2026")
        self.assertEqual([], self.erros)
        self.assertEqual("2026-12-01", self._campo("Início").get())
        self.assertEqual(["2026-12-05"], self._linhas(3))

    def test_ranking_entende_a_data_brasileira(self) -> None:
        self.app.member_service.create_member({"name": "Ana", "club_id": 1})
        pedidos: list[tuple[str, str]] = []
        original = self.app.internal_rating_service.ranking

        def ranking(**filtros: Any) -> Any:
            pedidos.append((filtros["start_date"], filtros["end_date"]))
            return original(**filtros)

        self.app.internal_rating_service.ranking = ranking  # type: ignore[method-assign]
        self.app.show_internal_ranking()
        self._digita_com_pausas(self._campo("Início"), "01122026")
        self._digita_com_pausas(self._campo("Fim"), "31122026")
        self.assertEqual([], self.erros)
        self.assertEqual(
            {("", ""), ("2026-12-01", ""), ("2026-12-01", "2026-12-31")}, set(pedidos),
            "a data incompleta vale como sem filtro",
        )

    def test_as_faixas_cabem(self) -> None:
        redimensiona(self.app, "1366x768", 120)
        for tela in ("show_calendar", "show_internal_ranking"):
            getattr(self.app, tela)()
            self.app.update()
            for alvo in (self._campo("Início"), self._campo("Fim")):
                with self.subTest(tela):
                    self.assertTrue(cabe_ou_rola(alvo, self.app))
                    self.assertGreaterEqual(alvo.winfo_width(), alvo.winfo_reqwidth())
