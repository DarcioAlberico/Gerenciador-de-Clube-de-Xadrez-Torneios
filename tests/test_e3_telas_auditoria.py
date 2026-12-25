"""Auditoria: o operador entra na consulta, e a tela diz quando o limite cortou.

O filtro de operador agia sobre as 1000 linhas mais recentes. Quem não estava
nelas sumia: um pagamento apagado há um mês dava lista vazia, como se nunca
tivesse acontecido.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from typing import Any

import customtkinter as ctk
import pytest

from src.core.database import Database
from src.services.audit_filter import matching_actors
from src.services.security_service import SecurityService
from tests.support.janela import JanelaTestCase, descendentes


def _registra(db: Database, actor: str, vezes: int = 1, quando: str = "2026-12-20 10:00:00") -> None:
    with db.connect() as conexao:
        conexao.executemany(
            "INSERT INTO audit_log (created_at, action, actor, role, entity_type, description, metadata_json) "
            "VALUES (?, 'payment_deleted', ?, 'teacher', 'payment', 'x', '{}')",
            [(quando, actor)] * vezes,
        )


def test_operador_por_pedaco_do_nome_sem_caixa_nem_curinga() -> None:
    atores = ["Marina", "ÉRICA", "João_2", "João 2", "100%"]
    assert ["ÉRICA"] == matching_actors(atores, " érica ")  # o LIKE do SQLite só ignora caixa em ASCII
    assert ["João_2"] == matching_actors(atores, "o_2")  # "_" e "%" são letra, não curinga
    assert ["100%"] == matching_actors(atores, "%")
    assert atores == matching_actors(atores, "  ")


class FiltroPorOperadorTest(unittest.TestCase):
    def setUp(self) -> None:
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.db = Database(Path(pasta.name) / "a.db", backup_dir=Path(pasta.name) / "b")
        self.servico = SecurityService(self.db)

    def _atores(self, operador: str, limite: int = 5) -> list[Any]:
        return [linha["actor"] for linha in self.servico.list_audit_logs(limit=limite, actor=operador)]

    def test_acha_o_operador_alem_do_limite(self) -> None:
        _registra(self.db, "Marina", quando="2026-11-01 10:00:00")
        _registra(self.db, "Admin", vezes=30)
        self.assertEqual(["Marina"], self._atores("mari"))
        self.assertEqual(["Admin"] * 5, self._atores(""))
        self.assertEqual([], self._atores("ninguém"))


@pytest.mark.gui
class TelaDeAuditoriaTest(JanelaTestCase):
    def _abre(self) -> Any:
        self.app.show_audit_logs()
        self.app.update()
        return next(w for w in descendentes(self.app.content) if w.winfo_class() == "Treeview")

    def _tem_aviso(self) -> bool:
        return any(
            "1000 registros mais recentes" in str(w.cget("text"))
            for w in descendentes(self.app.content) if isinstance(w, ctk.CTkLabel)
        )

    def test_busca_por_operador_e_aviso_de_corte(self) -> None:
        _registra(self.db, "Marina", quando="2026-11-01 10:00:00")
        _registra(self.db, "Admin", vezes=1000)
        tabela = self._abre()
        self.assertEqual(1000, len(tabela.get_children()))
        self.assertTrue(self._tem_aviso())
        operador = next(
            w for w in descendentes(self.app.content)
            if isinstance(w, ctk.CTkEntry) and "operador" in str(w.cget("placeholder_text")).lower()
        )
        self.escreve(operador, "MARINA")
        self.clica("Buscar")
        self.assertEqual([], self.erros)
        self.assertEqual(["Marina"], [tabela.item(i, "values")[2] for i in tabela.get_children()])
        self.assertFalse(self._tem_aviso(), "coube tudo: o aviso some")

    def test_buscar_cabe_na_janela_pequena_com_fonte_grande(self) -> None:
        self.app.minsize(1, 1)
        self.app.geometry("1366x768+0+0")
        ctk.set_widget_scaling(1.2)
        self.addCleanup(ctk.set_widget_scaling, 1.0)
        self._abre()
        botao = next(
            w for w in descendentes(self.app.content)
            if isinstance(w, ctk.CTkButton) and w.cget("text") == "Buscar"
        )
        self.assertLessEqual(
            botao.winfo_rootx() + botao.winfo_width(), self.app.winfo_rootx() + self.app.winfo_width()
        )
