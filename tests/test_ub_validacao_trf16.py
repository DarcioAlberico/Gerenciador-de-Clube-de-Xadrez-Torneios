"""Pendências do TRF16 antes de exportar (Chess-Results/FIDE).

Caracterização antes de reorganizar `TRF16Exporter.validate` (ub-mode). Os
testes já existentes (`test_core_federation`, `test_core_fed05`) conferem
mensagens soltas com `assertIn`; aqui a lista inteira, NA ORDEM em que o
árbitro a lê, para um torneio todo certo, um sem nada e um com tudo inválido —
além das três recusas que impedem a exportação.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.core.database import Database
from src.core.services import AppError, ExportService, PairingService
from src.services.friendly_mode import RATING_REFUSAL


@pytest.fixture()
def ambiente(tmp_path: Path):
    db = Database(tmp_path / "albericus.db", backup_dir=tmp_path / "backups")
    pairing = PairingService(db)
    return db, pairing, ExportService(db, pairing)


def _jogador(db, torneio: int, nome: str, **campos) -> int:
    dados = {"fide_id": "", "federation_id": "", "rating": 0, "international_rating": 0, "birth_date": ""}
    dados.update(campos)
    return db.create_player(torneio, name=nome, **dados)


def _completo(db, torneio: int, nome: str, numero: int, federacao: str = "BRA") -> int:
    return _jogador(db, torneio, nome, fide_id=str(1000 + numero), federation_id=federacao,
                    rating=1800 + numero, international_rating=1800 + numero, birth_date="2000-01-02")


def _torneio_certo(db, pairing, federacao_da_bia: str = "BRA", rodadas: int = 1) -> int:
    torneio = db.create_tournament("Aberto Certo", location="Curitiba", rounds_count=rodadas, time_control="60 min",
                                   start_date="2026-05-24", end_date="2026-05-24")
    db.save_tournament_settings(torneio, {"federation": "BRA", "chief_arbiter": "Árbitro Chefe",
                                          "tournament_profile": "fide", "fide_event_id": "12345"})
    db.save_round_schedule(torneio, [{"round_number": 1, "date": "2026-05-24", "time": "10:00"}])
    a, b = _completo(db, torneio, "Ana", 1), _completo(db, torneio, "Bia", 2, federacao_da_bia)
    rodada = db.create_round_with_pairings(
        torneio, 1, [{"board_number": 1, "white_player_id": a, "black_player_id": b, "result": "1-0", "is_bye": 0}]
    )
    pairing.close_round(torneio, rodada)
    return torneio


def test_torneio_todo_certo_nao_tem_pendencia(ambiente):
    db, pairing, export = ambiente
    assert export.validate_chess_results_trf(_torneio_certo(db, pairing)) == []


def test_jogador_que_saiu_do_torneio_tambem_e_conferido(ambiente):
    # O TRF leva quem desistiu: o cadastro dele precisa estar completo também.
    db, pairing, export = ambiente
    torneio = _torneio_certo(db, pairing)
    db.set_player_active(_jogador(db, torneio, "Edu", fide_id="55", federation_id="BRA",
                                  birth_date="1999-09-09"), False)
    assert export.validate_chess_results_trf(torneio) == ["Jogadores sem rating FIDE: Edu."]


def test_torneio_sem_numero_de_rodadas_nao_cobra_calendario(ambiente):
    db, pairing, export = ambiente
    assert export.validate_chess_results_trf(_torneio_certo(db, pairing, rodadas=0)) == []


def test_modo_livre_avisa_primeiro(ambiente):
    db, pairing, export = ambiente
    torneio = _torneio_certo(db, pairing)
    db.set_free_mode(torneio, True)
    assert export.validate_chess_results_trf(torneio) == [RATING_REFUSAL]


def test_torneio_sem_nada(ambiente):
    db, _pairing, export = ambiente
    torneio = db.create_tournament("Aberto Vazio", rounds_count=2)
    _jogador(db, torneio, "Caio")
    assert export.validate_chess_results_trf(torneio) == [
        "Torneio sem cidade/local.",
        "Torneio sem data de início.",
        "Torneio sem data de término.",
        "Torneio sem ritmo de jogo.",
        "Torneio sem federação FIDE.",
        "Torneio sem árbitro-chefe.",
        "Torneio sem rodadas geradas; jogadores serão exportados sem resultados.",
        "Rodadas sem data no calendário: 1, 2.",
        "Jogadores sem FIDE ID: Caio.",
        "Jogadores sem data de nascimento: Caio.",
        "Jogadores sem federação: Caio.",
        "Jogadores sem rating FIDE: Caio.",
    ]


def test_torneio_com_tudo_invalido(ambiente):
    db, _pairing, export = ambiente
    torneio = db.create_tournament("Aberto Inválido", location="Curitiba", rounds_count=3, time_control="60 min",
                                   start_date="2026-13-40", end_date="ontem")
    db.save_tournament_settings(torneio, {"federation": "BR", "chief_arbiter": "Árbitro",
                                          "tournament_profile": "fide"})
    db.save_round_schedule(torneio, [{"round_number": 1, "date": "2026-05-24", "time": "10:00"},
                                     {"round_number": 2, "date": "data ruim", "time": "15:00"}])
    um = _jogador(db, torneio, "Um", fide_id="ABC123", federation_id="B1A", international_rating=1800,
                  birth_date="data ruim")
    dois = _completo(db, torneio, "Dois", 2)
    rodada_ids = [_jogador(db, torneio, f"Sem FIDE {n}", federation_id="BRA", international_rating=1500,
                           birth_date="1990") for n in range(1, 7)]
    db.create_round_with_pairings(torneio, 1, [
        {"board_number": 1, "white_player_id": um, "black_player_id": dois, "result": "", "is_bye": 0},
        *({"board_number": 2 + i, "white_player_id": rodada_ids[2 * i], "black_player_id": rodada_ids[2 * i + 1],
           "result": "1-0", "is_bye": 0} for i in range(3)),
    ])
    assert export.validate_chess_results_trf(torneio) == [
        "Federação FIDE do torneio deve ter 3 letras.",
        "Torneio FIDE-rated sem FIDE Event-ID.",
        "Rodadas ainda não fechadas: 1.",
        "Rodadas com resultados pendentes/incompletos: 1.",
        "Rodadas sem data no calendário: 3.",
        "Rodadas com data inválida no calendário: 2.",
        "Torneio com data de início inválida.",
        "Torneio com data de término inválida.",
        "Jogadores sem FIDE ID: Sem FIDE 1, Sem FIDE 2, Sem FIDE 3, Sem FIDE 4, Sem FIDE 5 e mais 1.",
        "Jogadores sem FIDE ID numérico: Um.",
        "Jogadores sem data de nascimento válida: Um.",
        "Jogadores sem federação FIDE com 3 letras: Um.",
    ]


def test_federacao_do_jogador_cai_na_do_torneio(ambiente):
    db, pairing, export = ambiente
    torneio = _torneio_certo(db, pairing, federacao_da_bia="")
    assert export.validate_chess_results_trf(torneio) == []
    db.save_tournament_settings(torneio, {**(db.get_tournament_settings(torneio) or {}), "federation": ""})
    assert export.validate_chess_results_trf(torneio) == [
        "Torneio sem federação FIDE.",
        "Jogadores sem federação: Bia.",
    ]


def test_resultados_especiais_entram_depois_das_rodadas(ambiente):
    db, pairing, export = ambiente
    torneio = db.create_tournament("Aberto Bye", location="Curitiba", rounds_count=1, time_control="60 min",
                                   start_date="2026-05-24", end_date="2026-05-24")
    db.save_tournament_settings(torneio, {"federation": "BRA", "chief_arbiter": "Árbitro"})
    a, b, c = (_completo(db, torneio, nome, n) for n, nome in enumerate(["Ana", "Bia", "Cid"], start=1))
    rodada = db.create_round_with_pairings(torneio, 1, [
        {"board_number": 1, "white_player_id": a, "black_player_id": b, "result": "1F-0F", "is_bye": 0},
        {"board_number": 2, "white_player_id": c, "black_player_id": None, "result": "BYE", "is_bye": 1},
    ])
    pairing.close_round(torneio, rodada)
    assert export.validate_chess_results_trf(torneio) == [
        "TRF16 contém 1 bye(s).",
        "TRF16 contém 1 resultado(s) por W.O.",
        "Rodadas sem data no calendário: 1.",
    ]


# --- recusas: não há o que exportar ------------------------------------------------
def test_torneio_inexistente(ambiente):
    _db, _pairing, export = ambiente
    with pytest.raises(AppError, match="Selecione um torneio válido"):
        export.validate_chess_results_trf(999_999)


def test_torneio_sem_jogadores(ambiente):
    db, _pairing, export = ambiente
    torneio = db.create_tournament("Aberto Vazio")
    with pytest.raises(AppError, match="Cadastre jogadores"):
        export.validate_chess_results_trf(torneio)


def test_torneio_sem_nome(ambiente):
    db, _pairing, export = ambiente
    torneio = db.create_tournament("   ")
    _completo(db, torneio, "Ana", 1)
    with pytest.raises(AppError, match="Informe o nome do torneio"):
        export.validate_chess_results_trf(torneio)


def test_torneio_sem_jogadores_ativos_nao_e_recusado(ambiente):
    db, _pairing, export = ambiente
    torneio = db.create_tournament("Aberto Desistentes", rounds_count=0)
    db.set_player_active(_completo(db, torneio, "Ana", 1), False)
    assert "Torneio sem cidade/local." in export.validate_chess_results_trf(torneio)


def test_equipe_inativa_conta_como_cadastrada(ambiente):
    db, _pairing, export = ambiente
    torneio = db.create_tournament("Equipes", competition_type="team", rounds_count=0)
    db.create_team(torneio, "Time A", active=0)
    _completo(db, torneio, "Ana", 1)
    assert "Torneio sem cidade/local." in export.validate_chess_results_trf(torneio)


def test_torneio_por_equipes_sem_equipes(ambiente):
    db, _pairing, export = ambiente
    torneio = db.create_tournament("Equipes", competition_type="team")
    _completo(db, torneio, "Ana", 1)
    with pytest.raises(AppError, match="Cadastre equipes"):
        export.validate_chess_results_trf(torneio)
