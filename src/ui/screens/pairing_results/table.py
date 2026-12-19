"""Rodadas — a tabela de mesas (B-6, divisão da view): carregar, marcar estado, selecionar.

Saiu da ``view.py`` de Rodadas (1.682 linhas) junto com os outros quatro
sub-mixins; os métodos continuam no app com o mesmo nome — os testes os
chamam direto.
"""
from __future__ import annotations

import tkinter

from ...support import (
    RESULT_STATE_COLORS,
    THEME_RESULT_BYE,
    THEME_RESULT_DRAW,
    THEME_RESULT_WIN,
    THEME_TREE_EVEN,
    THEME_TREE_ODD,
    Any,
    pairing_player_name,
    pick,
    player_pairing_name,
    round_option_label,
    ttk,
)
from .state import (
    RESULT_COLUMN_INDEX,
    RESULT_SHORTCUTS,
    allowed_results,
    first_pending_index,
    individual_result_state,
    result_state_tag,
    team_board_result_state,
)

# Onde as teclas são do campo, e não da tela (RGS-21). O foco do CTkEntry e do
# CTkTextbox cai no Entry/Text de dentro deles.
_CAIXAS_DE_TEXTO = (tkinter.Entry, tkinter.Text, tkinter.Spinbox, ttk.Entry)


