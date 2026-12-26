"""Rodadas — lançar e desfazer resultado (B-6, divisão da view).

Lançamento pela tabela ou pelo teclado, W.O., aviso de bye editado e o
desfazer (RGS-21). Os métodos continuam no app com o mesmo nome.
"""
from __future__ import annotations

from src.services.pairing.bye_policy import BYE_BOARD_SUGGESTION, bye_board_result_error, bye_restore_error

from ...components import (
    choice_dialog,
)
from ...support import (
    RESULTS,
    Any,
    AppError,
    Callable,
    _unbind_exact,
)

# Rótulo do botão do toast de lançamento (RGS-21): diz o atalho junto, para o
# árbitro aprender o Ctrl+Z sem abrir manual.
UNDO_LABEL = "Desfazer (Ctrl+Z)"


class ResultEntryMixin:
    def _quick_save_result_from_screen(self, result: str) -> str | None:
        if not self._pairing_shortcuts_active():
            return None
        return self._quick_save_result(result)

    def _save_selected_result_from_tree(self, _event: Any = None) -> str:
        self._save_selected_result()
        return "break"

    def _save_selected_result_from_screen(self, _event: Any = None) -> str | None:
        if not self._pairing_shortcuts_active():
            return None
        self._save_selected_result()
        return "break"

    def _save_selected_result(self) -> bool:
        """Grava o resultado do campo na mesa selecionada. Devolve se seguiu.

        ``False`` quando nada foi feito (cancelou um aviso, recusa de regra): o
        lançamento por tecla só avança para a mesa seguinte quando esta foi
        resolvida — cancelar um W.O. e ver o cursor pular confunde.
        """
        try:
            self.require_permission("tournament_write")
            pairing_id = self._selected_pairing_id()
            if not pairing_id:
                raise AppError("Selecione um tabuleiro." if getattr(self, "pairing_team_mode", False) else "Selecione uma mesa.")
            pairing_detail = self._selected_pairing()
            result = self.result_option.get()
            allowed = set(RESULTS)
            if pairing_detail and pairing_detail.get("row_type") == "individual_pairing" and pairing_detail.get("is_bye"):
                allowed.update({"BYE", "F", "H", "Z"})
            if result not in allowed:
                raise AppError("Resultado inválido.")
                
            if pairing_detail and pairing_detail.get("row_type") == "individual_pairing" and pairing_detail.get("is_bye"):
                erro = bye_board_result_error(result)
                if erro:
                    # Antes do aviso: "Realmente editar" ofereceria o que o serviço recusa.
                    self.result_option.set(pairing_detail.get("result") or "")
                    raise AppError(erro, suggestion=BYE_BOARD_SUGGESTION)
                # Determine default bye result
                round_data = self.db.get_round(int(pairing_detail["round_id"]))
                round_number = int(round_data["number"]) if round_data else 1
                requested_byes = self.db.list_requested_byes_for_round(
                    int(self.current_tournament_id),
                    round_number
                )
                player_id = int(pairing_detail["white_player_id"])
                req_bye = next((rb for rb in requested_byes if int(rb["player_id"]) == player_id), None)
                default_result = req_bye["bye_type"] if req_bye else "BYE"
                
                if result != default_result:
                    choice = self._prompt_bye_edit_warning(default_result, result)
                    if choice == "cancel":
                        # Restore previous result in OptionMenu
                        self.result_option.set(pairing_detail.get("result") or "")
                        return False
                    elif choice == "restore":
                        result = default_result
                        self.result_option.set(result)

            if self.current_round_id:
                round_data = self.db.get_round(self.current_round_id)
                if round_data and round_data["status"] == "closed":
                    # RGS-20: rodada fechada vai para o diálogo único, já com o
                    # resultado escolhido — falta so o motivo + Enter. Eram dois
                    # diálogos e dois motivos (desbloquear, depois corrigir).
                    self._result_corrections().open(
                        int(pairing_id),
                        detail=pairing_detail,
                        preselect=result,
                        on_done=self._reload_current_round,
                    )
                    return True
            if not self._confirm_walkover_entry(result, pairing_detail):
                self.result_option.set((pairing_detail or {}).get("result") or "")
                return False
            anterior = self._current_entry_result(int(pairing_id))
            seguinte = self._entry_after_selected()
            self.pairing_service.update_result(
                self.current_tournament_id, pairing_id, result, ""
            )
            self._load_selected_round_pairings()
            self._select_entry(seguinte)
            self._offer_result_undo(int(pairing_id), pairing_detail, applied=result, previous=anterior)
            return True
        except Exception as exc:
            self._show_error(exc)
            return False

    # ---- Desfazer, contador e W.O. por tecla (RGS-21) ---------------------- #

    def _confirm_walkover_entry(self, result: str, detail: dict[str, Any] | None) -> bool:
        """W.O. e decisao, nao transcricao: a confirmacao do painel (ARB-02)."""
        from ..pairing_arbitration.pending import CONFIRMED_RESULTS, confirm_walkover

        if result not in CONFIRMED_RESULTS:
            return True
        detail = detail or {}
        return confirm_walkover(
            self,
            result,
            mesa=detail.get("board_number", "?"),
            brancas=detail.get("white_display_name", "?"),
            pretas=detail.get("black_display_name", "?"),
        )

    def _current_entry_result(self, entry_id: int) -> str:
        """Resultado gravado agora na mesa (ou tabuleiro de equipes)."""
        if getattr(self, "pairing_team_mode", False):
            linha = self.db.get_team_board(entry_id)
        else:
            linha = self.db.get_pairing(entry_id)
        return str((linha or {}).get("result") or "")

    @staticmethod
    def _entry_label(detail: dict[str, Any] | None) -> str:
        detail = detail or {}
        if detail.get("row_type") == "team_board":
            return f"Tabuleiro {detail.get('board_number', '?')}"
        return f"Mesa {detail.get('board_number', '?')}"

    def _offer_result_undo(
        self,
        entry_id: int,
        detail: dict[str, Any] | None,
        *,
        applied: str,
        previous: str,
        on_undone: Callable[[], None] | None = None,
    ) -> None:
        """Toast "Mesa 7 → 1-0 · Desfazer (Ctrl+Z)" depois de um lançamento.

        O botão do toast desfaz ESTE lançamento; o Ctrl+Z, o ultimo. Sem
        mudança (mesmo resultado de novo) não há o que desfazer. O painel do
        árbitro usa o mesmo toast (RG2-36.3), com ``on_undone`` remontando o
        painel em vez da tabela de Rodadas.
        """
        if applied == previous:
            return
        rotulo = self._entry_label(detail)
        sem_volta = bye_restore_error(previous) if (detail or {}).get("is_bye") else ""
        if sem_volta:
            # Nem este lançamento nem o de antes dele: o Ctrl+Z mexeria noutra mesa.
            self._last_result_entry = None
            self._show_toast(f"{rotulo} → {applied or 'pendente'}. {sem_volta}", kind="success")
            return
        entrada = {
            "entry_id": entry_id,
            "applied": applied,
            "previous": previous,
            "label": rotulo,
            "done": False,
            "on_undone": on_undone,
        }
        self._last_result_entry = entrada
        self._show_toast(
            f"{rotulo} → {applied or 'pendente'}",
            kind="success",
            action=(UNDO_LABEL, lambda: self._undo_result_entry(entrada)),
        )

    def _bind_screen_undo(self) -> None:
        """Ctrl+Z na tela de Rodadas inteira (RGS-21), e só enquanto ela existir.

        A janela e a única etiqueta de evento comum a todo widget da tela, e e
        nela que a tecla e ligada; a ligação sai junto com a tabela. Sem
        ``bind_all`` e sem Ctrl+Z sobrando na tela seguinte.
        """
        for sequencia in ("<Control-z>", "<Control-Z>"):
            funcid = self.bind(sequencia, self._undo_last_result_from_screen, add="+")
            self.pairing_tree.bind(
                "<Destroy>",
                lambda _event, seq=sequencia, ligacao=funcid: _unbind_exact(self, seq, ligacao),
                add="+",
            )

    def _undo_last_result_from_screen(self, event: Any = None) -> str | None:
        """Numa caixa de texto o Ctrl+Z e o desfazer do proprio campo."""
        if not self._pairing_shortcuts_active():
            return None
        return self._undo_last_result(event)

    def _undo_last_result(self, _event: Any = None) -> str:
        """Desfaz o ultimo lancamento desta tela (Ctrl+Z ou botao do toast)."""
        entrada = getattr(self, "_last_result_entry", None)
        if entrada is not None:
            self._undo_result_entry(entrada)
        return "break"

    def _undo_result_entry(self, entrada: dict[str, Any]) -> None:
        if entrada.get("done"):
            self._show_toast(f"{entrada['label']}: lançamento já desfeito.", kind="info")
            return
        try:
            self.require_permission("tournament_write")
            self.pairing_service.undo_result(
                self.current_tournament_id,
                int(entrada["entry_id"]),
                applied=str(entrada["applied"]),
                previous=str(entrada["previous"]),
            )
        except Exception as exc:
            self._show_error(exc)
            return
        finally:
            # Recusado ou feito, este lançamento não se desfaz de novo.
            entrada["done"] = True
            if getattr(self, "_last_result_entry", None) is entrada:
                self._last_result_entry = None
        depois = entrada.get("on_undone")
        if depois is not None:
            depois()
        else:
            self._reload_selecting(int(entrada["entry_id"]))
        self._show_toast(
            f"Desfeito: {entrada['label']} → {entrada['previous'] or 'pendente'}", kind="info"
        )

    def _reload_selecting(self, entry_id: int) -> None:
        """Recarrega a rodada e poe o cursor na mesa indicada."""
        if not hasattr(self, "pairing_tree") or not self.pairing_tree.winfo_exists():
            return
        self._load_selected_round_pairings()
        self._select_entry(entry_id)

    def _prompt_bye_edit_warning(self, default_result: str, chosen_result: str) -> str:
        """Aviso de editar um BYE — o diálogo de cores contraditórias do P3-10.

        Ele tinha as três coisas que a auditoria apontou juntas: **saída segura
        pintada de verde** (a cor que o app usa para confirmar), a destrutiva
        no meio e Cancelar à direita, onde o olho procura a primária. Nada de
        Esc. Agora os três caminhos são declarados por *papel* e o componente
        escolhe posição e cor — a saída segura é a primária, "realmente editar"
        é a de perigo, e Esc cancela.
        """
        return str(
            choice_dialog(
                self,
                "Aviso: editar BYE",
                "Esta mesa é um BYE (sem oponente).\n"
                "Alterar o resultado para algo diferente do padrão pode causar "
                "inconsistências e impedir o fechamento correto da rodada.\n\n"
                f"Resultado padrão: '{default_result}'\n"
                f"Resultado escolhido: '{chosen_result or 'pendente'}'",
                options=[
                    ("Cancelar", "cancel", "secondary"),
                    ("Realmente editar", "edit", "danger"),
                    ("Voltar ao padrão", "restore", "primary"),
                ],
                default="cancel",
            )
        )

    def _quick_save_result(self, result: str) -> str:
        try:
            if result not in RESULTS:
                raise AppError("Resultado inválido.")
            if not self._selected_pairing_id():
                return "break"
            self.result_option.set(result)
            self._save_selected_result()
            return "break"
        except Exception as exc:
            self._show_error(exc)
            return "break"

    def _entry_after_selected(self) -> int | None:
        """A mesa para onde o cursor vai depois de gravar: a da linha SEGUINTE (RG2-36.7).

        Uma regra só para o botão, o Enter e as teclas de resultado: o botão
        mandava para a primeira pendente e o teclado para a linha de baixo, e o
        árbitro não sabia onde o cursor ia cair. ``None`` na última linha: fica
        a primeira pendente, que a recarga já escolheu.

        É a mesa, e não a posição: com a tabela ordenada por resultado, a linha
        recém-lançada muda de lugar e a posição seguinte passa a ser de outra.
        """
        selecionadas = self.pairing_tree.selection()
        if not selecionadas:
            return None
        linhas = self.pairing_tree.get_children()
        seguintes = linhas[linhas.index(selecionadas[0]) + 1:]
        return next((self.pairing_row_map[i] for i in seguintes if i in self.pairing_row_map), None)

    def _select_entry(self, entry_id: int | None) -> None:
        """Põe o cursor na mesa (ou tabuleiro) indicada, se ela está na tabela."""
        for item, mesa in getattr(self, "pairing_row_map", {}).items():
            if mesa == entry_id:
                self.pairing_tree.selection_set(item)
                self.pairing_tree.focus(item)
                self.pairing_tree.see(item)
                return
