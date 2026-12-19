"""Cabeçalhos da planilha: a coluna certa no campo certo, nas três importações.

- A sugestão casava pedaço de palavra: "idade" está em "Cidade", "age" em
  "Mensagem", e o clube do jogador sumia sem aviso.
- A importação simples conhecia menos cabeçalhos do que a mapeada e descartava
  "Data de Nascimento", "Gênero", "Rating FIDE" e "Clube/Cidade" calada.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from src.services.import_service import REGISTRATION_FORM_QUESTIONS, REGISTRATION_IMPORT_FIELDS
from tests.support.core_service_base import CoreServiceTestCase


class _Importacao(CoreServiceTestCase):
    def _csv(self, *linhas: str) -> Path:
        caminho = Path(self.temp_dir.name) / "inscritos.csv"
        caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")
        return caminho

    def _jogador(self) -> dict:
        (jogador,) = self.db.list_players(self.tournament_id, active_only=False)
        return jogador


class SugestaoDeMapeamentoTest(_Importacao):
    def _sugestao(self, *cabecalhos: str) -> dict[str, str]:
        sugestao = self.import_service._suggest_mapping(list(cabecalhos))
        return {campo: coluna for campo, coluna in sugestao.items() if coluna}

    def test_cidade_nao_e_idade(self) -> None:
        self.assertEqual(
            self._sugestao("Nome", "Cidade", "Rating"), {"name": "Nome", "club": "Cidade", "rating": "Rating"}
        )
        self.assertEqual(self._sugestao("Nome", "Nacionalidade", "Mensagem"), {"name": "Nome"})

    def test_igualdade_exata_ganha_da_palavra(self) -> None:
        self.assertEqual(
            self._sugestao("Nome", "Rating FIDE", "Rating CBX", "Rating"),
            {"name": "Nome", "international_rating": "Rating FIDE", "national_rating": "Rating CBX", "rating": "Rating"},
        )
        self.assertEqual(
            self._sugestao("Nome", "Rating FIDE"), {"name": "Nome", "international_rating": "Rating FIDE"}
        )

    def test_palavra_inteira_dentro_de_cabecalho_maior(self) -> None:
        self.assertEqual(
            self._sugestao(
                "Nome completo (sem abreviar)", "Nascimento (dd/mm/aaaa)", "Seu clube atual", "Rating FIDE em 2026"
            ),
            {
                "name": "Nome completo (sem abreviar)",
                "birth_date": "Nascimento (dd/mm/aaaa)",
                "club": "Seu clube atual",
                "international_rating": "Rating FIDE em 2026",
            },
        )

    def test_formulario_do_proprio_programa(self) -> None:
        sugestao = self._sugestao(*[str(pergunta["title"]) for pergunta in REGISTRATION_FORM_QUESTIONS])
        self.assertEqual(sugestao["club"], "Clube/Cidade")
        self.assertNotIn("age", sugestao)

    def test_clube_chega_ao_jogador(self) -> None:
        arquivo = self._csv("Nome,Cidade,Rating", "Ana Silva,Teresina,1500")
        sugestao = self.import_service.inspect_source(arquivo)["suggested_mapping"]
        self.import_service.import_mapped_registrations(self.tournament_id, arquivo, sugestao)
        self.assertEqual(self._jogador()["club"], "Teresina")


class ImportacaoSimplesTest(_Importacao):
    CABECALHO = "Nome;Data de Nascimento;Clube/Cidade;Gênero;Rating FIDE;Rating CBX;Título FIDE;Rating"
    LINHA = "Ana Silva;10/05/2012;Teresina;F;1800;1700;WFM;1650"
    ESPERADO = {
        "name": "Ana Silva", "birth_date": "2012-05-10", "club": "Teresina", "sex": "F",
        "international_rating": 1800, "national_rating": 1700, "title": "WFM", "rating": 1650,
    }

    def test_simples_e_online_leem_os_mesmos_cabecalhos(self) -> None:
        for importar in (self.import_service.import_players, self.import_service.import_online_registrations):
            with self.subTest(importacao=importar.__name__):
                self.tournament_id = self.db.create_tournament("T", rounds_count=3)
                resultado = importar(self.tournament_id, self._csv(self.CABECALHO, self.LINHA))
                self.assertEqual(resultado["errors"], [])
                jogador = self._jogador()
                self.assertEqual({campo: jogador[campo] for campo in self.ESPERADO}, self.ESPERADO)

    def test_todo_sinonimo_da_mapeada_vale_na_simples(self) -> None:
        for campo in REGISTRATION_IMPORT_FIELDS:
            if campo["type"] != "text" or campo["key"] == "name":
                continue
            for sinonimo in campo["synonyms"]:
                with self.subTest(campo=campo["key"], cabecalho=sinonimo):
                    self.tournament_id = self.db.create_tournament("T", rounds_count=3)
                    self.import_service.import_players(
                        self.tournament_id, self._csv(f"jogador;{sinonimo}", "Ana;valor")
                    )
                    self.assertEqual(self._jogador()[campo["key"]], "valor")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
