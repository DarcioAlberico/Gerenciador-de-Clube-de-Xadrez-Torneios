"""Rodadas — o ciclo da rodada (B-6, divisão da view).

Ação principal e progresso, foco na pendência, fechar e excluir rodada com
confirmação, e a reconciliação dos retratos em segundo plano (RGS-10).
"""
from __future__ import annotations

import queue

from src.services.pairing.corrections import round_deletion_reason_error
from src.services.snapshot_reconciler import SnapshotReconciler

from ...components import (
    reason_dialog,
)
from ...support import (
    Any,
    AppError,
    Callable,
    logger,
)
from .state import (
    PrimaryRoundAction,
    primary_round_action,
    results_counter_text,
)


class RoundFlowMixin:
    # ---- Botão primário e contador da rodada (RGS-21 / RGS-25) ------------ #

    def _latest_round(self) -> dict[str, Any] | None:
        rodadas = self.db.list_rounds(self.current_tournament_id)
        if not rodadas:
            return None
        return max(rodadas, key=lambda item: int(item["number"]))

    def _round_primary_state(self) -> tuple[PrimaryRoundAction, dict[str, Any]] | None:
        """O proximo passo do torneio, sempre a partir da ULTIMA rodada."""
        ultima = self._latest_round()
        if ultima is None:
            return None
        progresso = self.pairing_service.round_progress(
            int(self.current_tournament_id), int(ultima["id"])
        )
        torneio = self.db.get_tournament(self.current_tournament_id) or {}
        acao = primary_round_action(
            round_number=int(ultima["number"]),
            round_status=str(ultima.get("status") or ""),
            resolved=int(progresso["resolved_results"]),
            total=int(progresso["total_results"]),
            pending=int(progresso["pending_results"]),
            rounds_count=int(torneio.get("rounds_count") or 0),
        )
        return acao, ultima

    def _refresh_round_progress(self) -> None:
        """Contador da rodada exibida e rotulo do botao primario."""
        contador = getattr(self, "_round_progress_label", None)
        if contador is not None and contador.winfo_exists():
            texto = ""
            if self.current_round_id:
                progresso = self.pairing_service.round_progress(
                    int(self.current_tournament_id), int(self.current_round_id)
                )
                texto = results_counter_text(
                    int(progresso["resolved_results"]), int(progresso["total_results"])
                )
            contador.configure(text=texto)
        botao = getattr(self, "_round_primary_button", None)
        if botao is None or not botao.winfo_exists():
            return
        estado = self._round_primary_state()
        if estado is not None:
            botao.configure(text=estado[0].label)

    def _run_round_primary_action(self) -> None:
        """Clique no botão primário: o estado e relido na hora do clique.

        Toda transição que muda o rótulo por baixo do cursor e segura: "Fechar"
        sempre passa pela confirmação.
        """
        try:
            estado = self._round_primary_state()
        except Exception as exc:
            self._show_error(exc)
            return
        if estado is None:
            return
        acao, ultima = estado
        if acao.kind == "launch":
            self._focus_round_pending(int(ultima["id"]))
        elif acao.kind == "close":
            self._confirm_and_close_round(ultima)
        elif acao.kind == "generate":
            self._generate_round()
        else:
            self.show_standings()

    def _show_round(self, round_id: int) -> None:
        """Põe a rodada indicada na tabela, se ainda não é ela."""
        if self.current_round_id == round_id:
            return
        rotulo = next(
            (r for r, rid in getattr(self, "round_option_map", {}).items() if rid == round_id),
            None,
        )
        if rotulo is not None:
            self.round_option.set(rotulo)
            self._load_selected_round_pairings()

    def _focus_round_pending(self, round_id: int) -> None:
        """Leva a rodada indicada para a tela e o cursor para a 1a mesa pendente."""
        self._show_round(round_id)
        self._select_first_pending_pairing()

    def _focus_pairing(self, pairing_id: int) -> None:
        """Leva a rodada da mesa para a tela e o cursor para ESSA mesa (RG2-36.4)."""
        mesa = self.db.get_pairing(int(pairing_id))
        if not mesa or not hasattr(self, "pairing_tree"):
            return
        self._show_round(int(mesa["round_id"]))
        for item, pid in getattr(self, "pairing_row_map", {}).items():
            if pid == int(pairing_id):
                self.pairing_tree.selection_set(item)
                self.pairing_tree.focus(item)
                self.pairing_tree.see(item)
                return

    def _confirm_and_close_round(self, rodada: dict[str, Any]) -> None:
        """Fechar rodada com a lista de pendencias na frente (RGS-25)."""
        if self._confirm_round_closing(rodada):
            self._close_current_round()

    def _round_closing_effect(self, numero: int) -> str:
        """O que fechar a rodada faz — dito na confirmacao e no checklist do painel."""
        torneio = self.db.get_tournament(self.current_tournament_id) or {}
        if numero < int(torneio.get("rounds_count") or 0):
            efeito = f"libera o emparceiramento da rodada {numero + 1}"
        else:
            efeito = "grava a classificação final"
        return (
            "Fechar trava os resultados (depois, só Corrigir resultado…, "
            f"com motivo) e {efeito}."
        )

    def _confirm_round_closing(self, rodada: dict[str, Any], *, confirmed: bool = False) -> bool:
        """A confirmação de fechar rodada — a única, da tela de Rodadas e do painel.

        Item reprovado no checklist (QR aguardando, pendência bloqueante) não
        vira confirmação inútil — o serviço recusaria: vai para a faixa de
        regra, com o "Resolver". Tudo certo: confirmação com a lista; Esc ou
        "Voltar" não fecham. Confirmada, a rodada vira a ``current_round_id``.
        ``confirmed``: o usuário já confirmou olhando a mesma lista (o
        "Checklist" do painel) — confere de novo, mas não pergunta duas vezes.
        """
        from ...components.dialogs import confirm_dialog

        try:
            self.require_permission("tournament_write")
            numero = int(rodada["number"])
            itens = [
                item
                for item in self.pairing_service.closing_checklist(int(self.current_tournament_id))
                if item.get("action") != "ready_to_close"
            ]
            falhas = [item for item in itens if not item.get("ok")]
            if falhas:
                resolver = None
                destino = getattr(self, "_arbitration_action", None)
                comando = destino(str(falhas[0].get("action") or "")) if destino else None
                if comando is not None:
                    resolver = ("Resolver", comando)
                self._show_rule_error(
                    "\n".join(f"✗ {item['label']}" for item in falhas),
                    title=f"A rodada {numero} ainda não pode ser fechada",
                    suggestion="Resolva os itens marcados e tente fechar de novo.",
                    action=resolver,
                )
                return False
            lista = "\n".join(f"✓ {item['label']}" for item in itens)
            if not confirmed and not confirm_dialog(
                self,
                f"Fechar rodada {numero}",
                f"{lista}\n\n{self._round_closing_effect(numero)}",
                confirm_text=f"Fechar rodada {numero}",
                cancel_text="Voltar",
            ):
                return False
            self.current_round_id = int(rodada["id"])
        except Exception as exc:
            self._show_error(exc)
            return False
        return True

    def _reload_current_round(self) -> None:
        """Recarrega a rodada exibida, mantendo a mesa que estava selecionada."""
        if not hasattr(self, "pairing_tree") or not self.pairing_tree.winfo_exists():
            return
        anterior = self._selected_pairing_id()
        self._load_selected_round_pairings()
        for item, pairing_id in getattr(self, "pairing_row_map", {}).items():
            if pairing_id == anterior:
                self.pairing_tree.selection_set(item)
                self.pairing_tree.focus(item)
                self.pairing_tree.see(item)
                break

    # ---- Reconciliação dos retratos em segundo plano (RGS-10) ------------- #

    _RECONCILE_POLL_MS = 400

    def _start_snapshot_reconciler(self) -> None:
        """Liga o trabalhador dos retratos e termina o que ficou pendente.

        A correção só marca os retratos; quem regrava e o trabalhador, numa
        thread, e ele só fala com a tela pelo `after()`. Chamado na abertura
        (depois do login): uma reconciliação interrompida — falha, app fechado —
        e terminada aqui, sem o árbitro pedir.

        O aviso entra numa fila que a PRÓPRIA thread da tela esvazia por um
        `after()` periódico: chamar `after()` de outra thread só funciona com o
        `mainloop` já rodando (senão o Tk levanta "main thread is not in main
        loop" e o aviso se perde).
        """
        avisos: queue.SimpleQueue[Callable[[], None]] = queue.SimpleQueue()
        reconciler = SnapshotReconciler(
            self.pairing_service,
            notify=avisos.put,
            on_done=self._on_snapshots_reconciled,
            on_error=self._on_snapshot_reconcile_error,
        )
        self.snapshot_reconciler = reconciler
        self.pairing_service.on_snapshots_pending = reconciler.start

        def drenar() -> None:
            while True:
                try:
                    aviso = avisos.get_nowait()
                except queue.Empty:
                    break
                try:
                    aviso()
                except Exception:
                    logger.exception("Falha ao mostrar o aviso da reconciliacao")
            try:
                self.after(self._RECONCILE_POLL_MS, drenar)
            except Exception:  # silencioso: janela destruída: o laço de reconciliação acaba aqui (a pendência fica no banco)
                pass

        drenar()
        reconciler.start()

    def _on_snapshots_reconciled(self, total: int) -> None:
        if hasattr(self, "status_label"):
            plural = "s" if total != 1 else ""
            self.status_label.configure(
                text=f"{total} retrato{plural} de classificação reconciliado{plural}."
            )

    def _on_snapshot_reconcile_error(self, error: Exception) -> None:
        # O erro já foi para o log com o traceback; a pendência fica no banco.
        if hasattr(self, "status_label"):
            self.status_label.configure(
                text=(
                    "Falha ao reconciliar os retratos de classificação; a pendência "
                    f"será retomada na próxima abertura. ({error})"
                )
            )

    def _close_current_round(self) -> None:
        try:
            self.require_permission("tournament_write")
            if not self.current_round_id:
                raise AppError("Selecione uma rodada.")
            self.pairing_service.close_round(self.current_tournament_id, self.current_round_id)
            self._load_round_options()
            self._show_toast("Rodada fechada.", kind="success")
        except Exception as exc:
            self._show_error(exc)

    def _delete_current_round(self) -> None:
        try:
            self.require_permission("tournament_write")
            if not self.current_round_id:
                raise AppError("Selecione uma rodada.")
            if self._confirm_and_delete_round(int(self.current_round_id)):
                self._load_round_options()
        except Exception as exc:
            self._show_error(exc)

    def _confirm_and_delete_round(self, round_id: int) -> bool:
        """Exclui rodada gerada perguntando o que ela custa (RGS-34).

        Sem resultado lançado, a confirmação de sempre. Com resultado, o
        diálogo diz quantos somem e pede o motivo — que vai para a auditoria
        junto com os resultados apagados. Devolve se excluiu.
        """
        previa = self.pairing_service.round_deletion_preview(int(round_id))
        numero = previa["number"]
        if not previa["results"]:
            if not self._confirm_action("Confirmar", f"Excluir a rodada {numero}?", danger=True):
                return False
            self.pairing_service.delete_generated_round(int(round_id))
            return True
        total = int(previa["results"])
        motivo = reason_dialog(
            self,
            f"Excluir rodada {numero}",
            f"{previa['message']}. Eles ficam guardados na auditoria, junto com o "
            "motivo, mas saem da rodada e da classificação.\n\n"
            "Por que a rodada precisa ser excluída?",
            validate=lambda texto: round_deletion_reason_error(texto, total),
            confirm_text="Excluir rodada",
            danger=True,
        )
        if motivo is None:
            return False
        self.pairing_service.delete_generated_round(int(round_id), reason=motivo)
        self._show_toast(f"Rodada {numero} excluída ({previa['message']}).", kind="success")
        return True
