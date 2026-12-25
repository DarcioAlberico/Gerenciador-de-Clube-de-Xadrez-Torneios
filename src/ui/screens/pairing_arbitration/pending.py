"""As mesas aguardando resultado — a tela dentro do painel do árbitro.

Busca, tabela e lançamento inline. Ganhou módulo próprio porque é o que o
árbitro de fato **usa** durante a rodada: as outras partes do painel informam,
esta age. Junto vem o contrato que os testes conhecem
(``arbitration_pending_tree`` / ``arbitration_pending_row_map`` /
``arbitration_pending_query_entry``), guardado no host porque os atalhos de
teclado precisam alcançá-lo de qualquer tela.
"""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

from ...components import WrapRow, reason_dialog, secondary_button
from ...i18n import t
from ...support import THEME_TEXT_SUB

PENDING_COLUMNS = ("board", "context", "white", "black")

# Atalhos de teclado da lista de mesas: tecla → resultado lançado. O árbitro
# digita "1" com a mão esquerda enquanto a direita segura a súmula, e o teclado
# numérico precisa valer o mesmo que o de cima.
RESULT_SHORTCUTS = {
    "1": "1-0",
    "<KP_1>": "1-0",
    "0": "0-1",
    "<KP_0>": "0-1",
    "-": "1/2-1/2",
    "<KP_Subtract>": "1/2-1/2",
    "<BackSpace>": "",
    "<Delete>": "",
    # W.O. (ARB-02): letras, e não números, porque passam por confirmação — um
    # dedo torto no teclado numérico não pode lançar ausência. `w` = brancas
    # vencem, `p` = pretas vencem, `a` = dupla ausência.
    "w": "1F-0F",
    "p": "0F-1F",
    "a": "0F-0F",
}

# Resultados oferecidos como botão, na ordem em que a súmula os traz.
INLINE_RESULTS = (("1-0", "1-0"), ("1/2", "1/2-1/2"), ("0-1", "0-1"))

# W.O. no painel (ARB-02): era lançável só na tela `Rodadas`, justamente o que o
# árbitro NÃO tem à mão quando está em pé no salão decidindo uma ausência. Os
# rótulos são os códigos da súmula, os mesmos que a tela `Rodadas` mostra.
WALKOVER_INLINE_RESULTS = (
    ("1F-0F", "1F-0F"),
    ("0F-1F", "0F-1F"),
    ("0F-0F", "0F-0F"),
)

# Resultados que exigem confirmação antes de gravar: são DECISÃO do árbitro
# sobre alguém que não jogou, não a transcrição de um placar.
CONFIRMED_RESULTS = frozenset(code for _rotulo, code in WALKOVER_INLINE_RESULTS)


# A margem direita das faixas dentro do painel (o ``padx`` de 14, com folga).
ROW_MARGIN = 20
# O que a coluna pede; numa janela menor ela e as "Ações rápidas" cedem 3 para 2.
PANEL_WIDTH = 760
PANEL_HEIGHT = 250


def confirm_walkover(host: Any, result: str, *, mesa: Any, brancas: Any, pretas: Any) -> bool:
    """A confirmação de W.O. (ARB-02), a mesma no painel e na tela Rodadas (RGS-21).

    Nomeia a mesa e os dois jogadores: o erro que ela precisa pegar é o de mesa
    errada, não o de código errado. Esc ou "Não" devolvem ``False``.
    """
    return bool(
        host._confirm_action(
            t("arbitration.pending.walkover_confirm_title"),
            t(
                "arbitration.pending.walkover_confirm",
                resultado=result,
                mesa=mesa,
                brancas=brancas,
                pretas=pretas,
            ),
            danger=True,
        )
    )


