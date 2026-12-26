"""B-6: as telas que esperavam em ``tournaments/pages.py`` — a parte pura, sem janela.

Central do torneio, Equipes, árbitros do torneio e o ritmo viraram módulos com a
regra separada da tela (``*_state.py`` e o ``TeamsController``). Estes testes
cobram essa regra sem abrir janela; os de tela (``test_ui_layout``,
``test_ui_eq_tpn``, ``test_ui_rg2_32_ritmo``) seguem cobrindo o caminho do clique.
"""
from __future__ import annotations

import unittest
from typing import Any

from src.services.constants import AppError
from src.ui.screens.tournaments.central_state import period_text, summary_rows
from src.ui.screens.tournaments.referees_state import (
    ROLE_FOR_NEW,
    RefereeRegistration,
    assigned_rows,
    referee_options,
    registration_fields,
)
from src.ui.screens.tournaments.teams.controller import TeamsController
from src.ui.screens.tournaments.teams.state import (
    AssignmentForm,
    TeamForm,
    TeamsState,
    available_players,
    roster_row,
    team_columns,
    team_fields,
    team_row,
)
from src.ui.screens.tournaments.time_control_state import (
    DEFAULT_PRESET,
    compose_time_control,
    custom_option,
    menu_values,
    with_value,
)


class CentralTest(unittest.TestCase):
    def test_periodo(self) -> None:
        self.assertEqual("2026-11-01 a 2026-11-03", period_text({"start_date": "2026-11-01", "end_date": "2026-11-03"}))
        self.assertEqual("2026-11-01", period_text({"start_date": "2026-11-01"}))
        self.assertEqual("2026-11-03", period_text({"end_date": "2026-11-03 "}))
        self.assertEqual("Não informado", period_text({}))

    def test_resumo_individual_e_por_equipes(self) -> None:
        torneio = {"competition_type": "individual", "status": "Em andamento", "rounds_count": 7}
        individual = dict(summary_rows(torneio, rounds_generated=2, players=12, settings={}))
        self.assertEqual("Individual", individual["Formato"])
        self.assertEqual("Não informado", individual["Local"])
        self.assertEqual("2 geradas de 7", individual["Rodadas"])
        self.assertEqual("12", individual["Jogadores"])
        self.assertEqual("Livre/Escolar", individual["Perfil"])
        self.assertNotIn("Equipes", individual)

        equipes = dict(summary_rows({**torneio, "competition_type": "team"}, rounds_generated=0, players=8,
                                    settings={"tournament_profile": "fide"}, teams=2))  # fmt: skip
        self.assertEqual(("Equipes", "FIDE-rated", "2"), (equipes["Formato"], equipes["Perfil"], equipes["Equipes"]))

    def test_modo_nao_se_confunde_com_perfil(self) -> None:
        """MA-12: torneio oficial com perfil "Livre/Escolar" mostra o modo certo."""
        linhas = dict(summary_rows({"rounds_count": 1}, rounds_generated=0, players=0, settings={}))
        self.assertIn("Modo", linhas)
        self.assertNotEqual(linhas["Perfil"], linhas["Modo"])


class RitmoTest(unittest.TestCase):
    def test_menu_e_valor_novo_no_topo_sem_repetir(self) -> None:
        valores = menu_values()
        self.assertEqual(DEFAULT_PRESET, valores[0])
        self.assertEqual(custom_option(), valores[-1])
        self.assertEqual(["5 min", *valores], with_value(valores, "5 min"))
        self.assertEqual(valores, with_value(valores, "10 min"))  # já existe
        self.assertEqual(valores, with_value(valores, custom_option()))  # nunca o "Personalizado..."
        self.assertEqual(valores, with_value(valores, ""))

    def test_compor(self) -> None:
        self.assertEqual("15 min + 10 s", compose_time_control(" 15 ", "10"))
        with self.assertRaisesRegex(AppError, "O tempo base precisa ser um número inteiro"):
            compose_time_control("abc", "")
        with self.assertRaisesRegex(AppError, "Informe os lances do 1º período"):
            compose_time_control("90", "30", multiple=True, moves_1="", time_2="30")


class ArbitrosDoTorneioTest(unittest.TestCase):
    def test_cadastro_exige_nome_e_limpa_espacos(self) -> None:
        self.assertEqual("Nome do árbitro é obrigatório.", RefereeRegistration(name="   ").validation_error())
        cadastro = RefereeRegistration(name="  Ana  ", email=" ana@x ", category="AF")
        self.assertIsNone(cadastro.validation_error())
        self.assertEqual(
            {"name": "Ana", "email": "ana@x", "category": "AF", "active": 1},
            {k: v for k, v in cadastro.payload().items() if k in ("name", "email", "category", "active")},
        )
        self.assertEqual(ROLE_FOR_NEW, cadastro.role)
        self.assertNotIn("role", cadastro.payload())  # o papel vai no vínculo, não no cadastro

    def test_opcoes_e_linhas(self) -> None:
        self.assertEqual({"Ana (AN)": 3}, referee_options([{"id": 3, "name": "Ana", "category": "AN"}]))
        self.assertEqual(
            [(3, "Ana", "Diretor", "AN")],
            assigned_rows([{"referee_id": 3, "name": "Ana", "role": "Diretor", "category": "AN"}]),
        )
        self.assertEqual("name", registration_fields()[0][0])


