"""Validação das configurações do torneio, vista de quem salva o perfil.

A tela de configuração chama ``create_tournament_from_profile`` (torneio novo)
ou ``save_profile`` (torneio existente). O que o usuário vê é o que fica
gravado nos ajustes do torneio ou a recusa com a mensagem — e é isso que os
testes conferem, campo a campo.
"""
from __future__ import annotations

from typing import Any

from src.services.constants import TOURNAMENT_FLAG_FIELDS, AppError
from tests.support.core_service_base import CoreServiceTestCase

PADRAO = {
    "fide_event_id": "",
    "organizer": "",
    "website": "",
    "contact_email": "",
    "director": "",
    "chief_arbiter": "",
    "arbiters": "",
    "federation": "",
    "state": "",
    "categories": "",
    "cutoff_date": "",
    "comments": "",
    "prizes": "",
    "initial_order": "rating",
    "tournament_type": "real",
    "tournament_profile": "free",
    "pairing_system": "fide_dutch",
    "pairing_method": "swiss",
    "initial_color": "W",
    "acceleration_method": "none",
    "late_entry_points": 0.0,
    "team_boards_count": 4,
    "team_match_win_points": 2.0,
    "team_match_draw_points": 1.0,
    "team_match_loss_points": 0.0,
    "team_pairing_method": "swiss",
    "team_standing_primary": "match_points",
    "team_standing_secondary": "game_points",
    "tiebreak_sequence": "[]",
    "team_tiebreak_sequence": "[]",
    "prize_policy": "best_only",
    "prize_tax_percent": 0.0,
    "team_fixed_board_order": 1,
    "team_board_order_policy": "fixed",
    "team_reserve_policy": "same_team",
    "team_lineup_deadline": "",
    "category_reference_date": "",
    "team_rating_tolerance": 0,
    "team_max_substitutions": 0,
    "rating_speed": "",
    "rating_regulation": "",
    "prize_tie_split": "equal",
    "late_tolerance_minutes": 0,
    "rating_fee_fide": 0.0,
    "rating_fee_cbx": 0.0,
    "rating_fee_lbx": 0.0,
    **{flag: 0 for flag in TOURNAMENT_FLAG_FIELDS},
}


