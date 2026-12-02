"""Rodadas — as portas para os módulos de ação (B-6, divisão da view).

Chamada inicial, exportações, correção, QR, trocas na mesa, mata-mata e
projetor já moravam em módulo próprio; o que sobrava na view eram os métodos
do app que os abrem. Ficam aqui, juntos, para a view não ser um índice.
"""
from __future__ import annotations

from ...support import (
    AppError,
    pairing_player_name,
    player_pairing_name,
)
from .correction import ResultCorrectionActions
from .exports import RoundExportActions
from .initial_call import InitialCallSection
from .knockout import KnockoutActions
from .projector import ProjectorWindow
from .qr import QrResultActions
from .swaps import BoardSwapActions


class RoundDelegatesMixin:
    # ---- Chamada inicial: ponte para a seção (B-6) ------------------------- #

    def _initial_call(self) -> InitialCallSection:
        """A seção da chamada inicial em exibição, ou uma nova se não houver.

        Delegadores finos e não repasse automático: o teste de janela chama
        `app._load_initial_players()` e `app.initial_players_tree` — o contrato
        externo da tela não muda porque o interior foi reorganizado.
        """
        secao = getattr(self, "_initial_call_section", None)
        if secao is None:
            secao = InitialCallSection(self)
            self._initial_call_section = secao
        return secao

    def _load_initial_players(self) -> None:
        self._initial_call().reload()

    def _export_initial_player_list(self) -> None:
        self._initial_call().export_list()

    def _print_initial_player_list(self) -> None:
        self._initial_call().print_list()

    # ---- Exportações da rodada: ponte para o módulo (B-6) ------------------ #

    def _round_exports(self) -> RoundExportActions:
        return RoundExportActions(self)

    def _require_current_round(self) -> int:
        return self._round_exports().require_round()

    def _export_current_round_pairings(self) -> None:
        self._round_exports().export_pairings()

    def _print_current_round_pairings(self) -> None:
        self._round_exports().print_pairings()

    def _export_current_round_scoresheets(self) -> None:
        self._round_exports().export_scoresheets()

    def _print_current_round_scoresheets(self) -> None:
        self._round_exports().print_scoresheets()

    def _export_table_cards(self) -> None:
        self._round_exports().export_table_cards()

    # ---- "Corrigir resultado…" na mesa (RGS-20) ---------------------------- #

    def _result_corrections(self) -> ResultCorrectionActions:
        return ResultCorrectionActions(self)

    # ---- Resultado por QR: ponte para o módulo (B-6) ----------------------- #

    def _qr_actions(self) -> QrResultActions:
        return QrResultActions(self)

    def _show_selected_pairing_qr_link(self) -> None:
        self._qr_actions().show_link()

    def _start_qr_result_server(self) -> None:
        self._qr_actions().start_server()

    def _approve_qr_submission(self, submission_id: int) -> None:
        self._qr_actions().approve(submission_id)

    def _reject_qr_submission(self, submission_id: int) -> bool:
        return self._qr_actions().reject(submission_id)

    def _open_qr_submissions_queue(self) -> None:
        self._qr_actions().open_queue()

    # ---- Trocas na mesa: ponte para o módulo (B-6) -------------------------- #

    def _board_swaps(self) -> BoardSwapActions:
        return BoardSwapActions(self)

    def _swap_selected_colors(self) -> None:
        self._board_swaps().swap_colors()

    def _open_player_swap_dialog(self) -> None:
        self._board_swaps().open_player_swap()

    def _open_team_player_swap_dialog(self) -> None:
        self._board_swaps().open_team_player_swap()

    # ---- Mata-mata: avanço registrado e chave (PAR-03) ---------------------- #

    def _knockout_actions(self) -> KnockoutActions:
        return KnockoutActions(self)

    def _open_knockout_advancement_dialog(self) -> None:
        self._knockout_actions().open_advancement()

    def _show_knockout_bracket(self) -> None:
        self._knockout_actions().show_bracket()

    def _projector_rows(self) -> list[dict[str, str]]:
        """As mesas da rodada no formato que a projeção mostra.

        Lê o banco e devolve dado plano; quem desenha e o
        [`ProjectorWindow`](pairing_results/projector.py). No modo equipes cada
        tabuleiro vira uma linha, com o nome da equipe ao lado do jogador —
        na parede, "Silva" sem a equipe não diz de quem e o ponto.
        """
        if not self.current_round_id:
            return []
        linhas: list[dict[str, str]] = []
        if getattr(self, "pairing_team_mode", False):
            for match in self.db.list_team_matches_for_round(self.current_round_id):
                if match["is_bye"]:
                    linhas.append(
                        {
                            "board": f"M{match['match_number']}",
                            "white": match["white_team_name"],
                            "black": "BYE",
                        }
                    )
                    continue
                for board in self.db.list_team_boards(int(match["id"])):
                    branco = player_pairing_name(
                        {
                            "name": board.get("white_player_name"),
                            "surname": board.get("white_player_surname"),
                            "given_name": board.get("white_player_given_name"),
                        }
                    )
                    preto = player_pairing_name(
                        {
                            "name": board.get("black_player_name"),
                            "surname": board.get("black_player_surname"),
                            "given_name": board.get("black_player_given_name"),
                        }
                    )
                    linhas.append(
                        {
                            "board": f"M{match['match_number']} T{board['board_number']}",
                            "white": f"{branco} ({match['white_team_name']})",
                            "black": f"{preto} ({match['black_team_name']})",
                        }
                    )
        else:
            for pairing in self.db.get_pairings_for_round(self.current_round_id):
                linhas.append(
                    {
                        "board": str(pairing["board_number"]),
                        "white": pairing_player_name(pairing, "white"),
                        "black": "BYE" if pairing["is_bye"] else pairing_player_name(pairing, "black"),
                    }
                )
        return linhas

    def _open_projector_mode(self) -> ProjectorWindow | None:
        """Abre o Modo Projetor. Devolve a janela — o smoke a fecha depois."""
        try:
            if not self.current_round_id:
                raise AppError("Selecione uma rodada primeiro.")
            linhas = self._projector_rows()
            if not linhas:
                raise AppError("Não há emparceiramentos nesta rodada para exibir.")
        except Exception as exc:
            self._show_error(exc)
            return None
        return ProjectorWindow(self, linhas)
