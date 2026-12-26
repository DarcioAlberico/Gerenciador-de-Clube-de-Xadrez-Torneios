"""Início e Fim do calendário e do ranking interno, digitados como se digita: 01122026.

Eram texto livre. No calendário cada pausa na digitação abria um erro de data;
no ranking a data brasileira era comparada como texto com a gravada.
"""
from __future__ import annotations

import time
from datetime import date
from typing import Any
from unittest import mock

import customtkinter as ctk
import pytest

from src.ui.support import DATE_CHANGED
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
            self._espera()

    def _espera(self) -> None:
        """Mais que o atraso com que a tela refiltra depois da última tecla."""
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

    def _telas(self) -> dict[str, tuple[Any, Any, str]]:
        """Cada tela com filtro de período: abrir, serviço consultado e o nome da consulta."""
        app = self.app
        return {
            "calendário": (app.show_calendar, app.event_service, "events_report"),
            "ranking": (app.show_internal_ranking, app.internal_rating_service, "ranking"),
            "aulas": (app.show_training, lambda: app._training_view.controller, "session_rows"),
            "mensalidades": (app.show_finance, lambda: app._finance_view.memberships.controller, "payment_rows"),
        }

    def _campo_de_periodo(self, tela: str) -> Any:
        if tela == "aulas":
            return self.app._training_view.start_filter
        if tela == "mensalidades":
            return self.app._finance_view.memberships.start_filter
        return self._campo("Início")

    def test_data_do_calendario_filtra_uma_vez_nas_quatro_telas(self) -> None:
        """Dia, Hoje e Limpar mudam a data sem tecla: a tabela ficava com o período antigo."""
        for tela, (abre, servico, consulta) in self._telas().items():
            with self.subTest(tela):
                abre()
                self.app.update()
                alvo = servico() if callable(servico) else servico
                campo = self._campo_de_periodo(tela)
                with mock.patch.object(alvo, consulta, wraps=getattr(alvo, consulta)) as recarga:
                    campo._open_calendar()
                    campo._calendar.selection_set(date(2026, 12, 1))
                    campo._calendar.event_generate("<<CalendarSelected>>")
                    self._espera()
                    self.assertEqual(("2026-12-01", 1), (campo.get(), recarga.call_count))
                    for botao, esperado in (("Hoje", date.today().isoformat()), ("Limpar", "")):
                        recarga.reset_mock()
                        campo._open_calendar()
                        self.clica(botao, campo._cal_popup)
                        self._espera()
                        self.assertEqual((esperado, 1), (campo.get(), recarga.call_count), botao)
        self.assertEqual([], self.erros)

    def test_o_campo_avisa_uma_vez_por_mudanca_e_so_do_usuario(self) -> None:
        campo = self.app._make_date_entry(self.app.content)
        campo.grid()
        avisos: list[str] = []
        campo.bind(DATE_CHANGED, lambda _e: avisos.append(campo.get()), add="+")
        campo.insert(0, "2026-12-01")
        campo.delete(0, "end")
        self.app.update()
        self.assertEqual([], avisos, "preenchido por código não avisa")
        self._digita_com_pausas(campo, "01122026")
        self.assertEqual(["2026-12-01"], avisos, "só quando a data fica completa")
        inner_entry(campo).event_generate("<KeyPress>", keysym="BackSpace", when="now")
        with mock.patch.object(campo, "clipboard_get", return_value="05/11/2026"):
            inner_entry(campo).event_generate("<<Paste>>")
        self.assertEqual(["2026-12-01", "", "2026-11-05"], avisos)

    def test_as_faixas_cabem(self) -> None:
        redimensiona(self.app, "1366x768", 120)
        for tela in ("show_calendar", "show_internal_ranking"):
            getattr(self.app, tela)()
            self.app.update()
            for alvo in (self._campo("Início"), self._campo("Fim")):
                with self.subTest(tela):
                    self.assertTrue(cabe_ou_rola(alvo, self.app))
                    self.assertGreaterEqual(alvo.winfo_width(), alvo.winfo_reqwidth())
