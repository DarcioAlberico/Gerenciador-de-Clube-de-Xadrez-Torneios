"""O mixin da tela de Rodadas — a casca que sobrou (B-6).

Quarta tela-monstro migrada pela **B-6** (1.850 linhas num arquivo só). O que
ficou aqui é o que **é** a tela de Rodadas: a barra da rodada, a tabela de
mesas e o lançamento de resultado. Tudo que era outra coisa saiu para módulo
próprio — ver o [`__init__`](__init__.py) do pacote.

O import externo não mudou (``from .pairing_results import
PairingResultsMixin``), então o `PairingPagesMixin` e a `AlbericusApp` não
souberam da mudança.

Em 2026-12-02 a própria view (1.682 linhas) foi dividida por área em cinco
sub-mixins — [`table`](table.py), [`results`](results.py),
[`generation`](generation.py), [`round_flow`](round_flow.py) e
[`delegates`](delegates.py) — que ``PairingResultsMixin`` herda: todo método
continua no app com o mesmo nome. Aqui ficou a barra da rodada, a montagem da
tela e o menu de contexto da mesa (``popup_menu`` é procurado neste módulo, e
um teste o troca aqui).
"""
from __future__ import annotations

from ...support import (
    RESULTS,
    SPACE_MD,
    SPACE_SM,
    THEME_ON_WARNING,
    THEME_TEXT_SUB,
    THEME_WARNING,
    THEME_WARNING_HOVER,
    THEME_WARNING_TEXT,
    Any,
    AppError,
    ctk,
)
from ...components import (
    FIELD_HEIGHT,
    Tooltip,
    danger_button,
    menu_button,
    primary_button,
    secondary_button,
    select_field,
)
from ...components.wrap_row import WrapRow

from src.services.friendly_mode import FRIENDLY_MODE_LABEL

from tkinter import TclError



from .initial_call import InitialCallSection
from ..player_actions import PlayerActions
from ..player_actions.menu import MenuItems, popup_menu
from .table import RoundTableMixin
from .results import ResultEntryMixin
from .generation import RoundGenerationMixin
from .round_flow import RoundFlowMixin
from .delegates import RoundDelegatesMixin
from .state import (
    WALKOVER_SHORTCUTS,
)





