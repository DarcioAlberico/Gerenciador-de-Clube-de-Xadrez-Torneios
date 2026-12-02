"""Rodadas — gerar e prever rodada (B-6, divisão da view).

Inclui as saídas oferecidas quando o motor recusa (RGS-03): motor reserva,
encerrar sem pareamento legal. Os métodos continuam no app com o mesmo nome.
"""
from __future__ import annotations

from .state import (
    format_pairing_preview,
    needs_round_count_warning,
    recommended_rounds_for_players,
)


class RoundGenerationMixin:
    _recommended_rounds_for_players = staticmethod(recommended_rounds_for_players)

    def _confirm_short_tournament_round_count(self) -> bool:
        if getattr(self, "pairing_team_mode", False):
            return True
        if self.db.list_rounds(self.current_tournament_id):
            return True
        tournament = self.db.get_tournament(self.current_tournament_id)
        if not tournament:
            return True
        players_count = len(self.db.list_players(self.current_tournament_id, active_only=True))
        recommended_rounds = recommended_rounds_for_players(players_count)
        configured_rounds = int(tournament.get("rounds_count") or 0)
        if not needs_round_count_warning(
            players_count=players_count,
            configured_rounds=configured_rounds,
            has_rounds=False,  # já garantido acima
            team_mode=False,
        ):
            return True

        choice = self._confirm_or_cancel(
            "Rodadas abaixo do recomendado",
            "Este torneio tem {players_count} jogadores ativos.\n\n"
            "Para esse número de jogadores, o mínimo recomendado é {recommended_rounds} rodadas. "
            "O torneio está configurado com {configured_rounds} rodadas.\n\n"
            "Sim: continuar mesmo assim\n"
            "Não: abrir Config. Torneio para ajustar\n"
            "Cancelar: voltar sem gerar rodada".format(
                players_count=players_count,
                recommended_rounds=recommended_rounds,
                configured_rounds=configured_rounds,
            ),
        )
        if choice is None:
            return False
        if choice is False:
            self.show_tournament_settings()
            return False
        return True

    def _generate_round(self) -> None:
        # Permissão e confirmações ficam na thread da UI (abrem modal); só o
        # emparceiramento em si vai para background — antes ele congelava a
        # janela por segundos em torneios grandes (P1-3 / ESPEC_UI_UX §5.2).
        try:
            self.require_permission("tournament_write")
            if not self._confirm_short_tournament_round_count():
                return
            # MA-09: no limite de rodadas do modo amistoso, oferece mais uma.
            if not self.free_mode_offer_extra_round(self.current_tournament_id):
                return
        except Exception as exc:
            self._show_error(exc)
            return
        self._start_round_generation(self.current_tournament_id, reserve_engine=False)

    def _start_round_generation(
        self, tournament_id: int, *, reserve_engine: bool, forfeit_empty_teams: bool = False
    ) -> None:
        self._run_background(
            lambda: self.pairing_service.generate_next_round(
                tournament_id,
                reserve_engine=reserve_engine,
                forfeit_empty_teams=forfeit_empty_teams,
            ),
            on_success=lambda _result: self.show_pairings(),
            busy_message="Gerando emparceiramento...",
            busy_widget=getattr(self, "_generate_round_button", None),
            on_error=None if (reserve_engine or forfeit_empty_teams) else (
                lambda error: self._offer_round_way_out(tournament_id, error)
            ),
        )

    def _offer_round_way_out(self, tournament_id: int, error: Exception) -> bool:
        """A geração recusou com saída que é decisão do árbitro: pergunta qual.

        Recusa do Gacrux → motor reserva; equipe sem ninguém presente
        (EQ-02.4) → W.O. do confronto inteiro. Outro erro segue o caminho
        normal (``False``).
        """
        from src.services.pairing.round_search import NoLegalPairingError
        from src.services.pairing.team_swiss import TeamWithoutPlayersError
        from src.ui.components.dialogs import confirm_dialog

        if isinstance(error, NoLegalPairingError):
            # RG2-07b: o motor único não achou pareamento legal — mesma saída
            # do Gacrux sem pareamento legal (RG2-22).
            return self._offer_end_without_legal_pairing(tournament_id, error)
        if not isinstance(error, TeamWithoutPlayersError):
            return self._offer_reserve_engine(tournament_id, error)
        if confirm_dialog(
            self,
            "Equipe sem jogadores presentes",
            f"{error}\n\nConfirmar: a rodada sai com o W.O. do confronto inteiro. "
            "Cancelar: volte e registre o bye Z da equipe.",
            confirm_text="Confirmar o W.O.",
            cancel_text="Cancelar",
        ):
            self._start_round_generation(
                tournament_id, reserve_engine=False, forfeit_empty_teams=True
            )
        return True

    def _offer_reserve_engine(self, tournament_id: int, error: Exception) -> bool:
        """Recusa do Gacrux (RGS-03/19): pergunta se a rodada sai pelo motor reserva.

        Pontuação que o TRF não diz ou saída do motor que não confere: as duas
        são ``GacruxRefusal``. Devolve ``False`` para qualquer outro erro, que
        segue o caminho normal.
        """
        from src.services.pairing.gacrux_engine import GacruxRefusal
        from src.ui.components.dialogs import confirm_dialog

        if not isinstance(error, GacruxRefusal):
            return False
        if not error.offers_reserve:
            return self._offer_end_without_legal_pairing(tournament_id, error)
        if confirm_dialog(
            self,
            "Motor FIDE recusou a rodada",
            f"{error}\n\nA escolha fica registrada na auditoria do torneio.",
            confirm_text="Parear com o motor reserva",
            cancel_text="Cancelar",
        ):
            self._start_round_generation(tournament_id, reserve_engine=True)
        return True

    def _offer_end_without_legal_pairing(self, tournament_id: int, error: Exception) -> bool:
        """Sem pareamento legal (RG2-22): encerrar aqui ou voltar e rever as ausências."""
        from src.ui.components.dialogs import confirm_dialog

        if not confirm_dialog(
            self,
            "Não há pareamento legal",
            str(error),
            confirm_text="Encerrar o torneio aqui",
            cancel_text="Rever ausências",
        ):
            return True
        rodada = getattr(error, "round_number", None)
        try:
            self.pairing_service.end_tournament_early(
                tournament_id,
                f"Rodada {rodada}: não existe pareamento legal (C.04.1)."
                if rodada
                else "Não existe pareamento legal (C.04.1).",
            )
        except Exception as exc:
            self._show_error(exc)
            return True
        self.show_pairings()
        return True

    def _preview_next_round(self) -> None:
        tournament_id = self.current_tournament_id
        self._run_background(
            lambda: self.pairing_service.preview_next_round(tournament_id),
            on_success=lambda preview: self._show_info(self._format_pairing_preview(preview)),
            busy_message="Simulando emparceiramento...",
            busy_widget=getattr(self, "_preview_round_button", None),
        )

    _format_pairing_preview = staticmethod(format_pairing_preview)
