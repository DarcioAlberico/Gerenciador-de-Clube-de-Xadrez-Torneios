"""Salvar ajustes e duplicar torneio: nulo não vira "None", e a cópia leva a agenda inteira."""
from __future__ import annotations

from tests.support.core_service_base import CoreServiceTestCase


class SalvarAjustesTest(CoreServiceTestCase):
    def _salvo(self, **ajustes: object) -> dict:
        self.db.save_tournament_settings(self.tournament_id, ajustes)
        return self.db.get_tournament_settings(self.tournament_id)

    def test_texto_nulo_no_banco_continua_vazio_ao_salvar_outro_campo(self) -> None:
        with self.db.connect() as conexao:
            conexao.execute("UPDATE tournament_settings SET director = NULL, website = NULL")
        salvo = self._salvo(organizer="Clube")
        self.assertEqual("Clube", salvo["organizer"])
        self.assertFalse(salvo["director"])
        self.assertFalse(salvo["website"])

    def test_nulo_recebido_vale_o_padrao_da_coluna(self) -> None:
        esperado = {
            "director": "", "initial_order": "rating", "tournament_type": "real", "tournament_profile": "free",
            "pairing_method": "swiss", "acceleration_method": "none", "prize_policy": "best_only",
            "prize_tie_split": "equal", "team_standing_primary": "match_points",
            "team_standing_secondary": "game_points", "team_board_order_policy": "fixed",
            "team_reserve_policy": "same_team", "team_boards_count": 4, "team_match_win_points": 2.0,
            "team_match_draw_points": 1.0, "team_match_loss_points": 0.0, "late_entry_points": 0.0, "archived": 0,
        }
        for valor in (None, ""):
            with self.subTest(valor=valor):
                salvo = self._salvo(**dict.fromkeys(esperado, valor))
                self.assertEqual(esperado, {chave: salvo[chave] for chave in esperado})

    def test_so_muda_o_que_veio(self) -> None:
        self._salvo(organizer="A", late_tolerance_minutes=15, team_match_draw_points=0, initial_color="w")
        salvo = self._salvo(director=" B ", chave_desconhecida="x")
        self.assertEqual(
            ("A", "B", 15, 0.0, "W"),
            tuple(salvo[c] for c in (
                "organizer", "director", "late_tolerance_minutes", "team_match_draw_points", "initial_color",
            )),
        )


class DuplicarAgendaTest(CoreServiceTestCase):
    def test_agenda_premios_e_colunas_de_relatorio_vem_inteiros(self) -> None:
        origem = self.tournament_id
        with self.db.connect() as conexao:
            conexao.execute("DELETE FROM round_schedule WHERE tournament_id = ?", (origem,))
            conexao.executemany(
                "INSERT INTO round_schedule (tournament_id, round_number, date, time, venue, time_control,"
                " rest_day, updated_at) VALUES (?, ?, ?, '14:00', ?, '90+30', ?, 'velho')",
                [(origem, 1, "2026-01-01", "Sala A", 0), (origem, 2, "2026-01-02", "", 1)],
            )
            conexao.execute(
                "INSERT INTO report_layouts (tournament_id, report_key, columns_json, updated_at)"
                " VALUES (?, 'standings', '[\"name\"]', 'velho')",
                (origem,),
            )
        self.db.replace_tournament_prizes(
            origem, [{"kind": "overall", "label": "1º", "rank_from": 1, "rank_to": 2, "amount": 80.5, "cumulative": 1}]
        )
        copia = self.tournament_service.duplicate_tournament(origem, "Nova")
        for tabela in ("round_schedule", "tournament_prizes", "report_layouts"):
            with self.subTest(tabela=tabela):
                linhas = [self._linhas(tabela, torneio) for torneio in (origem, copia)]
                self.assertTrue(linhas[0])
                self.assertEqual(*linhas)

    def _linhas(self, tabela: str, torneio: int) -> list[dict]:
        proprias = {"id", "tournament_id", "created_at", "updated_at"}
        with self.db.connect() as conexao:
            linhas = conexao.execute(f"SELECT * FROM {tabela} WHERE tournament_id = ? ORDER BY id", (torneio,))
            return [{c: v for c, v in dict(linha).items() if c not in proprias} for linha in linhas.fetchall()]
