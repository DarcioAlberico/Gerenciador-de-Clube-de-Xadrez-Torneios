"""Inscrições do Chess-Results e listas estrangeiras: cada coluna no seu campo (A2) e "1.850" é 1850 (A3)."""
from __future__ import annotations

import pytest

from src.services.chess_results import parse_entries_csv
from src.services.constants import AppError
from src.services.foreign_rating_lists import map_row
from src.services.numeric_fields import rating_cell
from src.services.rating_service import OfficialRatingService


def _campos(texto: str, *campos: str) -> list[tuple[object, ...]]:
    payloads, erros = parse_entries_csv(texto)
    assert erros == []
    return [tuple(item[campo] for campo in campos) for item in payloads]


def test_no_e_type_da_lista_inicial_nao_viram_id_nem_sexo() -> None:
    texto = (
        "No.;;Name;FideID;FED;RtgI;RtgN;Club/City;Type\n"
        '1;;"Silva, Joao";2100001;BRA;1850;1900;Clube A;U18\n'
        '2;WIM;"Lima, Bia";0;BRA;;1600;;F-1\n'
    )
    assert _campos(texto, "name", "fide_id", "sex", "club") == [
        ("Silva, Joao", "2100001", "", "Clube A"), ("Lima, Bia", "", "", ""),
    ]


def test_cabecalhos_de_id_por_extenso_continuam_valendo() -> None:
    for cabecalho in ("ID no.", "ID number", "FideID"):
        assert _campos(f"No.,Name,{cabecalho}\n7,Ana,2100001\n", "fide_id") == [("2100001",)]


def test_rating_nacional_nao_vira_internacional_mas_e_o_efetivo() -> None:
    texto = "No.,Name,RtgI,RtgN\n1,Ana,1850,1900\n2,Bia,0,1720\n3,Caio,,1600\n4,Davi,,\n"
    assert _campos(texto, "rating", "international_rating", "national_rating") == [
        (1850, 1850, 1900), (1720, 0, 1720), (1600, 0, 1600), (0, 0, 0),
    ]
    assert _campos("No.,Name,RtgNat\n1,Ana,1.850\n", "rating", "international_rating", "national_rating") == [
        (1850, 0, 1850),
    ]


def test_rtg_generico_so_vira_internacional_quando_nao_repete_o_nacional() -> None:
    ratings = ("rating", "international_rating", "national_rating")
    assert _campos("Name,Rtg\nAna,1500\n", *ratings) == [(1500, 1500, 0)]
    assert _campos("Name,Rtg,RtgN\nAna,1700,1700\nBia,1800,1700\n", *ratings) == [(1700, 0, 1700), (1800, 1800, 1700)]
    assert _campos("Name,Rtg,RtgI,RtgN\nAna,1700,0,1700\n", *ratings) == [(1700, 0, 1700)]


def test_rating_ilegivel_do_chess_results_recusa_so_a_linha() -> None:
    payloads, erros = parse_entries_csv('Name;RtgI\nAna;1,850\nBia;1.720\nCaio;abc\n')
    assert [(item["name"], item["rating"]) for item in payloads] == [("Bia", 1720)]
    assert len(erros) == 2
    assert erros[0].startswith("Linha 2: ") and '"1,850"' in erros[0]
    assert erros[1].startswith("Linha 4: ") and '"abc"' in erros[1]


def test_lista_estrangeira_le_o_ponto_de_milhar_e_recusa_so_a_linha_ilegivel() -> None:
    for celula, esperado in (("1.850", 1850), ("1850", 1850), ("1850.0", 1850), ("", 0)):
        lido = map_row({"Nome": "Zé", "Rating": celula}, "POR")
        assert lido is not None and lido["national_rating"] == esperado
    with pytest.raises(AppError):
        map_row({"Nome": "Li", "Rating": "1,900"}, "POR")

    linhas = [{"Nome": "Zé", "Rating": "1.850"}, {"Nome": "Li", "Rating": "1,900"}, {"Nome": "Xu", "Rating": "1920"}]
    payloads, erros = OfficialRatingService._map_foreign_rows(linhas, "POR", None)
    assert [(item["name"], item["national_rating"]) for item in payloads] == [("Zé", 1850), ("Xu", 1920)]
    assert len(erros) == 1 and erros[0].startswith("Linha 3: ") and '"1,900"' in erros[0]


def test_numero_de_ordem_sozinho_nao_vira_id_fide() -> None:
    assert _campos("No.;Name;FED;RtgNat\n1;Silva, Ana;BRA;1850\n", "fide_id") == [("",)]


def test_inscrito_com_traco_no_rating_entra_sem_rating() -> None:
    assert _campos("No.;Name;FED;Rtg\n1;Silva, Ana;BRA;-\n", "rating") == [(0,)]


@pytest.mark.parametrize("vazio", ["", "-", "–", "n/a", "N/A"])
def test_traco_no_rating_e_jogador_sem_rating(vazio: str) -> None:
    assert rating_cell(vazio, "rating") == (0, "")


def test_rating_ilegivel_continua_recusado() -> None:
    assert rating_cell("1,850", "rating")[1]
    assert rating_cell("-1850", "rating")[1]

