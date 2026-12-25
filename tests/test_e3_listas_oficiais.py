"""Rating nacional nunca vira Elo FIDE, venha da lista que vier (A1); 0 é vazio na junção (A5)."""
from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from src.core.database import Database
from src.core.services import ExportService, OfficialRatingService, PairingService
from src.services.official_records import merge_official_records, suspect_fide_rating, working_rating
from src.ui.screens.player_actions.controller import PlayerActionsController
from src.ui.screens.tournament_players.ratings import changes_text
from src.ui.screens.tournament_players.state import autofill_updates

FIDE_CSV = (
    "fide_id;name;title;sex;fed;standard;rapid;blitz;birthday\n"
    "1900001;Costa, Rui;FM;M;POR;2210;2155;2133;1990\n"
)
POR_CSV = "Nome;FIDE;Rating;Clube\nRui Costa;1900001;1950;Porto\n"


class Cenario:
    def __init__(self, base: Path) -> None:
        self.base = base
        self.db = Database(base / "a.db", backup_dir=base / "bk")
        self.ratings = OfficialRatingService(self.db)
        self.torneio = self.db.create_tournament("T", rounds_count=3)

    def lista(self, texto: str, fonte: str) -> None:
        arquivo = self.base / "lista.csv"
        arquivo.write_text(texto, encoding="utf-8")
        if fonte in OfficialRatingService.SOURCES:
            self.ratings.import_official_csv(arquivo, fonte)
        else:
            self.ratings.import_foreign_list(arquivo, fonte)

    def inscrito(self, **dados: Any) -> int:
        return self.db.create_player(self.torneio, name="Ana", **dados)

    def atualizado(self, jogador: int) -> dict[str, Any]:
        self.ratings.apply_tournament_player_updates(self.torneio)
        return self.db.get_player(jogador) or {}


@pytest.fixture
def cenario(tmp_path: Path) -> Cenario:
    return Cenario(tmp_path)


def _ratings(jogador: dict[str, Any]) -> dict[str, int]:
    campos = ("national_rating", "international_rating", "rapid_rating", "blitz_rating")
    return {campo.removesuffix("_rating"): int(jogador[campo]) for campo in campos}


def test_lista_estrangeira_sozinha_nao_da_elo_fide(cenario: Cenario) -> None:
    jogador = cenario.inscrito(fide_id="1900001")
    cenario.lista(POR_CSV, "POR")
    assert _ratings(cenario.atualizado(jogador)) == {"national": 1950, "international": 0, "rapid": 0, "blitz": 0}


@pytest.mark.parametrize("ordem", [("FIDE", "POR"), ("POR", "FIDE")])
def test_fide_e_estrangeira_cada_rating_no_seu_campo(cenario: Cenario, ordem: tuple[str, str]) -> None:
    jogador = cenario.inscrito(fide_id="1900001")
    for fonte in ordem:
        cenario.lista(FIDE_CSV if fonte == "FIDE" else POR_CSV, fonte)
    gravado = cenario.atualizado(jogador)
    assert _ratings(gravado) == {"national": 1950, "international": 2210, "rapid": 2155, "blitz": 2133}
    assert (gravado["name"], gravado["title"], gravado["club"]) == ("Costa, Rui", "FM", "Porto")


def test_lbx_online_nao_poe_elo_fide_no_trf(cenario: Cenario) -> None:
    jogador = cenario.inscrito(lbx_id="55")
    lista = "ID_No;Name;Rtg_Nat;Rtg_Int;Fide_No;ClubName\n55;Caio Reis;1870;1870;55;Y\n"
    with mock.patch("src.services.rating_service.download_text", return_value=lista):
        cenario.ratings.import_lbx_lists_from_url()
    assert _ratings(cenario.atualizado(jogador)) == {"national": 1870, "international": 0, "rapid": 0, "blitz": 0}
    saida = cenario.base / "x.trf"
    ExportService(cenario.db, PairingService(cenario.db)).export_chess_results_trf(cenario.torneio, saida)
    (linha,) = [texto for texto in saida.read_text(encoding="utf-8").splitlines() if texto.startswith("001")]
    assert linha[48:52].strip() in ("", "0")


def test_cbx_com_coluna_standard_e_rating_nacional(cenario: Cenario) -> None:
    jogador = cenario.inscrito(cbx_id="777")
    cenario.lista("cbx_id;nome;standard;rapid;blitz\n777;Ana;1800;1700;1600\n", "CBX")
    assert _ratings(cenario.atualizado(jogador)) == {"national": 1800, "international": 0, "rapid": 0, "blitz": 0}


