"""Trocas na mesa: inverter cores e substituir jogador (B-6).

Três ações que só o árbitro faz, e sempre com a rodada já gerada: inverter as
cores de uma mesa e trocar quem joga nela — no individual e por equipes.

Ficam juntas porque compartilham a pergunta difícil: **quem pode entrar no
lugar de quem**. Por equipes a resposta é mais estreita (só alguém da mesma
equipe), e é por isso que são dois diálogos e não um com uma bandeira.
"""
from __future__ import annotations

from typing import Any

from src.services.pairing.pairing_check import manual_adjustment_reason_error

from ...components import Dialog, FormStack, actions_bar, reason_dialog
from ...components.search_combo import SearchCombo
from ...support import AppError, player_pairing_name

# Os seletores de jogador das trocas buscam pelo que se digita (RG2-36.5), como
# os do painel (RGS-23): num aberto de 100 inscritos, rolar a lista inteira
# para achar o substituto era o atrito.
PLAYER_FIELD_WIDTH = 360


def _player_field(pilha: FormStack, label: str, options: list[str]) -> SearchCombo:
    return pilha.field(
        label,
        lambda caixa: SearchCombo(caixa, options, width=PLAYER_FIELD_WIDTH),
        help_text="Digite parte do nome para filtrar; Enter escolhe.",
    )


def _chosen_player(campo: SearchCombo, player_map: dict[str, int]) -> int:
    escolhido = campo.resolved()
    if not escolhido:
        raise AppError("Escolha o jogador que entra: nenhum nome da lista casa com o digitado.")
    campo.set(escolhido)
    return player_map[escolhido]


