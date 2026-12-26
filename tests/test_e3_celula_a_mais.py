"""CSV com célula a mais: vazia não atrapalha; com texto, só aquela linha é recusada (A4)."""
from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from src.core.database import Database
from src.core.services import ImportService, OfficialRatingService
from src.services.chess_results import parse_entries_csv
from src.services.text_files import csv_records, line_error

SOBRA_VAZIA = "Nome,Rating\nAna Lima,1500\nBia Reis,1600,\n"
SOBRA_TEXTO = "Nome,Rating\nAna Lima,1500\nSilva, João,1800\nCaio Sá,1700\n"
MOTIVO = 'a linha tem mais células que o cabeçalho (sobrou "1800")'


class Cenario:
    def __init__(self, base: Path) -> None:
        self.base = base
        self.db = Database(base / "a.db", backup_dir=base / "bk")
        self.importador = ImportService(self.db)
        self.torneio = self.db.create_tournament("T", rounds_count=3)

    def arquivo(self, texto: str) -> Path:
        caminho = self.base / "l.csv"
        caminho.write_text(texto, encoding="utf-8")
        return caminho

    def inscritos(self) -> list[str]:
        return sorted(str(jogador["name"]) for jogador in self.db.list_players(self.torneio))

    def importar(self, via: str, texto: str) -> dict[str, Any]:
        arquivo = self.arquivo(texto)
        if via == "simples":
            return self.importador.import_players(self.torneio, arquivo)
        if via == "online":
            return self.importador.import_online_registrations(self.torneio, arquivo)
        return self.importador.import_mapped_registrations(
            self.torneio, arquivo, {"name": "Nome", "rating": "Rating"}
        )


@pytest.fixture
def cenario(tmp_path: Path) -> Cenario:
    return Cenario(tmp_path)


def test_leitor_descarta_sobra_vazia_e_marca_a_com_texto() -> None:
    _cabecalhos, registros = csv_records("a;b\n1;2;;\n1;2; ;x\n1\n")
    linhas = [registro for _numero, registro in registros]
    assert linhas[0] == {"a": "1", "b": "2"}
    assert 'sobrou ";x"' in line_error(linhas[1]) and None not in linhas[1]
    assert line_error(linhas[2]) == ""


@pytest.mark.parametrize("via", ["simples", "online", "mapeada"])
def test_inscricao_com_celula_a_mais(cenario: Cenario, via: str) -> None:
    resultado = cenario.importar(via, SOBRA_TEXTO)
    assert cenario.inscritos() == ["Ana Lima", "Caio Sá"]
    assert len(resultado["errors"]) == 1
    assert resultado["errors"][0].startswith(f"Linha 3: {MOTIVO}")

    resultado = cenario.importar(via, SOBRA_VAZIA)
    assert resultado["errors"] == []
    assert "Bia Reis" in cenario.inscritos()


@pytest.mark.parametrize("via", ["simples", "online", "mapeada"])
def test_falha_no_meio_nao_deixa_metade_gravada(cenario: Cenario, via: str) -> None:
    original, chamadas = cenario.db.create_player, []

    def falha_no_segundo(**dados: Any) -> int:
        chamadas.append(dados["name"])
        if len(chamadas) == 2:
            raise RuntimeError("disco cheio")
        return original(**dados)

    with mock.patch.object(cenario.db, "create_player", side_effect=falha_no_segundo):
        with pytest.raises(RuntimeError):
            cenario.importar(via, "Nome,Rating\nAna,1500\nBia,1600\n")
    assert cenario.inscritos() == []


def test_membros_com_celula_a_mais(cenario: Cenario) -> None:
    resultado = cenario.importador.import_members(cenario.arquivo(SOBRA_TEXTO))
    assert resultado["imported"] == 2
    assert len(resultado["errors"]) == 1 and resultado["errors"][0].startswith(f"Linha 3: {MOTIVO}")
    assert cenario.importador.import_members(cenario.arquivo("Nome,Rating\nDavi,1600,\n"))["errors"] == []


def test_lista_oficial_e_estrangeira_perdem_so_a_linha(cenario: Cenario) -> None:
    ratings = OfficialRatingService(cenario.db)
    texto = "fide_id;name;rating\n1;Ana;1500;\n2;Bia;1600;x\n3;Caio;1700\n"
    for resultado in (
        ratings.import_official_csv(cenario.arquivo(texto), "FIDE"),
        ratings.import_foreign_list(cenario.arquivo(texto), "POR"),
    ):
        assert resultado["imported"] == 2
        assert len(resultado["errors"]) == 1
        assert resultado["errors"][0].startswith('Linha 3: a linha tem mais células que o cabeçalho (sobrou "x")')


def test_chess_results_com_celula_a_mais() -> None:
    payloads, erros = parse_entries_csv("Name,Rtg\nAna,1500,\nSilva, João,1800\nBia,1600\n")
    assert [item["name"] for item in payloads] == ["Ana", "Bia"]
    assert len(erros) == 1 and erros[0].startswith(f"Linha 3: {MOTIVO}")
    payloads, erros = parse_entries_csv("Name\tRtg\nAna\t1500\n")
    assert (payloads[0]["name"], payloads[0]["rating"], erros) == ("Ana", 1500, [])