def test_zero_de_uma_lista_nao_apaga_o_rating_da_outra(cenario: Cenario) -> None:
    jogador = cenario.inscrito(fide_id="2100001", cbx_id="777", lbx_id="55")
    cenario.lista("fide_id;name;standard;rapid;blitz\n2100001;Ana;2010;1955;1933\n", "FIDE")
    cenario.lista("cbx_id;nome;rating\n777;Ana;1900\n", "CBX")
    cenario.lista("ID_No;Name;Rtg_Nat\n55;Ana;0\n", "LBX")
    assert _ratings(cenario.atualizado(jogador)) == {
        "national": 1900, "international": 2010, "rapid": 1955, "blitz": 1933,
    }


def test_fide_zero_nao_e_preenchido_com_o_nacional(cenario: Cenario) -> None:
    jogador = cenario.inscrito(fide_id="2100001", cbx_id="777")
    cenario.lista("fide_id;name;standard;rapid;blitz\n2100001;Ana;0;1500;0\n", "FIDE")
    cenario.lista("cbx_id;nome;standard;rating\n777;Ana;1800;1800\n", "CBX")
    assert _ratings(cenario.atualizado(jogador)) == {
        "national": 1800, "international": 0, "rapid": 1500, "blitz": 0,
    }


def test_inscrito_contaminado_fica_como_esta_e_a_previa_avisa(cenario: Cenario) -> None:
    jogador = cenario.inscrito(fide_id="1900001", national_rating=1950, international_rating=1950)
    cenario.lista(POR_CSV, "POR")
    (linha,) = cenario.ratings.preview_tournament_player_updates(cenario.torneio)["rows"]
    assert linha["fide_rating_suspect"] is True
    assert "confira o Elo FIDE" in changes_text(linha)
    assert int(cenario.atualizado(jogador)["international_rating"]) == 1950

    # Aplicar troca o nacional, e com ele some o sinal: o resultado tem de dizer quem conferir.
    cenario.lista(POR_CSV.replace("1950", "1960"), "POR")
    resultado = cenario.ratings.apply_tournament_player_updates(cenario.torneio)
    assert resultado["fide_rating_suspects"] == ["Rui Costa"]

    cenario.lista(FIDE_CSV, "FIDE")
    (linha,) = cenario.ratings.preview_tournament_player_updates(cenario.torneio)["rows"]
    assert linha["fide_rating_suspect"] is False
    assert int(cenario.atualizado(jogador)["international_rating"]) == 2210


def test_elo_fide_diferente_do_nacional_nao_e_suspeito() -> None:
    assert not suspect_fide_rating({"international_rating": 2000, "national_rating": 1950}, {"national_rating": 1960})
    assert not suspect_fide_rating({"international_rating": 0, "national_rating": 0}, {})


def test_telas_oferecem_o_elo_fide_da_lista_da_fide(cenario: Cenario) -> None:
    cenario.lista(FIDE_CSV, "FIDE")
    cenario.lista(POR_CSV, "POR")
    achado = PlayerActionsController(cenario.db, None).official_lookup("1900001")
    assert achado is not None
    assert (achado["international_rating"], achado["national_rating"]) == (2210, 1950)
    assert working_rating(achado) == 2210
    campos = autofill_updates(achado, "fide_id", ["rating", "international_rating", "national_rating"])
    assert campos == {"rating": "2210", "international_rating": "2210", "national_rating": "1950"}


def test_tela_com_so_a_lista_nacional_nao_oferece_elo_fide(cenario: Cenario) -> None:
    cenario.lista(POR_CSV, "POR")
    achado = PlayerActionsController(cenario.db, None).official_lookup("1900001")
    assert achado is not None
    campos = autofill_updates(achado, "fide_id", ["rating", "international_rating", "national_rating"])
    assert campos == {"rating": "1950", "national_rating": "1950"}


def test_o_registro_do_id_da_lista_vence_o_achado_por_outro_id() -> None:
    pelo_fide = {"source": "CBX", "cbx_id": "1", "fide_id": "9", "name": "Outro", "national_rating": 1500}
    pelo_cbx = {"source": "CBX", "cbx_id": "2", "name": "Ana", "national_rating": 1600}
    junto = merge_official_records(by_fide=[pelo_fide], by_cbx=[pelo_cbx])
    assert junto is not None
    assert (junto["name"], junto["national_rating"]) == ("Ana", 1600)
    assert merge_official_records() is None