class PendingTablesSection:
    """Monta a lista de mesas pendentes dentro do painel do árbitro."""

    def __init__(self, host: Any, controller: Any) -> None:
        self.host = host
        self.controller = controller

    @property
    def tournament_id(self) -> int:
        return int(self.host.current_tournament_id)

    # ---- Montagem --------------------------------------------------------- #

    def build(
        self, main: ctk.CTkFrame, metrics: dict[str, Any], pending_items: list[dict[str, Any]]
    ) -> None:
        host = self.host
        # Rolável: numa janela baixa a tabela era espremida e os botões de W.O.
        # ficavam abaixo da borda.
        painel = host._make_scrollable_panel(main, width=PANEL_WIDTH)
        painel.configure(height=PANEL_HEIGHT)
        painel.grid(row=1, column=0, padx=(0, 12), pady=(12, 0), sticky="nsew")
        host.arbitration_pending_panel = painel

        self._build_header(painel, metrics, len(pending_items))
        if pending_items:
            self._build_table(painel, pending_items)
            return
        # Sem mesa pendente o contrato precisa dizer isso, e não apontar para a
        # tabela da visita anterior: o atalho de teclado ainda alcança o host.
        host.arbitration_pending_row_map = {}
        host.arbitration_pending_tree = None
        ctk.CTkLabel(painel, text=t("arbitration.pending.empty"), text_color=THEME_TEXT_SUB).grid(
            row=1, column=0, padx=14, pady=(0, 12), sticky="w"
        )

    def _build_header(self, painel: ctk.CTkFrame, metrics: dict[str, Any], exibidos: int) -> None:
        host = self.host
        cabecalho = ctk.CTkFrame(painel, fg_color="transparent")
        cabecalho.grid(row=0, column=0, padx=14, pady=(12, 6), sticky="ew")
        cabecalho.grid_columnconfigure(0, weight=1)
        host._section_title(cabecalho, t("arbitration.pending.title")).grid(
            row=0, column=0, sticky="w"
        )
        ctk.CTkLabel(
            cabecalho,
            text=t(
                "arbitration.pending.showing",
                exibidos=exibidos,
                total=metrics["pending_results"],
            ),
            text_color=THEME_TEXT_SUB,
        ).grid(row=0, column=1, padx=(8, 0), sticky="e")
        secondary_button(
            cabecalho, t("arbitration.pending.open"), host.show_pairings, width=140
        ).grid(row=0, column=2, padx=(10, 0), sticky="e")

        # A faixa de busca quebra linha (B-8): campo mais dois botões somam
        # ~400px numa coluna que divide a largura com as "Ações rápidas". Aqui a
        # faixa funciona porque a coluna é larga e sua posição não depende dela.
        faixa = WrapRow(cabecalho, margin=ROW_MARGIN)
        faixa.grid(row=1, column=0, columnspan=3, pady=(8, 0), sticky="ew")
        # O campo nasce dentro da faixa: no Tk um widget não troca de pai depois
        # de criado, e um `master` reatribuído à mão mente para o layout.
        busca = ctk.CTkEntry(
            faixa.frame, width=160, placeholder_text=t("arbitration.pending.search_placeholder")
        )
        # No tick (RG2-03) volta o que estava digitado, aplicado ou não; quem
        # monta por ação do árbitro mostra a consulta aplicada.
        estado = getattr(host, "_arbitration_refresh_state", None)
        texto = estado.rascunho if estado is not None and estado.rascunho is not None else None
        busca.insert(0, texto if texto is not None else getattr(host, "_arbitration_pending_query", ""))
        host.arbitration_pending_query_entry = busca
        faixa.add(busca, 160, grow=True)
        faixa.add(
            secondary_button(
                faixa.frame, t("arbitration.pending.search"), self.apply_query, width=120
            ),
            120,
        )
        faixa.add(
            secondary_button(
                faixa.frame, t("arbitration.pending.clear"), self.clear_query, width=120
            ),
            120,
        )
        busca.bind("<Return>", self.apply_query)
        faixa.bind_to(painel)

    def _build_table(self, painel: ctk.CTkFrame, pending_items: list[dict[str, Any]]) -> None:
        host = self.host
        # A tabela mora num quadro só dela: ``_make_tree`` põe a moldura na linha
        # 0 do pai, e aqui a linha 0 é o cabeçalho com a busca, que ficava coberto.
        quadro = ctk.CTkFrame(painel, fg_color="transparent")
        quadro.grid(row=1, column=0, padx=14, pady=(0, 12), sticky="ew")
        quadro.grid_columnconfigure(0, weight=1)
        tabela = host._make_tree(
            quadro,
            list(PENDING_COLUMNS),
            {
                "board": t("arbitration.pending.column.board"),
                "context": t("arbitration.pending.column.context"),
                "white": t("arbitration.pending.column.white"),
                "black": t("arbitration.pending.column.black"),
            },
            {"board": 70, "context": 100, "white": 320, "black": 320},
            visible_rows=min(6, len(pending_items)),
        )
        # Os dois nomes cedem juntos: com um só elástico, "Brancas" sumia.
        tabela.column("black", stretch=True)
        host.arbitration_pending_tree = tabela
        host.arbitration_pending_row_map = {}
        for item in pending_items:
            iid = tabela.insert(
                "", "end", values=(item["board"], item["context"], item["white"], item["black"])
            )
            host.arbitration_pending_row_map[iid] = int(item["pairing_id"])

        tabela.bind("<Double-1>", lambda evento: self.open_in_rounds(tabela, evento))
        # "Corrigir resultado…" (RGS-20): o mesmo diálogo da tela Rodadas, pela
        # mesma tecla — o árbitro não decora um atalho por tela.
        for sequencia in ("<Button-3>", "<Shift-F10>", "<App>", "<Control-e>", "<Control-E>"):
            try:
                tabela.bind(sequencia, self.correct_selected)
            except Exception:  # silencioso: tecla que esta plataforma não conhece, ex.: <App> (o menu abre pelo mouse)
                pass
        for tecla, resultado in RESULT_SHORTCUTS.items():
            tabela.bind(
                tecla, lambda _evento, valor=resultado: host._save_arbitration_panel_result(valor)
            )
        estado = getattr(host, "_arbitration_refresh_state", None)
        alvo = self._linha_inicial(tabela, estado)
        if alvo:
            tabela.selection_set(alvo)
            tabela.focus(alvo)
            tabela.see(alvo)

        self._build_inline_actions(painel)
        # O tick (RG2-03) só devolve o foco a quem já o tinha; tomar o foco de
        # outro widget é o que fazia o "1" seguinte gravar na mesa errada.
        if estado is None or estado.foco_na_tabela:
            tabela.focus_set()

    def _linha_inicial(self, tabela: Any, estado: Any) -> str | None:
        """A mesa que nasce selecionada.

        Por ação do árbitro, a primeira: o atalho de teclado só serve se houver
        alvo, e ele lança de cima para baixo. No tick, a mesma mesa de antes —
        e nenhuma, se antes não havia seleção ou a mesa saiu da lista.
        """
        linhas = tabela.get_children()
        if estado is None:
            return linhas[0] if linhas else None
        for iid in linhas:
            if self.host.arbitration_pending_row_map.get(iid) == estado.pairing_id:
                return str(iid)
        return None

    def _build_inline_actions(self, painel: ctk.CTkFrame) -> None:
        host = self.host
        faixa = WrapRow(painel, margin=ROW_MARGIN)
        faixa.grid(row=2, column=0, padx=14, pady=(0, 12), sticky="ew")
        faixa.add(
            ctk.CTkLabel(
                faixa.frame, text=t("arbitration.pending.enter_result"), text_color=THEME_TEXT_SUB
            ),
            130,
        )
        for rotulo, resultado in (*INLINE_RESULTS, (t("arbitration.pending.clear_result"), "")):
            faixa.add(
                ctk.CTkButton(
                    faixa.frame,
                    text=rotulo,
                    width=70,
                    command=lambda valor=resultado: host._save_arbitration_panel_result(valor),
                ),
                70,
            )
        faixa.add(
            ctk.CTkLabel(
                faixa.frame, text=t("arbitration.pending.walkover"), text_color=THEME_TEXT_SUB
            ),
            60,
        )
        for rotulo, resultado in WALKOVER_INLINE_RESULTS:
            faixa.add(
                secondary_button(
                    faixa.frame,
                    rotulo,
                    lambda valor=resultado: host._save_arbitration_panel_result(valor),
                    width=76,
                ),
                76,
            )
        # Adiar/retomar (ARB-02) fica na mesma faixa: é a terceira coisa que se
        # faz com uma mesa em aberto, junto de lançar placar e lançar W.O. Só no
        # individual: o tabuleiro de equipe não tem adiamento.
        if not self.controller.is_team(self.controller.tournament(self.tournament_id)):
            for rotulo, comando in (
                (t("arbitration.pending.postpone"), self.postpone),
                (t("arbitration.pending.resume"), self.resume),
            ):
                faixa.add(secondary_button(faixa.frame, rotulo, comando, width=90), 90)
        faixa.add(
            ctk.CTkLabel(
                faixa.frame, text=t("arbitration.pending.shortcuts"), text_color=THEME_TEXT_SUB
            ),
            250,
        )
        # Mede o próprio painel, e não a tela: à direita dele estão as "Ações
        # rápidas", e a conta com a tela inteira punha botões por trás delas.
        faixa.bind_to(painel)

    # ---- Ponte ------------------------------------------------------------ #

    def open_in_rounds(self, tabela: Any, event: Any = None) -> str:
        """Duplo clique: a tela Rodadas aberta NA mesa clicada (RG2-36.4).

        Abria na primeira pendente — o árbitro clicava na mesa 5 e caía na 1.
        """
        linha = tabela.identify_row(event.y) if event is not None else ""
        if not linha:
            selecionadas = tabela.selection()
            linha = selecionadas[0] if selecionadas else ""
        pairing_id = self.host.arbitration_pending_row_map.get(linha)
        self.host.show_pairings()
        if pairing_id:
            self.host._focus_pairing(int(pairing_id))
        return "break"

    def apply_query(self, _event: Any = None) -> None:
        entrada = self.host.arbitration_pending_query_entry
        self.host._arbitration_pending_query = entrada.get().strip()
        self.host.show_arbitration_panel()

    def clear_query(self) -> None:
        self.host._arbitration_pending_query = ""
        self.host.show_arbitration_panel()

    def save_result(self, result: str) -> str:
        """Lança o resultado da mesa selecionada. Devolve "break" (é um bind)."""
        host = self.host
        try:
            tabela = getattr(host, "arbitration_pending_tree", None)
            if tabela is None:
                raise self._app_error(t("arbitration.error.no_pending"))
            selecionado = tabela.selection()
            if not selecionado:
                raise self._app_error(t("arbitration.error.select_table"))
            pairing_id = host.arbitration_pending_row_map.get(selecionado[0])
            if not pairing_id:
                raise self._app_error(t("arbitration.error.table_not_found"))
            if not self._confirmed(tabela, selecionado[0], result):
                return "break"
            mesa = tabela.item(selecionado[0], "values")[0]
            anterior = self.controller.current_result(self.tournament_id, int(pairing_id))
            self.controller.save_result(self.tournament_id, int(pairing_id), result)
            host.show_arbitration_panel()
            # O mesmo "Desfazer" da tela Rodadas (RG2-36.3): o dedo torto no
            # "1" da mesa errada se conserta sem trocar de tela.
            host._offer_result_undo(
                int(pairing_id),
                {"board_number": mesa},
                applied=result,
                previous=anterior,
                on_undone=host.show_arbitration_panel,
            )
        except Exception as exc:
            host._show_error(exc)
        return "break"

    def postpone(self) -> None:
        """Marca a mesa selecionada como adiada, perguntando o combinado."""
        host = self.host
        try:
            pairing_id = self._selected_pairing_id()
            # Nota OPCIONAL, e por isso o `validate` que aceita vazio: adiar sem
            # saber quando ainda é melhor do que a mesa parecer esquecida. Quem
            # exige texto é a correção de rodada fechada (ARB-01), que é prova
            # documental — esta aqui é um lembrete.
            nota = reason_dialog(
                host,
                t("arbitration.pending.postpone_title"),
                t("arbitration.pending.postpone_prompt"),
                validate=lambda _texto: "",
            )
            if nota is None:  # cancelou
                return
            self.controller.postpone_pairing(self.tournament_id, pairing_id, nota)
            host.show_arbitration_panel()
        except Exception as exc:
            host._show_error(exc)

    def correct_selected(self, event: Any = None) -> str:
        """Abre o "Corrigir resultado…" da mesa selecionada (ou clicada)."""
        host = self.host
        tabela = getattr(host, "arbitration_pending_tree", None)
        if tabela is not None and event is not None and getattr(event, "num", None) == 3:
            linha = tabela.identify_row(event.y)
            if linha:
                tabela.selection_set(linha)
                tabela.focus(linha)
        try:
            pairing_id = self._selected_pairing_id()
        except Exception as exc:
            host._show_error(exc)
            return "break"
        from ..pairing_results.correction import ResultCorrectionActions

        ResultCorrectionActions(host).open(pairing_id, on_done=host.show_arbitration_panel)
        return "break"

    def resume(self) -> None:
        """Desfaz o adiamento da mesa selecionada."""
        host = self.host
        try:
            pairing_id = self._selected_pairing_id()
            self.controller.resume_pairing(self.tournament_id, pairing_id)
            host.show_arbitration_panel()
        except Exception as exc:
            host._show_error(exc)

    def _selected_pairing_id(self) -> int:
        tabela = getattr(self.host, "arbitration_pending_tree", None)
        if tabela is None:
            raise self._app_error(t("arbitration.error.no_pending"))
        selecionado = tabela.selection()
        if not selecionado:
            raise self._app_error(t("arbitration.error.select_table"))
        pairing_id = self.host.arbitration_pending_row_map.get(selecionado[0])
        if not pairing_id:
            raise self._app_error(t("arbitration.error.table_not_found"))
        return int(pairing_id)

    def _confirmed(self, tabela: Any, iid: str, result: str) -> bool:
        """Pede confirmação para o que é decisão, não transcrição (ARB-02).

        Um W.O. declara que alguém não compareceu — e a tecla que o lança fica a
        um dedo de distância da que lança o placar. A confirmação nomeia a mesa e
        os dois jogadores, porque o erro que ela precisa pegar é o de mesa
        errada, não o de código errado.
        """
        if result not in CONFIRMED_RESULTS:
            return True
        valores = list(tabela.item(iid, "values") or [])
        mesa, brancas, pretas = "?", "?", "?"
        if len(valores) >= len(PENDING_COLUMNS):
            mesa, brancas, pretas = valores[0], valores[2], valores[3]
        return confirm_walkover(self.host, result, mesa=mesa, brancas=brancas, pretas=pretas)

    @staticmethod
    def _app_error(message: str) -> Exception:
        from src.services.constants import AppError

        return AppError(message)
