"""Boletim conta a partida decidida pelo árbitro, DRE em português, nome importado numa linha só (A9)."""
from __future__ import annotations

import io
from pathlib import Path
from typing import Any
from unittest import mock

import chess.pgn
import fitz
import pytest

from src.core.database import Database
from src.core.services import ExportService, ImportService, PairingService
from src.domain.dates import date_text_br
from src.services.chess_results import parse_entries_csv
from src.services.foreign_rating_lists import map_row
from src.services.rating_service import OfficialRatingService
from src.services.report_engine import ReportEngine
from src.services.results_registry import RESULT_CODES, played_outcome


@pytest.fixture
def db(tmp_path: Path) -> Database:
    return Database(tmp_path / "a.db", backup_dir=tmp_path / "bk")


def test_quem_venceu_a_partida_disputada() -> None:
    assert {codigo: played_outcome(codigo) for codigo in [*RESULT_CODES, ""]} == {
        "1-0": "white", "0-1": "black", "1/2-1/2": "draw",
        "1U-0U": "white", "0U-1U": "black", "1/2U-1/2U": "draw",
        "1F-0F": "", "0F-1F": "", "0F-0F": "", "": "",
    }


def test_boletim_conta_como_a_estatistica(db: Database) -> None:
    exportador = ExportService(db, PairingService(db))
    torneio = db.create_tournament("T", rounds_count=1)
    resultados = ["1U-0U", "0U-1U", "1/2U-1/2U", "1-0", "1/2-1/2", "1F-0F"]
    jogadores = [db.create_player(torneio, name=f"J{i}", rating=2000 - 50 * i) for i in range(12)]
    rodada = db.create_round_with_pairings(torneio, 1, [
        {"board_number": i + 1, "white_player_id": jogadores[2 * i], "black_player_id": jogadores[2 * i + 1],
         "result": resultado, "is_bye": 0}
        for i, resultado in enumerate(resultados)
    ])
    db.close_round(rodada)

    dados = db.get_round(rodada)
    assert dados is not None
    destaques = {linha[0]: linha[1] for linha in exportador._bulletin_highlights_section(dados)[2]}
    assert (destaques["Partidas decididas"], destaques["Empates"]) == (3, 2)
    assert destaques["Maior zebra"].startswith("J3 venceu J2 (+50")

    estatistica: dict[str, Any] = {}
    for _titulo, _cabecalho, linhas in exportador._game_statistics_sections(torneio):
        estatistica.update({str(linha[0]): linha[1] for linha in linhas})
    assert (estatistica["Vitórias de brancas"], estatistica["Vitórias de pretas"], estatistica["Empates"]) == (2, 1, 2)
    assert estatistica["WO / forfait"] == 1


def test_dre_em_reais_e_datas_brasileiras(tmp_path: Path) -> None:
    financeiro = mock.Mock()
    financeiro.payments_report.return_value = [{"amount": 1500.0, "effective_status": "paid"}]
    financeiro.list_transactions.return_value = [{"type": "expense", "category": "Aluguel", "amount": 2750.5}]
    saida = tmp_path / "dre.pdf"
    motor = ReportEngine(mock.Mock(), financeiro)
    motor.generate_dre_report("2026-01-01", "2026-12-31", saida)
    with fitz.open(saida) as pdf:
        texto = pdf[0].get_text()
    assert "Período: 01/01/2026 a 31/12/2026" in texto
    assert texto.count("R$ 1.500,00") == 2 and texto.count("R$ 2.750,50") == 2
    assert "-R$ 1.250,50" in texto

    motor.generate_dre_report("", "", saida)
    with fitz.open(saida) as pdf:
        assert "Período: Início a Hoje" in pdf[0].get_text()


def test_data_brasileira_deixa_passar_o_que_nao_e_data() -> None:
    entradas = ("2026-02-03", "03/02/2026", "2026", "", None, "a combinar")
    assert [date_text_br(valor) for valor in entradas] == ["03/02/2026", "03/02/2026", "2026", "", "", "a combinar"]


def test_nome_com_quebra_de_linha_nao_parte_o_pgn(db: Database, tmp_path: Path) -> None:
    torneio = db.create_tournament("T", rounds_count=1)
    arquivo = tmp_path / "l.csv"
    arquivo.write_text('Nome,Rating,Clube\n"Silva,\n João",1500,"Clube\nNorte"\nBia,1400,\n', encoding="utf-8")
    ImportService(db).import_players(torneio, arquivo)
    joao, bia = db.list_players(torneio)
    assert (joao["name"], joao["club"], bia["name"]) == ("Silva, João", "Clube Norte", "Bia")

    mesa = {"board_number": 1, "white_player_id": joao["id"], "black_player_id": bia["id"], "result": "1-0", "is_bye": 0}
    db.close_round(db.create_round_with_pairings(torneio, 1, [mesa]))
    saida = tmp_path / "x.pgn"
    ExportService(db, PairingService(db)).export_pgn(torneio, saida)
    jogo = chess.pgn.read_game(io.StringIO(saida.read_text(encoding="utf-8")))
    assert jogo is not None
    assert (jogo.headers["White"], jogo.headers["Black"], jogo.headers["Result"]) == ("Silva, João", "Bia", "1-0")


def test_as_outras_importacoes_tambem_trazem_o_nome_numa_linha() -> None:
    assert OfficialRatingService._official_payload({"name": "Lima,\r\n Ana", "id": "1"}, "FIDE")["name"] == "Lima, Ana"
    assert parse_entries_csv('Name,Rtg\n"Lima,\n Ana",1500\n')[0][0]["name"] == "Lima, Ana"
    lido = map_row({"Nome": "Lima,\n Ana"}, "POR")
    assert lido is not None and lido["name"] == "Lima, Ana"


def test_membro_importado_tem_o_nome_numa_linha_e_mantem_as_observacoes(db: Database, tmp_path: Path) -> None:
    arquivo = tmp_path / "m.csv"
    arquivo.write_text('Nome,Observações\n"Ana\nLima","linha 1\nlinha 2"\n', encoding="utf-8", newline="")
    ImportService(db).import_members(arquivo)
    (membro,) = [item for item in db.list_members(active_only=False) if "Ana" in item["name"]]
    assert membro["name"] == "Ana Lima"
    assert membro["notes"] == "linha 1\nlinha 2"
