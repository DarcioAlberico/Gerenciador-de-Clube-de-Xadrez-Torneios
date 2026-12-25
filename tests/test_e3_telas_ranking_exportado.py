"""O ranking interno exportado e impresso é o que está na tela.

"Situação: Todos" e "Buscar" só valiam na tabela: o arquivo saía sempre com os
ativos, e com todos eles.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest import mock

import customtkinter as ctk
import pytest

from tests.support.janela import JanelaTestCase, descendentes

SALVAR = "src.ui.screens.admin_calendar_ranking.filedialog.asksaveasfilename"


@pytest.mark.gui
class RankingExportadoTest(JanelaTestCase):
    def setUp(self) -> None:
        super().setUp()
        membros = self.app.member_service
        membros.create_member({"name": "Ana Ativa", "rating": "1800", "category": "Sub-18"})
        membros.create_member({"name": "Beto Inativo", "rating": "1700", "category": "Sub-18", "status": "inactive"})
        membros.create_member({"name": "Caio Inativo", "rating": "1600", "category": "Adulto", "status": "inactive"})
        self.arquivo = Path(self.temp_dir.name) / "ranking.csv"

    def _tela(self, situacao: str, busca: str) -> list[str]:
        self.app.show_internal_ranking()
        widgets = list(descendentes(self.app.content))
        menu = next(
            w for w in widgets if isinstance(w, ctk.CTkOptionMenu) and list(w.cget("values")) == ["Ativos", "Todos"]
        )
        menu.set(situacao)
        self.escreve(next(w for w in widgets if isinstance(w, ctk.CTkEntry)), busca)
        self.clica("Recalcular")
        tabela = next(w for w in widgets if w.winfo_class() == "Treeview")
        return [f"{pos},{nome}" for pos, nome, *_ in (tabela.item(i, "values") for i in tabela.get_children())]

    def _membros(self, conteudo: str) -> list[str]:
        """Posição e nome das linhas da seção "Ranking interno"."""
        secao = conteudo.split("Pos;Membro", 1)[1].split("Categoria;Membros", 1)[0].splitlines()[1:]
        return [",".join(linha.split(";")[:2]) for linha in secao if linha[:1].isdigit()]

    def _exporta(self) -> str:
        with mock.patch(SALVAR, return_value=str(self.arquivo)):
            self.clica("Exportar")
        self.assertEqual([], self.erros)
        return self.arquivo.read_text(encoding="utf-8-sig")

    def test_arquivo_tem_as_linhas_da_tela_e_diz_os_filtros(self) -> None:
        for situacao, busca, esperado in (
            ("Ativos", "", ["1,Ana Ativa"]),
            ("Todos", "", ["1,Ana Ativa", "2,Beto Inativo", "3,Caio Inativo"]),
            ("Todos", "INATIVO", ["2,Beto Inativo", "3,Caio Inativo"]),  # a posição é a do ranking inteiro
        ):
            with self.subTest(situacao=situacao, busca=busca):
                self.assertEqual(esperado, self._tela(situacao, busca))
                conteudo = self._exporta()
                self.assertEqual(esperado, self._membros(conteudo))
                self.assertEqual(situacao == "Todos", "Situação;Todos" in conteudo)
                self.assertEqual(bool(busca), f"Busca;{busca}" in conteudo)

    def test_imprimir_leva_os_mesmos_filtros_lidos_antes_da_tarefa(self) -> None:
        """A tarefa roda fora da thread da janela: não pode ler campo da tela."""
        self._tela("Todos", "inativo")
        tarefas: list[Any] = []
        self.app._run_background = lambda work, *_a, **_k: tarefas.append(work)
        self.clica("Imprimir")
        self.app.show_club()  # a tela já não existe quando a tarefa roda
        with mock.patch.object(self.app.export_service, "_write_multi_report") as escreve:
            tarefas[0]()
        secoes = {titulo: linhas for titulo, _cabecalho, linhas in escreve.call_args.args[1]}
        self.assertEqual(["Beto Inativo", "Caio Inativo"], [linha[1] for linha in secoes["Ranking interno"]])

    def test_relatorios_e_pacote_continuam_so_com_ativos(self) -> None:
        self.app.export_service.export_internal_ranking_report(self.arquivo)
        conteudo = self.arquivo.read_text(encoding="utf-8-sig")
        self.assertEqual(["1,Ana Ativa"], self._membros(conteudo))
        self.assertNotIn("Situação", conteudo)