class RoundTableMixin:
    def _load_round_options(self) -> None:
        # Fechar rodada pelo painel chega aqui com a tela de Rodadas já
        # desmontada: o atributo sobra, o widget não.
        if not hasattr(self, "round_option") or not self.round_option.winfo_exists():
            return
        rounds = self.db.list_rounds(self.current_tournament_id)
        self.round_option_map = {}
        if not rounds:
            self.current_round_id = None
            self.round_option.configure(values=["Sem rodadas"])
            self.round_option.set("Sem rodadas")
            self.pairing_row_map = {}
            self.pairing_detail_map = {}
            if hasattr(self, "pairing_tree"):
                self.pairing_tree.delete(*self.pairing_tree.get_children())
            return

        values = []
        for round_data in rounds:
            label = round_option_label(round_data)
            values.append(label)
            self.round_option_map[label] = round_data["id"]

        self.round_option.configure(values=values)
        first = values[0]
        self.round_option.set(first)
        self.current_round_id = self.round_option_map[first]
        self._load_selected_round_pairings()

    def _load_selected_round_pairings(self) -> None:
        if not hasattr(self, "pairing_tree"):
            return
        selected_label = self.round_option.get()
        self.current_round_id = self.round_option_map.get(selected_label)
        self.pairing_tree.delete(*self.pairing_tree.get_children())
        self.pairing_row_map = {}
        self.pairing_detail_map = {}
        self._refresh_round_progress()
        if not self.current_round_id:
            return
        if getattr(self, "pairing_team_mode", False):
            self._load_selected_team_round()
            return
        self._show_round_notices()
        pairings = self.db.get_pairings_for_round(self.current_round_id)
        submissions_by_pairing, corrected_pairing_ids, _corrected_team_board_ids = self._result_state_context()
        for row_index, pairing in enumerate(pairings):
            white_name = pairing_player_name(pairing, "white")
            black_name = "BYE" if pairing["is_bye"] else pairing_player_name(pairing, "black")
            state = self._individual_result_state(pairing, submissions_by_pairing, corrected_pairing_ids)
            result_val = str(pairing["result"] or "")
            zebra = "oddrow" if row_index % 2 == 0 else "evenrow"
            item_id = self.pairing_tree.insert(
                "",
                "end",
                values=(
                    pairing["board_number"],
                    white_name,
                    pairing["white_rating"],
                    result_val,
                    state,
                    black_name,
                    "" if pairing["is_bye"] else pairing["black_rating"],
                ),
                tags=(self._result_state_tag(state), zebra),
            )
            self.pairing_row_map[item_id] = pairing["id"]
            self.pairing_detail_map[item_id] = {
                **pairing,
                "row_type": "individual_pairing",
                "white_display_name": white_name,
                "black_display_name": black_name,
                "result_state": state,
            }
        self._select_first_pending_pairing()

    def _show_round_notices(self) -> None:
        """Motor reserva / divergência do holandês da rodada exibida (RGS-16/18)."""
        label = getattr(self, "_round_notice_label", None)
        if label is None or not label.winfo_exists():
            return
        avisos = self.pairing_service.round_pairing_notices(
            int(self.current_tournament_id), int(self.current_round_id)
        )
        if not avisos:
            label.configure(text="")
            label.grid_remove()
            return
        label.configure(text="\n".join(f"⚠ {aviso}" for aviso in avisos))
        label.grid(row=2, column=0, sticky="ew", pady=(8, 0))

    def _load_selected_team_round(self) -> None:
        if not self.current_round_id:
            return
        matches = self.db.list_team_matches_for_round(self.current_round_id)
        _submissions_by_pairing, _corrected_pairing_ids, corrected_team_board_ids = self._result_state_context()
        for match in matches:
            black_team_name = "BYE" if match["is_bye"] else str(match.get("black_team_name") or "")
            match_result = ""
            if match.get("result"):
                match_result = str(match["result"])
                if match["result"] != "BYE":
                    match_result = (
                        f"{match['white_game_points']}-{match['black_game_points']} "
                        f"({match['white_match_points']}-{match['black_match_points']})"
                    )
            if match["is_bye"]:
                item_id = self.pairing_tree.insert(
                    "",
                    "end",
                    values=(
                        match["match_number"],
                        match["white_team_name"],
                        "BYE",
                        black_team_name,
                        "",
                        "",
                        "BYE",
                        "bloqueado" if match.get("round_status") == "closed" else "registrado",
                        "",
                    ),
                    tags=(self._result_state_tag("bloqueado" if match.get("round_status") == "closed" else "registrado"),),
                )
                self.pairing_detail_map[item_id] = {**match, "row_type": "team_bye"}
                continue

            for board in self.db.list_team_boards(int(match["id"])):
                white_name = player_pairing_name(
                    {
                        "name": board.get("white_player_name"),
                        "surname": board.get("white_player_surname"),
                        "given_name": board.get("white_player_given_name"),
                    }
                )
                black_name = player_pairing_name(
                    {
                        "name": board.get("black_player_name"),
                        "surname": board.get("black_player_surname"),
                        "given_name": board.get("black_player_given_name"),
                    }
                )
                state = self._team_board_result_state(board, corrected_team_board_ids, str(match.get("round_status") or ""))
                item_id = self.pairing_tree.insert(
                    "",
                    "end",
                    values=(
                        match["match_number"],
                        match["white_team_name"],
                        match_result,
                        black_team_name,
                        board["board_number"],
                        white_name,
                        board["result"],
                        state,
                        black_name,
                    ),
                    tags=(self._result_state_tag(state),),
                )
                self.pairing_row_map[item_id] = int(board["id"])
                self.pairing_detail_map[item_id] = {
                    **board,
                    "row_type": "team_board",
                    "team_match_id": int(match["id"]),
                    "white_team_name": match["white_team_name"],
                    "black_team_name": black_team_name,
                    "white_display_name": white_name,
                    "black_display_name": black_name,
                    "result_state": state,
                }
        self._select_first_pending_pairing()

    def _result_state_context(self) -> tuple[dict[int, dict[str, Any]], set[int], set[int]]:
        tournament_id = int(self.current_tournament_id)
        submissions_by_pairing: dict[int, dict[str, Any]] = {}
        for submission in self.db.list_result_submissions(tournament_id=tournament_id, limit=5000):
            pairing_id = int(submission["pairing_id"])
            if pairing_id not in submissions_by_pairing:
                submissions_by_pairing[pairing_id] = submission
        corrected_pairing_ids = {
            int(event["entity_id"])
            for event in self.db.list_audit_events(
                tournament_id,
                action="result_corrected",
                entity_type="pairing",
                limit=5000,
            )
            if event.get("entity_id") is not None
        }
        corrected_team_board_ids = {
            int(event["entity_id"])
            for event in self.db.list_audit_events(
                tournament_id,
                action="team_result_corrected",
                entity_type="team_board",
                limit=5000,
            )
            if event.get("entity_id") is not None
        }
        return submissions_by_pairing, corrected_pairing_ids, corrected_team_board_ids

    # Em que estado esta um resultado e dado puro (B-6): mora em
    # [`state`](pairing_results/state.py), com teste em milissegundos. Aqui
    # ficam só os nomes que a tela já usava.
    _individual_result_state = staticmethod(individual_result_state)
    _team_board_result_state = staticmethod(team_board_result_state)
    _result_state_tag = staticmethod(result_state_tag)

    @staticmethod
    def _configure_result_state_tags(tree: ttk.Treeview) -> None:
        """Pinta as tags da tabela na aparência atual.

        As cores vem de RESULT_STATE_COLORS (theme.py) e passam por pick(): o
        ttk aceita uma cor só, e antes isto era um bloco de literais de modo
        escuro — no tema claro a tabela ficava escura no meio da tela clara.
        """
        import platform
        familia = "Segoe UI" if platform.system() == "Windows" else "Helvetica"
        _bold = (familia, 10, "bold")
        _normal = (familia, 10)

        # Linhas alternadas (zebra)
        tree.tag_configure("oddrow", background=pick(THEME_TREE_ODD), font=_normal)
        tree.tag_configure("evenrow", background=pick(THEME_TREE_EVEN), font=_normal)

        # Estados do resultado — negrito, menos o "vazio" e o "anulado"
        for estado, (texto, fundo) in RESULT_STATE_COLORS.items():
            opcoes = {
                "foreground": pick(texto),
                "font": _normal if estado in ("vazio", "anulado") else _bold,
            }
            if fundo is not None:
                opcoes["background"] = pick(fundo)
            tree.tag_configure(f"result_state_{estado}", **opcoes)

        # Resultado lançado
        tree.tag_configure("result_win_white", foreground=pick(THEME_RESULT_WIN), font=_bold)
        tree.tag_configure("result_win_black", foreground=pick(THEME_RESULT_WIN), font=_bold)
        tree.tag_configure("result_draw", foreground=pick(THEME_RESULT_DRAW), font=_bold)
        tree.tag_configure("result_bye", foreground=pick(THEME_RESULT_BYE), font=_normal)

    def _select_first_pending_pairing(self) -> None:
        if not hasattr(self, "pairing_tree"):
            return
        children = list(self.pairing_tree.get_children())
        if not children:
            return
        modo = "team" if getattr(self, "pairing_team_mode", False) else "individual"
        linhas = [self.pairing_tree.item(item, "values") for item in children]
        selected_item = children[first_pending_index(linhas, RESULT_COLUMN_INDEX[modo])]
        self.pairing_tree.selection_set(selected_item)
        self.pairing_tree.focus(selected_item)
        self.pairing_tree.see(selected_item)
        self.pairing_tree.focus_set()

    def _selected_pairing_id(self) -> int | None:
        if not hasattr(self, "pairing_tree"):
            return None
        selected = self.pairing_tree.selection()
        if not selected:
            return None
        return self.pairing_row_map.get(selected[0])

    def _selected_pairing(self) -> dict[str, Any] | None:
        if not hasattr(self, "pairing_tree"):
            return None
        selected = self.pairing_tree.selection()
        if not selected:
            return None
        return self.pairing_detail_map.get(selected[0])

    def _on_pairing_select(self, _event: Any = None) -> None:
        selected = self.pairing_tree.selection()
        if not selected:
            return
        values = self.pairing_tree.item(selected[0], "values")
        result = values[6] if getattr(self, "pairing_team_mode", False) and len(values) > 6 else values[3] if len(values) > 3 else ""
        if result in allowed_results(self._selected_pairing()):
            self.result_option.set(result)

    def _bind_pairing_result_shortcuts(self) -> None:
        self._pairing_shortcuts_enabled = True
        for sequence, result in RESULT_SHORTCUTS.items():
            self.bind(sequence, lambda event, value=result: self._quick_save_result_from_screen(value))
        self.bind("<Return>", self._save_selected_result_from_screen)

    def _pairing_shortcuts_active(self) -> bool:
        if not getattr(self, "_pairing_shortcuts_enabled", False):
            return False
        if not hasattr(self, "pairing_tree") or not self.pairing_tree.winfo_exists():
            return False
        focus = self.focus_get()
        if focus is None:
            return True
        # Numa caixa de texto a tecla é do campo: "1", BackSpace, Enter e
        # Ctrl+Z não podem lançar, apagar nem desfazer o resultado da mesa.
        if isinstance(focus, _CAIXAS_DE_TEXTO):
            return False
        while focus is not None:
            if focus == self.content:
                return True
            focus = getattr(focus, "master", None)
        return False