class PairingResultsMixin(RoundTableMixin, ResultEntryMixin, RoundGenerationMixin, RoundFlowMixin, RoundDelegatesMixin):
    def _round_export_menu_items(self):
        """Itens do menu 'Exportar' da rodada (exportacao/impressao)."""
        return [
            ("Exportar rodada", self._export_current_round_pairings),
            ("Imprimir rodada", self._print_current_round_pairings),
            None,
            ("Exportar súmulas", self._export_current_round_scoresheets),
            ("Imprimir súmulas", self._print_current_round_scoresheets),
            None,
            ("Exportar cartões de mesa", self._export_table_cards),
        ]

    def _round_more_menu_items(self):
        """Itens do menu 'Mais' da rodada (pre-visualizacao, ajustes de mesa e QR)."""
        items = [
            ("Pré-visualizar próxima rodada", self._preview_next_round),
            # "Fechar rodada" saiu daqui (RGS-25): fechava sem confirmar. Agora
            # e o estado do botão primário, com a confirmação das pendências.
            None,
            ("Trocar cores da mesa", self._swap_selected_colors),
            ("Trocar jogador da mesa", self._open_player_swap_dialog),
            None,
            # Mata-mata (PAR-03): a mesa empatada precisa de decisão registrada
            # para a próxima fase existir, e a chave e onde ela aparece depois.
            ("Registrar avanço (mata-mata)", self._open_knockout_advancement_dialog),
            ("Chave do mata-mata", self._show_knockout_bracket),
            None,
            ("QR da mesa selecionada", self._show_selected_pairing_qr_link),
            ("Submissões via QR", self._open_qr_submissions_queue),
            ("Servidor de resultados QR", self._start_qr_result_server),
        ]
        # MA-13: os itens do modo amistoso ficam sempre aqui e conferem a marca
        # no clique. Antes entravam só quando a barra era montada num torneio
        # já amistoso: ligar o modo em Configurações não os trazia.
        items += [
            None,
            (f"Re-emparceirar ({FRIENDLY_MODE_LABEL})", self.free_mode_repair_round),
            (f"Mais uma rodada ({FRIENDLY_MODE_LABEL})", self.free_mode_add_round),
        ]
        return items

    def _build_round_toolbar(self, toolbar) -> None:
        """Barra de ações hierárquica da tela de Rodadas (P1-1 / F2.1): primárias
        preenchidas, secundárias recolhidas em 'Exportar'/'Mais' e destrutiva isolada."""
        # Linha 1 - ação principal + menus de secundárias + destrutiva isolada a direita.
        actions = ctk.CTkFrame(toolbar, fg_color="transparent")
        actions.grid(row=0, column=0, padx=SPACE_MD, pady=(SPACE_MD, SPACE_SM), sticky="ew")
        actions.grid_columnconfigure(3, weight=1)  # espaço flexível isola a ação destrutiva
        # RGS-25: o botão primário diz o próximo passo da rodada — "Lançar
        # resultados (32/40)" → "Fechar rodada 3" → "Gerar rodada 4". Rótulo e
        # ação vem de `_refresh_round_progress`, a cada recarga da rodada.
        self._round_primary_button = primary_button(
            actions,
            "Lançar resultados",
            self._run_round_primary_action,
            tip="O próximo passo da rodada: lançar resultados, fechar a rodada (com confirmação) ou gerar a seguinte.",
        )
        self._round_primary_button.grid(row=0, column=0, padx=(0, SPACE_SM))
        # A geração em segundo plano ocupa este mesmo botão enquanto roda.
        self._generate_round_button = self._round_primary_button
        # F5.9: as exportações em segundo plano travam este gatilho enquanto rodam.
        self._round_export_menu = menu_button(
            actions,
            "Exportar",
            self._round_export_menu_items(),
            tip="Exportar/imprimir a rodada, as súmulas e os cartões de mesa.",
        )
        self._round_export_menu.grid(row=0, column=1, padx=(0, SPACE_SM))
        menu_button(
            actions,
            "Mais",
            self._round_more_menu_items(),
            tip="Pré-visualizar, ajustes de mesa e ferramentas de QR.",
        ).grid(row=0, column=2, padx=(0, SPACE_SM))
        # RGS-24: entrada tardia numa tela só (o mesmo assistente do Painel).
        secondary_button(
            actions,
            "Entrada tardia…",
            lambda: self.open_late_entry_dialog(refresh=self.show_pairings),
            tip="Inscreve quem chega depois da 1ª rodada: rodada de entrada e pontos das rodadas perdidas.",
        ).grid(row=0, column=3, padx=(0, SPACE_SM), sticky="w")
        danger_button(
            actions,
            "Excluir rodada",
            self._delete_current_round,
            tip="Apaga a rodada selecionada e todos os resultados lançados nela.",
        ).grid(row=0, column=4, sticky="e")

        # Linha 2 - lançamento de resultados (fluxo mais frequente do dia a dia).
        #
        # **Faixa que quebra linha** (continuação da B-8): esta era a linha que
        # definia o gargalo de largura do app — 1.220px, medidos no botão
        # "Limpar", que é o ultimo da fila. São dois seletores, uma primária e
        # quatro botões rápidos: em janela estreita não havia como caber, e o
        # que sobrava para fora era justamente o "Limpar", a ação de desfazer.
        #
        # Aqui a `WrapRow` funciona (e no painel de arbitragem não funcionava)
        # porque a faixa mede o `content`, que tem largura própria vinda da
        # janela — a barra da rodada ocupa a largura toda, não uma coluna
        # estreita cuja largura depende da própria faixa.
        entry = WrapRow(toolbar)
        entry.grid(row=1, column=0, padx=SPACE_MD, pady=(0, SPACE_SM), sticky="ew")
        # Piloto da F5.2: seletores com anatomia de CAMPO (select_field) — mesma
        # altura dos botões da linha; são dados a escolher, não ações.
        self.round_option = entry.add(
            select_field(
                entry.frame,
                values=["Sem rodadas"],
                command=lambda _value: self._load_selected_round_pairings(),
                width=190,
            ),
            width=190,
        )
        Tooltip(self.round_option, "Escolhe qual rodada visualizar/editar.")
        # Contador da rodada exibida (RGS-21): "32/40 lançadas".
        self._round_progress_label = entry.add(
            ctk.CTkLabel(entry.frame, text="", text_color=THEME_TEXT_SUB, anchor="w"),
            width=120,
        )
        self.result_option = entry.add(
            select_field(entry.frame, values=RESULTS, width=130), width=130
        )
        Tooltip(self.result_option, "Resultado a aplicar na mesa selecionada ao salvar.")
        entry.add(
            primary_button(
                entry.frame,
                "Salvar resultado",
                self._save_selected_result,
                tip="Grava o resultado escolhido na mesa selecionada.",
            ),
            width=160,
        )
        quick_tips = {
            "1-0": "Lança vitória das brancas na mesa selecionada.",
            "1/2-1/2": "Lança empate na mesa selecionada.",
            "0-1": "Lança vitória das pretas na mesa selecionada.",
            "": "Limpa o resultado lançado na mesa selecionada.",
        }
        for label, result in [("1-0", "1-0"), ("1/2", "1/2-1/2"), ("0-1", "0-1"), ("Limpar", "")]:
            quick = entry.add(
                ctk.CTkButton(
                    entry.frame,
                    text=label,
                    width=64,
                    height=FIELD_HEIGHT,
                    command=lambda value=result: self._quick_save_result(value),
                ),
                width=64,
            )
            Tooltip(quick, quick_tips[result])
        # Arranja agora e a cada mudança de largura da janela.
        entry.bind_to(self.content)

        # Linha 3 - modo apresentação (destaque próprio, cor âmbar dedicada).
        projector = ctk.CTkButton(
            toolbar,
            text="  📽  Modo Projetor",
            command=self._open_projector_mode,
            fg_color=THEME_WARNING,
            hover_color=THEME_WARNING_HOVER,
            text_color=THEME_ON_WARNING,
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            height=44,
            corner_radius=8,
        )
        projector.grid(row=2, column=0, padx=SPACE_MD, pady=(0, SPACE_MD), sticky="ew")
        Tooltip(projector, "Abre a rodada atual em tela cheia para projeção na sala.")

    def show_pairings(self) -> None:
        if not self._require_tournament():
            return

        tournament = self.db.get_tournament(self.current_tournament_id)
        self.pairing_team_mode = bool(tournament and tournament.get("competition_type") == "team")
        show_initial_call = not self.db.list_rounds(self.current_tournament_id)
        self._clear_content()
        self._page_title(
            "Rodadas e resultados",
            f"Torneio: {tournament['name'] if tournament else ''}",
        )
        self._build_tournament_nav("pairings")

        body = ctk.CTkFrame(self.content, fg_color="transparent")
        body.grid(row=1, column=0, padx=22, pady=(0, 22), sticky="nsew")
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)

        toolbar = self._make_panel(body)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        toolbar.grid_columnconfigure(0, weight=1)

        # Zerados a cada montagem: a tela e reconstruida e os botões antigos morrem —
        # sem isto, _run_background tentaria reabilitar um widget destruído.
        self._generate_round_button = None
        self._preview_round_button = None
        self._round_primary_button = None
        self._round_progress_label = None
        # Desfazer vale para o lançamento feito NESTA tela (RGS-21).
        self._last_result_entry = None

        if show_initial_call:
            # Antes da 1a rodada não há rodada para editar/exportar: só gerar e pré-visualizar.
            launch = ctk.CTkFrame(toolbar, fg_color="transparent")
            launch.grid(row=0, column=0, padx=SPACE_MD, pady=SPACE_MD, sticky="w")
            self._generate_round_button = primary_button(
                launch,
                "Gerar próxima rodada",
                self._generate_round,
                tip="Emparceira a primeira rodada com os jogadores presentes na chamada inicial.",
            )
            self._generate_round_button.pack(side="left", padx=(0, SPACE_SM))
            self._preview_round_button = secondary_button(
                launch,
                "Pré-visualizar rodada",
                self._preview_next_round,
                tip="Mostra como ficaria o emparceiramento da primeira rodada sem gravá-lo.",
            )
            self._preview_round_button.pack(side="left")
        else:
            self._build_round_toolbar(toolbar)

        if show_initial_call:
            # A chamada inicial e OUTRA tela: antes da primeira rodada não há
            # rodada para editar nem exportar. Ela tem dono desde a B-6
            # ([`initial_call`](pairing_results/initial_call.py)) — aqui ficou
            # só a decisão de qual das duas telas montar.
            self._initial_call_section = InitialCallSection(self)
            self._initial_call_section.build(body)
            return

        table_panel = self._make_panel(body)
        table_panel.grid(row=1, column=0, sticky="nsew")
        table_panel.grid_columnconfigure(0, weight=1)
        table_panel.grid_rowconfigure(0, weight=1)
        # Aviso PERMANENTE da rodada (RGS-16/RGS-18): motor reserva ou rodada
        # que difere do holandês. Fica embaixo da tabela enquanto a rodada
        # estiver na tela; vazio, não ocupa espaço.
        self._round_notice_label = ctk.CTkLabel(
            body, text="", text_color=THEME_WARNING_TEXT, anchor="w", justify="left", wraplength=900,
        )

        if self.pairing_team_mode:
            self.pairing_tree = self._make_tree(
                table_panel,
                ["match", "white_team", "match_result", "black_team", "board", "white", "result", "state", "black"],
                {
                    "match": "Match",
                    "white_team": "Equipe A",
                    "match_result": "Placar",
                    "black_team": "Equipe B",
                    "board": "Tab.",
                    "white": "Brancas",
                    "result": "Resultado",
                    "state": "Estado",
                    "black": "Pretas",
                },
                {
                    "match": 70,
                    "white_team": 170,
                    "match_result": 110,
                    "black_team": 170,
                    "board": 60,
                    "white": 230,
                    "result": 105,
                    "state": 120,
                    "black": 230,
                },
            )
        else:
            self.pairing_tree = self._make_tree(
                table_panel,
                ["board", "white", "white_rating", "result", "state", "black", "black_rating"],
                {
                    "board": "Mesa",
                    "white": "Brancas",
                    "white_rating": "Rating",
                    "result": "Resultado",
                    "state": "Estado",
                    "black": "Pretas",
                    "black_rating": "Rating",
                },
                {
                    "board": 70,
                    "white": 260,
                    "white_rating": 90,
                    "result": 110,
                    "state": 120,
                    "black": 260,
                    "black_rating": 90,
                },
            )
        self._configure_result_state_tags(self.pairing_tree)
        self.pairing_tree.bind("<<TreeviewSelect>>", self._on_pairing_select)
        self.pairing_tree.bind("<ButtonRelease-1>", lambda _event: self.pairing_tree.focus_set())
        self.pairing_tree.bind("1", lambda event: self._quick_save_result("1-0"))
        self.pairing_tree.bind("<KP_1>", lambda event: self._quick_save_result("1-0"))
        self.pairing_tree.bind("0", lambda event: self._quick_save_result("0-1"))
        self.pairing_tree.bind("<KP_0>", lambda event: self._quick_save_result("0-1"))
        self.pairing_tree.bind("-", lambda event: self._quick_save_result("1/2-1/2"))
        self.pairing_tree.bind("<KP_Subtract>", lambda event: self._quick_save_result("1/2-1/2"))
        self.pairing_tree.bind("<BackSpace>", lambda event: self._quick_save_result(""))
        self.pairing_tree.bind("<Delete>", lambda event: self._quick_save_result(""))
        # "break" (RG2-02): sem ele o Enter sobe até o atalho da tela, que grava
        # de novo — já na mesa seguinte, para onde o primeiro salvamento andou.
        self.pairing_tree.bind("<Return>", self._save_selected_result_from_tree)
        # W.O. por tecla (RGS-21): as letras do painel, com a mesma confirmação
        # que nomeia mesa e jogadores. Só na tabela — numa caixa de texto a
        # letra e letra.
        for tecla, resultado in WALKOVER_SHORTCUTS.items():
            self.pairing_tree.bind(tecla, lambda event, valor=resultado: self._quick_save_result(valor))
        # Menu da mesa (RG2-36.2): clique direito, Shift+F10 e a tecla Menu
        # mostram "Corrigir resultado…" e as ações dos dois jogadores — a
        # queixa original do árbitro era não achar "Retirar" aqui. O Ctrl+E
        # segue abrindo a correção direto (RGS-20: 3 ações, sem menu no meio).
        for sequencia in ("<Button-3>", "<Shift-F10>", "<App>"):
            try:
                self.pairing_tree.bind(sequencia, self._open_pairing_menu)
            except TclError:  # silencioso: tecla que esta plataforma não conhece, ex.: <App> (o menu abre pelo mouse)
                pass
        for sequencia in ("<Control-e>", "<Control-E>"):
            self.pairing_tree.bind(sequencia, self._open_result_correction)
        self.pairing_player_actions = PlayerActions(self, on_changed=self._reload_current_round)
        self._bind_pairing_result_shortcuts()
        self._bind_screen_undo()
        self.pairing_tree.focus_set()
        self._load_round_options()

    def _pairing_menu_items(self, item: str) -> MenuItems:
        """O menu da mesa: corrigir o resultado e as ações de cada jogador (RG2-36.2)."""
        detalhe = self.pairing_detail_map.get(item) or {}
        itens: MenuItems = [("Corrigir resultado… (Ctrl+E)", self._open_result_correction)]
        lados = (
            ("Brancas", "white_player_id", "white_display_name"),
            ("Pretas", "black_player_id", "black_display_name"),
        )
        jogadores: MenuItems = []
        for lado, chave_id, chave_nome in lados:
            player_id = int(detalhe.get(chave_id) or 0)
            if not player_id or (lado == "Pretas" and detalhe.get("is_bye")):
                continue
            nome = str(detalhe.get(chave_nome) or "")
            jogadores.append((f"{lado}: {nome}", self.pairing_player_actions.menu_items(player_id)))
        if jogadores:
            itens.append(None)
            itens.extend(jogadores)
        return itens

    def _open_pairing_menu(self, event: Any = None) -> str:
        """Clique direito / Shift+F10 / tecla Menu numa mesa: o menu da mesa."""
        tree = getattr(self, "pairing_tree", None)
        if tree is None:
            return "break"
        if event is not None and getattr(event, "num", None) == 3:
            # Clique direito numa linha não selecionada vale para ESSA linha.
            linha = tree.identify_row(event.y)
            if not linha:
                return "break"
            tree.selection_set(linha)
            tree.focus(linha)
            x, y = event.x_root, event.y_root
        else:
            selecionadas = tree.selection()
            linha = tree.focus() or (selecionadas[0] if selecionadas else "")
            if not linha:
                return "break"
            caixa = tree.bbox(linha) or (0, 0, 0, 0)
            x = tree.winfo_rootx() + int(caixa[0]) + 24
            y = tree.winfo_rooty() + int(caixa[1]) + int(caixa[3])
        try:
            itens = self._pairing_menu_items(linha)
        except Exception as exc:  # noqa: BLE001 — erro vira recado, nunca traceback
            self._show_error(exc)
            return "break"
        popup_menu(tree, itens, x, y)
        return "break"

    def _open_result_correction(self, _event: Any = None) -> str:
        """Ctrl+E numa mesa, ou "Corrigir resultado…" do menu: o diálogo único."""
        tree = getattr(self, "pairing_tree", None)
        if tree is None:
            return "break"
        target_id = self._selected_pairing_id()
        if not target_id:
            self._show_error(
                AppError(
                    "Selecione um tabuleiro." if getattr(self, "pairing_team_mode", False) else "Selecione uma mesa.",
                    suggestion="Selecione a mesa e tecle Ctrl+E, ou use o clique direito.",
                )
            )
            return "break"
        self._result_corrections().open(
            int(target_id),
            detail=self._selected_pairing(),
            on_done=self._reload_current_round,
        )
        return "break"