class ConfiguracaoDoTorneioTest(CoreServiceTestCase):
    def _criar(self, ajustes: dict[str, Any]) -> dict[str, Any]:
        tournament_id = self.tournament_service.create_tournament_from_profile({"name": "Aberto"}, ajustes, [])
        gravado = self.db.get_tournament_settings(tournament_id)
        return {campo: gravado[campo] for campo in PADRAO}

    def _recusa(self, ajustes: dict[str, Any]) -> str:
        with self.assertRaises(AppError) as contexto:
            self.tournament_service.create_tournament_from_profile({"name": "Aberto"}, ajustes, [])
        return str(contexto.exception)

    def test_sem_nada_informado_grava_os_padroes(self) -> None:
        self.assertEqual(PADRAO, self._criar({}))

    def test_campos_em_branco_voltam_ao_padrao(self) -> None:
        em_branco = {
            campo: "  "
            for campo in (
                "initial_order",
                "tournament_type",
                "tournament_profile",
                "pairing_system",
                "pairing_method",
                "initial_color",
                "acceleration_method",
                "team_pairing_method",
                "team_standing_primary",
                "team_standing_secondary",
                "prize_policy",
                "prize_tie_split",
                "team_board_order_policy",
                "team_reserve_policy",
            )
        }
        vazios = {
            campo: ""
            for campo in (
                "late_entry_points",
                "team_boards_count",
                "team_rating_tolerance",
                "team_max_substitutions",
                "team_match_win_points",
                "team_match_draw_points",
                "team_match_loss_points",
                "rating_fee_fide",
                "late_tolerance_minutes",
                "prize_tax_percent",
            )
        }
        self.assertEqual(PADRAO, self._criar({**em_branco, **vazios}))

    def test_valores_validos_sao_normalizados_e_gravados(self) -> None:
        pedido = {
            "fide_event_id": "123",
            "organizer": "Clube X",
            "arbiters": "A; B",
            "cutoff_date": "14/03/2026",
            "initial_order": " manual ",
            "tournament_type": "test",
            "tournament_profile": "fide",
            "pairing_system": "dubov",
            "pairing_method": "round_robin",
            "initial_color": " b ",
            "acceleration_method": "custom:rounds=2;bonus=1;upper=1",
            "late_entry_points": "0,5",
            "team_boards_count": "6",
            "team_match_win_points": "3",
            "team_match_draw_points": "1,5",
            "team_match_loss_points": "0,5",
            "team_pairing_method": "round_robin",
            "team_standing_primary": "game_points",
            "team_standing_secondary": "wins",
            "prize_policy": "cumulative",
            "prize_tax_percent": "27,5",
            "team_fixed_board_order": "",
            "team_board_order_policy": "free",
            "team_reserve_policy": "any",
            "team_lineup_deadline": "2026-03-13",
            "category_reference_date": "2026",
            "team_rating_tolerance": "50",
            "team_max_substitutions": "-3",
            "rating_speed": " Rapid ",
            "prize_tie_split": "hort",
            "late_tolerance_minutes": "30",
            "rating_fee_fide": "12,50",
            "rating_fee_cbx": "1.000,00",
            "rating_fee_lbx": "0",
            "disable_bye": "1",
            "hide_standings": True,
        }
        esperado = {
            **PADRAO,
            "fide_event_id": "123",
            "organizer": "Clube X",
            "arbiters": "A; B",
            "cutoff_date": "2026-03-14",
            "initial_order": "manual",
            "tournament_type": "test",
            "tournament_profile": "fide",
            "pairing_system": "dubov",
            "pairing_method": "round_robin",
            "initial_color": "B",
            "acceleration_method": "custom:rounds=2;bonus=1;upper=1",
            "late_entry_points": 0.5,
            "team_boards_count": 6,
            "team_match_win_points": 3.0,
            "team_match_draw_points": 1.5,
            "team_match_loss_points": 0.5,
            "team_pairing_method": "round_robin",
            "team_standing_primary": "game_points",
            "team_standing_secondary": "wins",
            "prize_policy": "cumulative",
            "prize_tax_percent": 27.5,
            "team_fixed_board_order": 0,
            "team_board_order_policy": "free",
            "team_reserve_policy": "any",
            "team_lineup_deadline": "2026-03-13",
            "category_reference_date": "2026",
            "team_rating_tolerance": 50,
            "team_max_substitutions": 0,  # negativo vira zero, sem recusa
            "rating_speed": "rapid",
            "prize_tie_split": "hort",
            "late_tolerance_minutes": 30,
            "rating_fee_fide": 12.5,
            "rating_fee_cbx": 1000.0,
            "disable_bye": 1,
            "hide_standings": 1,
        }
        self.assertEqual(esperado, self._criar(pedido))

    def test_aceleracoes_aceitas(self) -> None:
        for metodo in ("none", "accelerated", "baku", "custom", "custom:rounds=1;bonus=0.5;upper=0.25"):
            with self.subTest(metodo=metodo):
                self.assertEqual(metodo, self._criar({"acceleration_method": metodo})["acceleration_method"])

    def test_cada_campo_invalido_e_recusado_com_a_mensagem_dele(self) -> None:
        casos = [
            ({"initial_order": "sorteio"}, "Ordem inicial inválida."),
            ({"tournament_type": "treino"}, "Tipo de torneio inválido."),
            ({"tournament_profile": "cbx"}, "Perfil do torneio inválido."),
            ({"pairing_system": "monrad"}, "Sistema de emparceiramento normativo inválido."),
            ({"initial_color": "verde"}, "Cor inicial inválida: use brancas ou pretas."),
            ({"pairing_method": "monrad"}, "Método de pareamento inválido."),
            ({"acceleration_method": "turbo"}, "Método de aceleração inválido."),
            ({"acceleration_method": "Custom:rounds=2"}, "Método de aceleração inválido."),
            ({"acceleration_method": "custom:rounds=0"}, "Método de aceleração inválido."),
            ({"acceleration_method": "custom:bonus=0"}, "Método de aceleração inválido."),
            ({"acceleration_method": "custom:bonus=-1"}, "Método de aceleração inválido."),
            ({"acceleration_method": "custom:upper=0"}, "Método de aceleração inválido."),
            ({"late_entry_points": "abc"}, "Pontos por adesão tardia inválidos"),
            ({"team_boards_count": "dois"}, "Quantidade de tabuleiros por equipe inválida."),
            ({"team_boards_count": "0"}, "Use pelo menos um tabuleiro por equipe."),
            ({"team_rating_tolerance": "x"}, "Tolerância de rating por equipe inválida."),
            ({"team_rating_tolerance": "-1"}, "Tolerância de rating por equipe não pode ser negativa."),
            ({"team_max_substitutions": "x"}, "Limite de substituições por equipe inválido."),
            ({"team_match_win_points": "abc"}, "Pontos por vitória da equipe inválidos"),
            ({"team_match_draw_points": "abc"}, "Pontos por empate da equipe inválidos"),
            ({"team_match_loss_points": "abc"}, "Pontos por derrota da equipe inválidos"),
            ({"rating_fee_fide": "abc"}, "Taxa de rating FIDE inválida"),
            ({"rating_fee_cbx": "abc"}, "Taxa de rating CBX inválida"),
            ({"rating_fee_lbx": "-1"}, "Taxa de rating LBX não pode ser negativa."),
            ({"team_pairing_method": "knockout"}, "Método de emparceiramento por equipes inválido."),
            ({"team_standing_primary": "rating"}, "Critério principal por equipes inválido."),
            ({"team_standing_secondary": "rating"}, "Critério secundário por equipes inválido."),
            (
                {"team_standing_primary": "wins", "team_standing_secondary": "wins"},
                "Use critérios diferentes para classificação por equipes.",
            ),
            ({"rating_speed": "bullet"}, "Ritmo para rating inválido."),
            ({"prize_tie_split": "sorteio"}, "Forma de rateio entre empatados inválida."),
            ({"late_tolerance_minutes": "meia hora"}, "Tolerância de atraso inválida."),
            ({"late_tolerance_minutes": "-5"}, "Tolerância de atraso não pode ser negativa."),
            ({"prize_policy": "tudo"}, "Política de premiação inválida."),
            ({"prize_tax_percent": "abc"}, "Imposto de premiação inválido"),
            ({"prize_tax_percent": "100,5"}, "Imposto de premiação deve estar entre 0 e 100%."),
            ({"prize_tax_percent": "-1"}, "Imposto de premiação deve estar entre 0 e 100%."),
            ({"cutoff_date": "31/02/2026"}, "Data de corte inválida."),
            ({"team_lineup_deadline": "ontem"}, "Prazo de escalação inválido."),
            ({"category_reference_date": "abc"}, "Data de referência da idade inválida."),
        ]
        for ajustes, mensagem in casos:
            with self.subTest(ajustes=ajustes):
                recusa = self._recusa(ajustes)
                # Campo numérico acrescenta o motivo depois de ":"; a frase do campo vem antes.
                self.assertTrue(recusa.startswith(mensagem), recusa)

    def test_limites_aceitos(self) -> None:
        gravado = self._criar(
            {
                "team_boards_count": "1",
                "team_rating_tolerance": "0",
                "late_tolerance_minutes": "0",
                "prize_tax_percent": "100",
                "rating_fee_lbx": "0",
            }
        )
        self.assertEqual(1, gravado["team_boards_count"])
        self.assertEqual(100.0, gravado["prize_tax_percent"])

    def test_data_gravada_invalida_que_a_tela_nao_envia_fica_como_esta(self) -> None:
        """RGS-06: data antiga inválida não trava o salvamento se a tela não a mandou."""
        tournament_id = self.tournament_service.create_tournament_from_profile({"name": "Aberto"}, {}, [])
        self.db.save_tournament_settings(tournament_id, {"team_lineup_deadline": "31/02/2026"})

        self.tournament_service.save_profile(tournament_id, {"name": "Aberto"}, {"organizer": "Clube Y"}, [])

        gravado = self.db.get_tournament_settings(tournament_id)
        self.assertEqual("31/02/2026", gravado["team_lineup_deadline"])
        self.assertEqual("Clube Y", gravado["organizer"])
        with self.assertRaises(AppError) as contexto:
            self.tournament_service.save_profile(
                tournament_id, {"name": "Aberto"}, {"team_lineup_deadline": "31/02/2026"}, []
            )
        self.assertEqual("Prazo de escalação inválido.", str(contexto.exception))