class BoardSwapActions:
    """As trocas de cor e de jogador, montadas sobre o host."""

    def __init__(self, host: Any) -> None:
        self.host = host

    def swap_colors(self) -> None:
        host = self.host
        try:
            host.require_permission("tournament_write")
            if getattr(host, "pairing_team_mode", False):
                team_board_id = host._selected_pairing_id()
                if not team_board_id:
                    raise AppError("Selecione um tabuleiro.")
                if not host.current_round_id:
                    raise AppError("Selecione uma rodada.")
                host.pairing_service.swap_team_board_colors(
                    host.current_tournament_id,
                    host.current_round_id,
                    team_board_id,
                )
                host._load_selected_round_pairings()
                return
            pairing_id = host._selected_pairing_id()
            if not pairing_id:
                raise AppError("Selecione uma mesa.")
            if not host.current_round_id:
                raise AppError("Selecione uma rodada.")
            # RGS-16 (FIDE C.04.2): inverter as cores é ajuste manual — pede
            # motivo, com a mesma regra que o serviço aplica.
            motivo = reason_dialog(
                host,
                "Trocar cores",
                "Inverter as cores altera o emparceiramento: a troca é comparada "
                "com o holandês FIDE e fica registrada na auditoria.\n\n"
                "Por que as cores desta mesa precisam ser trocadas?",
                validate=manual_adjustment_reason_error,
                confirm_text="Trocar cores",
            )
            if motivo is None:
                return
            # Passa pelo serviço (PAR-04): a checagem de rodada fechada e a
            # trilha de auditoria moram lá, junto com o caminho de equipes.
            host.pairing_service.swap_pairing_colors(
                host.current_tournament_id,
                host.current_round_id,
                pairing_id,
                reason=motivo,
            )
            host._load_selected_round_pairings()
        except Exception as exc:
            host._show_error(exc)

    def open_player_swap(self) -> Any:
        """O diálogo de troca (devolvido para quem quer dirigi-lo, como o teste)."""
        host = self.host
        try:
            host.require_permission("tournament_write")
            if getattr(host, "pairing_team_mode", False):
                return self.open_team_player_swap()
            if not host.current_round_id:
                raise AppError("Selecione uma rodada.")
            pairing = host._selected_pairing()
            if not pairing:
                raise AppError("Selecione uma mesa.")

            players = host.db.list_players(host.current_tournament_id, active_only=True)
            if not players:
                raise AppError("Não há jogadores ativos para trocar.")

            player_options = [
                f"{player['id']} - {player_pairing_name(player)} ({player['rating']})"
                for player in players
            ]
            player_map = {option: int(option.split(" ", maxsplit=1)[0]) for option in player_options}
            slot_options = ["Brancas"]
            if not pairing["is_bye"]:
                slot_options.append("Pretas")

            # `host`, não `self`: `self` aqui e o objeto de ações, não a janela.
            # O `Dialog` e um CTkToplevel — com um pai que não é widget ele nem
            # abre. Mesmo defeito que a extração da B-6 achou no `qr.py`.
            dialog = Dialog(host, "Trocar jogador", size=(460, 440), resizable=False)
            pilha = FormStack(dialog)
            pilha.section(
                f"Mesa {pairing['board_number']}: "
                f"{pairing['white_display_name']} x "
                f"{pairing['black_display_name']}"
            )
            slot_option = pilha.select("Lado a trocar", slot_options)
            player_option = _player_field(pilha, "Jogador", player_options)
            # RGS-16 (FIDE C.04.2): alteração manual do pareamento é registrada
            # com motivo; o serviço recusa o ajuste sem ele.
            reason_entry = pilha.text(
                "Motivo do ajuste",
                placeholder="Obrigatório — fica na auditoria",
                help_text="A troca é comparada com o holandês FIDE e a diferença fica registrada.",
            )

            def apply_swap() -> None:
                try:
                    color = "white" if slot_option.get() == "Brancas" else "black"
                    replacement_id = _chosen_player(player_option, player_map)
                    host.pairing_service.adjust_pairing_player(
                        host.current_tournament_id,
                        host.current_round_id,
                        pairing["id"],
                        color,
                        replacement_id,
                        reason=reason_entry.get(),
                    )
                    dialog.close()
                    host._load_selected_round_pairings()
                except Exception as exc:
                    host._show_error(exc)

            actions_bar(dialog, primary=("Aplicar", apply_swap), close_text="Cancelar")
            dialog.player_option = player_option
            dialog.reason_entry = reason_entry
            dialog.apply = apply_swap
            return dialog
        except Exception as exc:
            host._show_error(exc)
        return None

    def open_team_player_swap(self) -> Any:
        host = self.host
        try:
            host.require_permission("tournament_write")
            if not host.current_round_id:
                raise AppError("Selecione uma rodada.")
            board = host._selected_pairing()
            if not board:
                raise AppError("Selecione um tabuleiro.")

            players = host.db.list_players(host.current_tournament_id, active_only=True)
            if not players:
                raise AppError("Não há jogadores ativos para trocar.")

            player_options = []
            player_map: dict[str, int] = {}
            for player in players:
                team_assignment = host.db.get_team_player_by_player(int(player["id"]))
                team_name = team_assignment.get("team_name", "Sem equipe") if team_assignment else "Sem equipe"
                option = f"{player['id']} - {player_pairing_name(player)} ({player['rating']}) - {team_name}"
                player_options.append(option)
                player_map[option] = int(player["id"])

            dialog = Dialog(host, "Trocar jogador por equipes", size=(520, 440), resizable=False)
            pilha = FormStack(dialog)
            pilha.section(
                f"Match {board.get('team_match_id', '')} - Tab. {board['board_number']}: "
                f"{board.get('white_display_name', '')} x {board.get('black_display_name', '')}"
            )
            slot_option = pilha.select("Lado a trocar", ["Brancas", "Pretas"])
            player_option = _player_field(pilha, "Jogador da mesma equipe", player_options)
            # RGS-16 (FIDE C.04.2) também por equipes (RG2-36.5): a substituição
            # é ajuste manual do emparceiramento e fica com motivo na trilha.
            reason_entry = pilha.text(
                "Motivo da substituição",
                placeholder="Obrigatório — fica na auditoria",
            )

            def apply_swap() -> None:
                try:
                    color = "white" if slot_option.get() == "Brancas" else "black"
                    replacement_id = _chosen_player(player_option, player_map)
                    host.pairing_service.adjust_team_board_player(
                        host.current_tournament_id,
                        host.current_round_id,
                        int(board["id"]),
                        color,
                        replacement_id,
                        reason=reason_entry.get(),
                    )
                    dialog.close()
                    host._load_selected_round_pairings()
                except Exception as exc:
                    host._show_error(exc)

            actions_bar(dialog, primary=("Aplicar", apply_swap), close_text="Cancelar")
            dialog.player_option = player_option
            dialog.reason_entry = reason_entry
            dialog.apply = apply_swap
            return dialog
        except Exception as exc:
            host._show_error(exc)
        return None