class EquipesEstadoTest(unittest.TestCase):
    JOGADORES = [
        {"id": 1, "name": "Ana", "rating": 1800, "club": "A", "player_status": "active"},
        {"id": 2, "name": "Bia", "rating": 1700, "club": "", "player_status": "active"},
        {"id": 3, "name": "Caio", "rating": 1600, "club": "B", "player_status": "withdrawn"},
        {"id": 4, "name": "Davi", "rating": 0, "club": "B", "player_status": "active"},
    ]

    def test_disponiveis_pula_escalados_e_inativos(self) -> None:
        opcoes = available_players(self.JOGADORES, assigned_ids={4})
        self.assertEqual([1, 2], list(opcoes.values()))
        self.assertIn("2 - Bia (1700) - Sem clube", opcoes)

    def test_jogador_em_edicao_aparece_mesmo_escalado_ou_inativo(self) -> None:
        self.assertEqual([1, 2, 4], list(available_players(self.JOGADORES, assigned_ids={4}, current_player_id=4).values()))
        self.assertIn(3, available_players(self.JOGADORES, assigned_ids=set(), current_player_id=3).values())

    def test_formulario_da_equipe(self) -> None:
        self.assertEqual(0, TeamForm(name="X", active=False).payload()["active"])
        form = TeamForm.from_team({"name": "Equipe A", "club": None, "captain": "Rui", "active": 1})
        self.assertEqual(("Equipe A", "", "Rui", True), (form.name, form.club, form.captain, form.active))
        self.assertEqual(["name", "club", "captain", "notes"], [chave for chave, _ in team_fields()])

    def test_trocar_de_equipe_desfaz_a_selecao_da_escalacao(self) -> None:
        estado = TeamsState(team_id=1, assignment_id=9)
        estado.select_team(2)
        self.assertEqual((2, None), (estado.team_id, estado.assignment_id))

    def test_linhas(self) -> None:
        self.assertEqual("Inativa", team_row({"id": 1, "name": "X", "active": 0})[-1])
        self.assertEqual(8, len(team_row({"id": 1, "name": "X", "active": 1})))
        self.assertEqual(len(team_columns()), len(team_row({"id": 1, "name": "X"})))
        linha = roster_row({"id": 5, "role": "reserve", "player_name": "Ana", "player_status": "withdrawn"})
        self.assertEqual(("Reserva", "Ana", "Desistente"), (linha[2], linha[3], linha[6]))


class _Banco:
    def __init__(self) -> None:
        self.teams = [
            {"id": 10, "tournament_id": 1, "name": "Alfa", "pairing_number": 2, "active": 1},
            {"id": 11, "tournament_id": 1, "name": "Beta", "pairing_number": 1, "active": 1},
            {"id": 12, "tournament_id": 1, "name": "Gama", "pairing_number": None, "active": 0},
        ]
        self.team_players = {10: [{"player_id": 1}], 11: [], 12: [{"player_id": 2}]}
        self.players = EquipesEstadoTest.JOGADORES

    def list_teams(self, _tid: int, active_only: bool = True) -> list[dict[str, Any]]:
        return self.teams

    def list_team_players(self, team_id: int, active_only: bool = True) -> list[dict[str, Any]]:
        return self.team_players[team_id]

    def list_players(self, _tid: int, active_only: bool = True) -> list[dict[str, Any]]:
        return self.players

    def get_team(self, team_id: int) -> dict[str, Any] | None:
        return next((t for t in self.teams if t["id"] == team_id), None)

    def get_latest_round(self, _tid: int) -> dict[str, Any]:
        return {"number": 1, "status": "closed"}  # os TPN acima são os gravados por ela


class _Servico:
    def __init__(self) -> None:
        self.chamadas: list[tuple[Any, ...]] = []

    def __getattr__(self, nome: str):
        return lambda *args, **kwargs: self.chamadas.append((nome, args, kwargs)) or 99


class EquipesControladorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.servico = _Servico()
        self.controller = TeamsController(_Banco(), self.servico, tournament_id=1)

    def test_escalados_em_qualquer_equipe_ficam_de_fora(self) -> None:
        self.assertEqual({1, 2}, self.controller.assigned_player_ids())
        self.assertEqual([4], list(self.controller.player_options().values()))  # 3 é desistente

    def test_acoes_exigem_selecao(self) -> None:
        with self.assertRaisesRegex(AppError, "Selecione uma equipe"):
            self.controller.update_team(None, TeamForm(name="X"))
        with self.assertRaisesRegex(AppError, "Selecione um jogador da equipe"):
            self.controller.remove_assignment(None)
        with self.assertRaisesRegex(AppError, "Não há jogador disponível"):
            self.controller.add_player(10, AssignmentForm(player_id=None))
        self.assertEqual([], self.servico.chamadas)

    def test_escalacao_vai_ao_servico_com_a_funcao_em_codigo(self) -> None:
        self.controller.add_player(10, AssignmentForm(player_id=4, board="2", role="reserve"))
        self.assertEqual(("add_player", (10, 4, "2", "reserve"), {}), self.servico.chamadas[-1])

    def test_opcoes_de_tpn_em_ordem_e_sem_a_propria(self) -> None:
        equipe, outras = self.controller.tpn_swap_options(10)
        self.assertEqual("Alfa", equipe["name"])
        self.assertEqual({"TPN 1 - Beta": 11}, outras)  # Gama não tem TPN

    def test_tpn_sem_numero_ou_sem_par(self) -> None:
        with self.assertRaisesRegex(AppError, "atribuído na geração da 1ª rodada"):
            self.controller.tpn_swap_options(12)
        self.controller.db.teams = self.controller.db.teams[:1]
        with self.assertRaisesRegex(AppError, "Não há outra equipe com TPN"):
            self.controller.tpn_swap_options(10)

    def test_motivo_do_tpn(self) -> None:
        self.assertTrue(self.controller.tpn_reason_error(""))
        self.assertEqual("", self.controller.tpn_reason_error("Rating errado na inscrição"))


if __name__ == "__main__":
    unittest.main()
