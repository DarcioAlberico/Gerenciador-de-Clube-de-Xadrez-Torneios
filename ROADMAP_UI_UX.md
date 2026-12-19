# ROADMAP_UI_UX — Plano de implementação de UI/UX do Albericus

> **Status:** v2 · **Data:** 2026-07-29 (v1: 2026-06-25) · **Spec:** [ESPEC_UI_UX.md](ESPEC_UI_UX.md)
> **Fases 0–3 encerradas; Fase 4 encerrada (B-6 concluída em 2026-12-02).** A v2 adiciona o catálogo
> **P3** (auditoria de campos de entrada e adoção, 2026-07-29) e a **Fase 5**.
> **MVP de percepção v2:** F5.1 → F5.2 → F5.5 → F5.6 → F5.7 (~1,5 semana).

Roadmap derivado da spec. Mescla duas análises (arquitetural + visual), reconciliadas e
validadas no código. Esforço em dias úteis de um dev solo; impacto e risco em Alto/Médio/Baixo.

---

## 1. Catálogo unificado de achados

IDs estáveis (referenciados pelas tarefas). Prioridade: **P0** destrava evolução ·
**P1** impacto diário · **P2** polish/escala.

### P0 — Débito estrutural

| ID | Achado | Evidência | Impacto |
|----|--------|-----------|---------|
| P0-1 | _God class_: `AlbericusApp` herda 14 mixins de tela | [app.py:29](src/ui/app.py:29) | Alto |
| P0-2 | Telas-monstro (até 1.920 linhas) misturam view+lógica+estado | `pairing_results_ui.py` etc. | Alto |
| P0-3 | Estado via `{"value": None}` (22×/12 arquivos) | grep validado | Médio |
| P0-4 | `from ..support import *` (22 arquivos) | grep validado | Médio |
| P0-5 | Tema reescreve `sys.modules` (`_propagate_theme_globals`) | [support.py:264](src/ui/support.py:264) | Médio |
| P0-6 | Troca de tema **destrói/recria** a UI inteira | [app.py:165](src/ui/app.py:165) | Alto |

### P1 — UX e feedback

| ID | Achado | Evidência | Impacto |
|----|--------|-----------|---------|
| P1-1 | "Wall of buttons": ~18 botões sem hierarquia na tela de Rodadas | [pairing_results_ui.py:30](src/ui/screens/pairing_results_ui.py:30) | Alto |
| P1-2 | Tooltips inexistentes em 100% do app (`CTkToolTip` **não** instalado) | — | Alto |
| P1-3 | Ações longas sem loading (gerar rodada trava UI sem feedback) | `_generate_round` | Alto |
| P1-4 | `messagebox` nativo em todo erro/confirmação (26×) | grep validado | Alto |
| P1-5 | 4 `threading.Thread` crus em vez do helper `_run_background` | communication/settings/club_members | Médio |
| P1-6 | Exclusões destrutivas sem desfazer | `delete_*` | Alto |
| P1-7 | Navegação só por menu nativo (7 menus, 30+ itens) | [app.py:345](src/ui/app.py:345) | Alto |
| P1-8 | Pós-login abre "Clube", não dashboard contextual | [app.py:285](src/ui/app.py:285) | Alto |
| P1-9 | Empty states fracos (label "Nenhum registro") | telas de lista | Médio |
| P1-10 | KPI cards clicáveis sem hover visual | [app.py:905](src/ui/app.py:905) | Médio |
| P1-11 | Modal do Modo Livre reabre sempre (sem "não mostrar de novo") | [free_tournament.py:12](src/ui/screens/free_tournament.py:12) | Baixo |
| P1-12 | Itens de menu desabilitados (Aulas/Exercícios) — **deliberado**, mas confunde | [app.py:367](src/ui/app.py:367) | Baixo |

### P2 — Polish e profissionalização

| ID | Achado | Evidência | Impacto |
|----|--------|-----------|---------|
| P2-1 | 58 cores hex hardcoded em telas (ignoram o accent) | grep validado | Médio |
| P2-2 | 23 `CTkFont(size=)` soltos fora dos tokens | grep validado | Baixo |
| P2-3 | Botões "✕" com `#a3423c` em vez de `THEME_DANGER` | [tournament_widgets.py:85](src/ui/screens/tournament_widgets.py:85) | Médio |
| P2-4 | Espaçamento mágico (sem tokens `SPACE_*`) | telas | Baixo |
| P2-5 | Danger button sem destaque/separação em formulários | telas com Excluir | Médio |
| P2-6 | Login 420×400 apertado (sem split/branding) | [app.py:56](src/ui/app.py:56) | Baixo |
| P2-7 | 4 temas JSON órfãos em `assets/themes/` | validado | Baixo |
| P2-8 | Labels visíveis sem acento ("Configurações", "Aparência") | telas/menu | Médio |
| P2-9 | Persistência de layout de colunas por usuário/sessão | `widths={...}` fixos | Baixo |
| P2-10 | Modal de doação aninhado no `_build_menu` | [app.py:414](src/ui/app.py:414) | Baixo |
| P2-11 | Contraste WCAG AA não auditado (dark/presets quentes) | tokens | Médio |
| P2-12 | i18n: strings PT-BR espalhadas (sem catálogo) | global | Baixo |
| P2-13 | Tabelas `ttk.Treeview` sem virtualização (lento em 1.000+ linhas) | trees | Baixo |
| P2-14 | Charts matplotlib recriados a cada refresh | [dashboard.py](src/ui/screens/dashboard.py) | Baixo |

### P3 — Campos de entrada e adoção (auditoria 2026-07-29)

Origem: auditoria de design de 2026-07-29 (código + screenshots de
`docs/manual_screenshots/`), motivada pela insatisfação com o visual dos campos de
entrada. Detalhes e estado-alvo em [ESPEC_UI_UX.md §2.3 e §4.6](ESPEC_UI_UX.md).

| ID | Achado | Evidência | Impacto |
|----|--------|-----------|---------|
| P3-1 | Campos fora do sistema de tema: `CTkEntry`/`CTkTextbox` nunca são patchados; do `CTkOptionMenu` só a setinha muda — corpo azul de fábrica em **141 widgets** com qualquer accent | [theme.py:382-393](src/ui/theme.py:382) | Alto |
| P3-2 | Contraste reprovado nos campos (medido com o próprio `contrast.py`): borda 2,74:1 / 2,13:1; rótulo do OptionMenu 2,74:1; placeholder 3,51:1; campo invisível nos presets sépia/floresta (1,04–1,12:1); Alto Contraste não alcança campos | [contrast.py](src/ui/contrast.py) | Alto |
| P3-3 | Anarquia dimensional: **67 larguras distintas** (33 Entry + 34 OptionMenu), altura 28px ao lado de botões de 36px, 5 raios de canto, `width=` inútil em 114 casos com `sticky="ew"`, campo de 1.250px na Config. do torneio | grep validado | Alto |
| P3-4 | Sem foco visível (0 bindings), estado de erro em só ~5 de 150 campos (3 implementações locais duplicadas), desabilitado indistinguível do habilitado | [support.py:528](src/ui/support.py:528), [settings.py:252](src/ui/screens/settings.py:252), [tournament_settings_ui.py:586](src/ui/screens/tournament_settings_ui.py:586) | Alto |
| P3-5 | OptionMenu tem anatomia de botão (bloco de cor sólida); `CTkComboBox` (anatomia de campo) nunca usado; calendário do date field com 3ª linguagem visual e tinta cravada | [club_members_ui.py:69](src/ui/screens/club_members_ui.py:69), [support.py:617](src/ui/support.py:617) | Médio |
| P3-6 | Placeholder em só 56/150 campos; nenhuma `font=` em campo; 3 famílias tipográficas coexistem (Roboto/Segoe UI/Inter); 286/332 labels sem cor tokenizada | grep validado | Médio |
| P3-7 | Muro de **25 botões idênticos** na tela Jogadores via `_grid_form_buttons` (15 call-sites); adoção das factories de botão em 17% (35 vs 170 crus) | [tournament_players/view.py:198](src/ui/screens/tournament_players/view.py:198), [app.py:1018](src/ui/app.py:1018) | Alto |
| P3-8 | `_show_info` (77×) manda para toast efêmero (320px/3,5s) conteúdo que precisa ser lido/copiado — URL do servidor QR, caminho do backup, narrativa de desempate — e validações de erro (pintadas de verde) | [support.py:349](src/ui/support.py:349), [pairing_results_ui.py:1262](src/ui/screens/pairing_results_ui.py:1262) | Alto |
| P3-9 | 57 tabelas sem zebra (tokens `THEME_TREE_EVEN/ODD` existem e não são aplicados), sem ordenação por cabeçalho, sem empty state, com scrollbar horizontal permanente (`stretch=False`) | [app.py:720-750](src/ui/app.py:720) | Alto |
| P3-10 | 21 diálogos ad-hoc fora de `components/dialogs.py`: ~16 sem Esc, 22 `geometry()` fixos que ignoram `ui_scale_percent` (120% padrão), ordem/cor de botões contraditória (Cancelar à direita, saída segura verde, diálogo sem botão de saída) | [pairing_results_ui.py:1210](src/ui/screens/pairing_results_ui.py:1210), [settings_users_ui.py:37](src/ui/screens/settings_users_ui.py:37) | Alto |
| P3-11 | Loading só na statusbar (barra de 6px longe da ação); `busy_widget` opcional em `_run_background` → duplo clique dispara a operação 2× | [components/busy.py](src/ui/components/busy.py), [pairings.py:394](src/ui/screens/pairings.py:394) | Médio |
| P3-12 | Três padrões de formulário (grid com aritmética manual de linhas, `_settings_stack`, `pack`); formulários de 14–25 campos sem nenhuma seção; larguras de painel divergentes (272/280/292) | [tournaments/view.py:111](src/ui/screens/tournaments/view.py:111) | Médio |
| P3-13 | Ordem de Tab = ordem de criação (0 `takefocus` no app); `Return` não submete formulários; foco de botão invisível — ESPEC §6 descumprida | grep validado | Médio |
| P3-14 | `tk.Menu` com 31 itens hardcoded paralelo ao registro (rótulos divergem da sidebar); sidebar **some** abaixo de 1.040px em vez de virar rail — notebook 1366px perde a navegação | [app.py:413-486](src/ui/app.py:413), [shell.py:396](src/ui/shell.py:396) | Médio |
| P3-15 | Regressão de acentuação: ~26 rótulos visíveis sem acento, a começar pela tela Início ("Início", "ação", "pendência") — F3.5 corrigiu 93 e não deixou lint | [screens/home.py:56](src/ui/screens/home.py:56) | Médio |
| P3-16 | Defeitos pontuais visíveis nos screenshots: botões com texto cortado no Painel do árbitro ("justes de pontos (TRF25"), "None" literal em coluna de tabela, valor de data corrompido na Config. do torneio ("2026-05-182026-06-07") | `docs/manual_screenshots/` | Médio |

---

## 2. Fases de implementação

Cada tarefa: **esforço** · **impacto** · **risco** · **depende de** · **aceite**.

### Fase 0 — Fundação de tokens e componentes (baixo risco) · ~5 dias

> **Status (2026-06-25): fundação CONCLUÍDA e validada** — app sobe sem crash, imports
> OK. A _criação_ dos componentes/tokens está pronta; a _adoção ampla_ nas telas
> (tooltip em todas as ações, danger nos formulários, empty states nas listagens) segue
> como trabalho contínuo, entrelaçado com as Fases 2–3.

| ID | Tarefa | Status | Entregue |
|----|--------|--------|----------|
| F0.1 | Tokens `SPACE_*` na camada de tema (P2-4) | ✅ Criado | `SPACE_XS..XL` em [support.py](src/ui/support.py) |
| F0.2 | _Factories_ `primary/secondary/danger_button` (P2-5) | ✅ Criado · adoção ⏳ | [components/buttons.py](src/ui/components/buttons.py) |
| F0.3 | Componente `Tooltip` próprio (P1-2) | ✅ Criado · adoção ⏳ | [components/tooltip.py](src/ui/components/tooltip.py) |
| F0.4 | `EmptyState` + CTA (P1-9) | ✅ Criado · 1 adoção | [components/empty_state.py](src/ui/components/empty_state.py); piloto em `_require_tournament` |
| F0.5 | Remover temas órfãos + extrair modal (P2-7, P2-10) | ✅ Feito | 4 JSON removidos; [components/donation.py](src/ui/components/donation.py) |

**Adoção concluída (2026-06-25):**
- `danger_button` em **9 ações destrutivas / 6 telas** (tournaments, admin_calendar,
  admin_training, settings_users, club_members, pairing_results "Excluir rodada") —
  **eliminou todos os literais de cor** `#a3423c`/`#822f2a`/`"red"` (P2-3 e P2-1 parcial:
  0 ocorrências restantes em `src/ui`). Confirmado visualmente: "Excluir rodada" destacado.
- `Tooltip` (helper `_tip_btn`) nos botões crípticos da toolbar de Rodadas (QR, súmulas,
  cartões). Cobertura total dos tooltips da toolbar converge com **F2.1**.
- `EmptyState` (com CTA navegável) no Dashboard (avisos/eventos) e em `_require_tournament`
  (~8 telas de torneio). Bônus: `text_color` do erro de login tokenizado (`THEME_DANGER`).

A camada `src/ui/components/` é a fundação para as telas migradas.

### Fase 1 — Refatoração estrutural (incremental) · ~10–12 dias

> **Sem _big-bang_.** Extrai serviços de tema/navegação, depois migra **uma tela-piloto**
> e valida o padrão antes de propagar.

> **Status (2026-07-25): F1.1 CONCLUÍDA.** Nova camada
> [`src/ui/theme.py`](src/ui/theme.py): tokens de cor/tipografia/espaçamento,
> presets, temas curados e um registro de listeners (`on_theme_change` /
> `notify_theme_change`). O `_propagate_theme_globals` **morreu** — não há mais
> reescrita de `sys.modules`. A troca de preset alcança quem já importou o token
> porque `ColorToken` é uma lista de dois elementos **mutada no lugar**: quem fez
> `from ..support import *` guarda a referência ao mesmo objeto. O customtkinter
> aceita lista de cores nativamente (é como os temas JSON dele já vêm), então não
> houve adaptação nas telas. `support.py` re-exporta os nomes só enquanto as telas
> usam `import *` (some na F1.6); `components/` e `app.py` já importam de `theme`.
> Cobertura em [tests/test_ui_theme.py](tests/test_ui_theme.py), incluindo a
> garantia de que o hack não volta.

> **Status (2026-07-25): F1.2 CONCLUÍDA.** Aplicar tema deixou de **destruir e
> recriar** `statusbar` e `content` (P0-6): agora é `configure()` widget a
> widget, em [`restyle.py`](src/ui/restyle.py). Como nada é recriado, foco,
> scroll e seleção continuam onde estavam — por construção, não por esforço.
> O ponto delicado eram as duas origens de cor: **token** (já mutado pela F1.1,
> bastava repintar) e **padrão do `ThemeManager`** (copiado para dentro do widget
> quando ele nasceu). Para o segundo, `snapshot_defaults()` tira um retrato
> **antes** da troca e só acompanha quem ainda seguia o padrão antigo — um botão
> de perigo mantém o vermelho, em vez de virar accent. Verificado medindo a cor
> **desenhada** no canvas, não a pedida via `cget`.
>
> **Gap adjacente, agora mais visível:** a cor de seleção da `ttk.Treeview` é
> `#334155` fixo e não acompanha o tema — a linha selecionada fica azul-ardósia
> sobre um tema verde. É dívida pré-existente (P2-1) e cabe na **F3.3**.

> **Status (2026-07-25): F1.3 e F1.4 CONCLUÍDAS.** [`navigation.py`](src/ui/navigation.py)
> passa a ser o **registro único** de destinos (`Destination` como dado puro,
> antes duplicado entre o `tk.Menu` e o command palette) mais o `Navigator`
> (`go` / `refresh_current` / `record`). O F5 virou `refresh_current()`; a paleta
> deriva do registro; `_current_view_method` continua legível pelas telas legadas
> como propriedade. O módulo **não importa Tk**, então navegação e busca (que
> ignora acento e caixa) são testáveis sem abrir janela.
> [`shell.py`](src/ui/shell.py) recebeu a casca — conteúdo, statusbar, toasts,
> progresso, atalhos, command palette e a ligação com o `Navigator` —, e
> `AlbericusApp` herda dela **coexistindo com os 14 mixins**, sem _big-bang_.
> `app.py` caiu de ~1.200 para ~800 linhas. Um teste garante o arranjo: a casca é
> dona da cromagem, não conhece nenhuma tela e não importa `screens/`.

| ID | Tarefa | Esforço | Impacto | Risco | Depende | Aceite |
|----|--------|---------|---------|-------|---------|--------|
| ✅ F1.1 | `theme.py` (tokens + `on_change` listener); matar `_propagate_theme_globals` (P0-5) | 2d | A | M | — | Tokens importados de `theme`; sem `sys.modules` hack |
| ✅ F1.2 | Tema sem destroy/rebuild: `restyle()` por `configure()` (P0-6) | 3d | A | **M-A** | F1.1 | Trocar tema preserva foco/scroll/seleção |
| ✅ F1.3 | `Navigator` + registro único de destinos (de `_command_palette_actions`) (P0-1) | 2d | A | M | — | Navegação central; F5 via `refresh_current()` |
| ✅ F1.4 | `AppShell` (casca fina) coexistindo com mixins legados (P0-1) | 2d | A | M | F1.3 | App sobe via shell; mixins ainda funcionam |
| ✅ F1.5 | **Piloto**: migrar 1 tela para View/Controller/State + `dataclass` (P0-2, P0-3) | 3d | A | M | F1.4 | Tela testável sem subir app; zero `{"value":None}` |
| ✅ F1.6 | Imports explícitos na tela-piloto + 2 telas; lint anti-wildcard no CI (P0-4) | 1,5d | M | B | F1.5 | CI falha em novo `import *` |

> Após o piloto, cada tela-monstro migrada vira um épico próprio no backlog
> (`pairing_results_ui` → `screens/pairings/{view,controller,state}.py`, etc.).

> **Status (2026-07-25): F1.6 e F3.3 CONCLUÍDAS — com o gate de pé antes.**
> O `ruff check .` acusava **193 erros** e não havia CI: as duas tarefas pediam
> "lint no CI" que não existia. Primeiro o gate ficou verde (motor Gacrux
> vendorizado excluído do lint — é código de terceiro; bench de stress com
> per-file-ignore justificado; o resto corrigido de fato), depois veio
> [`.github/workflows/quality.yml`](.github/workflows/quality.yml): compilação,
> ruff, mypy, convenções de UI e os **644 testes sem janela** a cada push. As 108
> asserções que abrem janela ganharam o marcador `gui` e seguem rodando no
> Windows, onde o app é entregue.
>
> **F1.6:** `audit.py`, `home.py` e `reports.py` migradas para imports
> explícitos; as demais 21 ficam numa **linha de base que só encolhe** — um
> `import *` novo reprova, e uma tela migrada que sair da lista também reprova
> (a base não envelhece sozinha).
>
> **Atualização (2026-12-02): linha de base zerada.** As 12 que sobravam
> (`app.py` entre elas) trocaram o `*` por imports explícitos de forma
> mecânica: tirar a linha, pedir ao `ruff` os nomes que ficaram indefinidos e
> importar exatamente esses do `support` — nenhum nome ficou sem origem. Antes,
> um mapeamento do que **código de fora** alcança nesses módulos (testes que
> trocam `filedialog`, `alert_dialog`, `FriendlyModeService`...) confirmou que
> nada dependia de um nome que só a estrela trazia. `WILDCARD_PERMITIDO`
> ficou vazio: `import *` novo reprova.
>
> **F3.3:** zero cor ou fonte cravada em `src/ui/screens`. A regra adotada é
> **nomear é permitido, embutir não**: as cores do Modo Projetor viraram uma
> paleta nomeada (contraste fixo, alheio ao tema — quem vê é a sala), o verde do
> WhatsApp virou constante de marca, e as cores-padrão do diploma viraram
> constante de **dado**. O resto virou token. Junto veio o gap que a F1.2 tinha
> exposto: as tabelas eram pintadas com valores fixos de modo escuro — agora há
> tokens de `Treeview` e `RESULT_STATE_COLORS`, resolvidos por `pick()`, e a
> tabela finalmente acompanha o tema claro.
>
> O lint tem [testes próprios](tests/test_ui_conventions_lint.py) que o fazem
> **reprovar de propósito**: um lint que nunca falha é decoração.

> **Status (2026-07-25): F1.5 CONCLUÍDA — o padrão está provado.**
> A tela de **Árbitros** virou pacote
> [`screens/referees/`](src/ui/screens/referees/): `state.py` (dado puro),
> `controller.py` (decide e fala com o serviço) e `view.py` (monta widgets e faz
> a ponte). Nem o estado nem o controlador importam Tk — os **18 testes** da
> tela rodam em milissegundos, sem abrir janela, que é o aceite da tarefa.
> O `{"value": None}` sumiu: o formulário é um `dataclass` congelado, e a view
> guarda a versão corrente por `nonlocal`. Detalhe que o próprio teste pegou: na
> primeira tentativa eu havia trocado o dicionário de estado por **outro
> dicionário** — a asserção reprovou e o `nonlocal` entrou no lugar.
> Ganhos que a fatia expôs de graça: campo nulo virava a palavra "None" no
> formulário, e o payload agora manda `active` como 0/1 (o banco guarda inteiro).
> Import externo intacto: `from .screens.referees import RefereePagesMixin`.
>
> **Próximo passo é o B-6**: cada tela-monstro migra seguindo este molde.

### Fase 2 — UX e feedback (salto de percepção) · ~7 dias

> O que mais muda a sensação de "profissional" no uso diário. Boa parte independe da Fase 1.
>
> **Status (2026-06-25): F2.1 CONCLUÍDA.** Toolbar de Rodadas hierarquizada — 1
> ação primária preenchida (`Gerar próxima rodada`), `Exportar ▾`/`Mais ▾`
> recolhem as 11 secundárias (exportar/imprimir/súmulas/cartões e
> pré-visualizar/fechar/trocar cores·jogador/QR), `Excluir rodada` isolado à
> direita e `Modo Projetor` com destaque próprio; tooltips em todas as ações
> visíveis. Aceite atendido (≤6 ações visíveis; destrutivo separado). Novo
> componente reutilizável [`menu_button`](src/ui/components/menu_button.py) +
> `tip=` nas factories de botão. Restam F2.3–F2.5.
>
> **Status (2026-06-25): F2.2 CONCLUÍDA.** Eliminados os 26 `messagebox` nativos de
> `src/ui` (0 chamadas restantes). Novo [`dialogs`](src/ui/components/dialogs.py)
> temático: `confirm_dialog` (Sim/Não, `danger=` recolore), `tri_state_dialog`
> (Sim/Não/Cancelar) e `alert_dialog` (OK) — bloqueantes, com `grab` salvo/restaurado
> p/ abrir sobre outro modal. Helpers de feedback unificados em `ErrorCatchingMixin`:
> info/aviso/erro recuperável viram **toast** (ou alerta bloqueante quando há modal
> aberto, senão o toast ficaria escondido); erro inesperado vira modal com código+log.
> `_show_error` agora é único (removidas as cópias de `app.py` e a antiga do mixin),
> aceita `str|Exceção` via `_classify_error` puro — corrige bug latente em que
> `_show_error("texto")` exibia "Erro inesperado". `_confirm_action` ganhou `danger=`.
> **Revisão pós-implementação:** `Enter` ficou **inerte** em diálogo destrutivo (só
> confirma no clique — evita exclusão por Enter reflexo, ESPEC §6); rótulos padrão
> acentuados ("Não") já nascendo em conformidade com **F3.5**; novo token
> `THEME_WARNING`/`THEME_WARNING_TEXT` eliminou as duas cores de aviso divergentes e
> hardcoded (toast × diálogo — adianta parte de **P2-1**); cobertura em
> [tests/test_ui_dialogs.py](tests/test_ui_dialogs.py) (11 testes: retorno de cada
> botão, Esc/Enter, Enter inerte em destrutivo, modal-sobre-modal com `grab`
> restaurado). Pendências conhecidas: `_show_toast` ainda vive em `app.py` e é
> chamado por `hasattr` a partir do mixin (mover p/ `components/toast.py` destrava
> **F2.4**); `support ↔ components` só não cicla por imports dentro de função —
> resolve em **F1.1** (`theme.py`).

> **Status (2026-07-25): F2.3 CONCLUÍDA.** Zero `threading.Thread` cru em `src/ui` —
> os 4 restantes (sync de ratings online, envio simples e disparo em massa de e-mail,
> download da lista FIDE) passaram pelo helper único `_run_background`, junto com a
> importação CBX, que era **síncrona** e travava a janela. `_generate_round` e
> `_preview_next_round` também saíram da thread da UI: permissão e confirmações
> continuam no laço principal (abrem modal), só o emparceiramento vai para o
> background — era o congelamento mais visível do dia a dia (P1-3). Novo
> [`BusyIndicator`](src/ui/components/busy.py): barra indeterminada na statusbar,
> **com contagem de tarefas** (N ações simultâneas → uma barra; só o fim da última
> a esconde), ligada/desligada dentro do próprio `_run_background` — nenhuma tela
> precisa saber que ela existe. Erro em background já cai no `_show_error`
> unificado da F2.2, ou seja, vira toast. Cobertura em
> [tests/test_ui_busy.py](tests/test_ui_busy.py).

> **Status (2026-07-25): F2.4 e F2.5 CONCLUÍDAS — Fase 2 fechada.** O toast saiu de
> `app.py` para [`components/toast.py`](src/ui/components/toast.py) (`ToastStack`) e
> ganhou **botão de ação**; `_show_toast` virou delegador fino, então os 60+
> call-sites e os stubs de teste seguem intactos. Isso resolve também a inversão de
> camada apontada na revisão da F2.2. Novo helper `_delete_with_undo` no mixin:
> exclui, oferece "Desfazer" e recria o registro a partir de um retrato tirado
> **antes** da exclusão. Aplicado nas três exclusões sem dependentes do painel de
> arbitragem (ajuste de pontos, bye solicitado, proibição de emparceiramento),
> individual e equipes. **Exclusão com cascata continua sem undo**, por decisão da
> ESPEC §5.1 — passar `restore=None` mantém só a confirmação explícita; o id
> recriado difere do original, então o retrato só serve para registros folha.
> F2.5: KPI clicável ganhou realce de borda no hover, com a borda sempre presente
> (na cor do painel) para o realce não deslocar o layout em 1px, e uma checagem de
> `winfo_containing` para o realce não piscar ao passar do card para os rótulos.
>
> **Achado de infraestrutura de teste.** Ao rodar os arquivos de UI juntos, a suíte
> de toast era **inteiramente pulada** (7 `skipTest` silenciosos): `after` órfãos de
> uma raiz Tk destruída atrapalham a criação da raiz do arquivo seguinte, que falha
> com `couldn't read init.tcl`. `cancel_pending_callbacks` foi extraído de
> `test_ui_layout` para [tests/support/ctk_cleanup.py](tests/support/ctk_cleanup.py)
> e agora é usado por todos os arquivos de UI antes do `destroy()` — era por ter
> esse cancelamento que `test_ui_layout` nunca falhava. **Resolvido o pulo em
> massa**; restam ~2 skips intermitentes (de ~640 testes) na criação da raiz
> dentro do próprio `test_ui_layout`, que já existiam antes. Uma "âncora" de raiz
> Tk na sessão foi testada e **não** serve: ela vira o `_default_root` do tkinter
> e os menus da `AlbericusApp` passam para o interpretador errado, quebrando ~6
> testes (registrado em `tests/conftest.py` para ninguém repetir a tentativa).

| ID | Tarefa | Esforço | Impacto | Risco | Depende | Aceite |
|----|--------|---------|---------|-------|---------|--------|
| ✅ F2.1 | Hierarquizar a toolbar de Rodadas: primárias/`Exportar▾`/`Mais▾`/danger isolado (P1-1) | 2d | A | B | F0.2 | ≤6 ações visíveis; destrutivo separado |
| ✅ F2.2 | Confirmação CTk + toast de erro; remover `messagebox` (P1-4); unificar `_show_error` | 1,5d | A | B | F0.2 | Zero `messagebox` em telas migradas |
| ✅ F2.3 | Progresso em ações longas + migrar 4 threads crus p/ `_run_background` (P1-3, P1-5) | 2d | A | M | — | Botão desabilita + spinner; erro vira toast |
| ✅ F2.4 | Undo em exclusões via toast com ação (P1-6) | 1,5d | A | M | F2.2 | "Excluído · Desfazer" onde aplicável |
| ✅ F2.5 | Hover visual em KPI cards clicáveis (P1-10) | 0,5d | M | B | — | Cursor + realce no hover |

### Fase 3 — Navegação e polish (diferenciação) · ~8 dias

> **Status (2026-07-25): F3.1 CONCLUÍDA.** Sidebar persistente em
> [`components/sidebar.py`](src/ui/components/sidebar.py), espelhando o registro
> da F1.3 — acrescentar destino em `DESTINATIONS` o faz aparecer na barra, sem
> lista paralela. Grupos (Clube · Treinamento · Gestão · Torneio · Ferramentas ·
> Configurações), ícones e **item ativo destacado**, inclusive quando a tela é
> aberta por atalho, pela paleta ou por um botão da própria tela (a barra assina
> `Navigator.subscribe`). O `tk.Menu` permanece como fallback.
>
> **A barra é responsiva, e não por enfeite:** a suíte reprovou a primeira versão
> — com 235px à esquerda, telas densas empurravam botão para fora da janela. A
> medição mostrou que a **Exportar** sozinha pede ~1.375px de conteúdo. Daí os
> três modos: `full` (≥1500px reais), `rail` só com ícones e tooltip (≥1440) e
> `hidden` abaixo disso, quando o menu volta a ser a navegação. Registrado como
> **B-8**: a tela Exportar merece um layout mais estreito — hoje é ela que
> define o limiar.
>
> **Status (2026-07-25): F3.2 CONCLUÍDA.** O app deixa de abrir no cadastro
> "Perfil do Clube" e passa a abrir em **Início**, com as pendências acionáveis
> do momento e um botão que leva direto onde cada uma se resolve (*deep link*
> pelo registro da F1.3). As regras ficam em [`home.py`](src/ui/home.py), **puras
> e sem Tk** — `HomeSnapshot` é dado simples e `build_pendencies` decide o quê e
> em que ordem; a tela ([`screens/home.py`](src/ui/screens/home.py)) só lê o banco
> e desenha. Cobertas: arbitragem bloqueante, QR aguardando aprovação, resultados
> a lançar, torneio sem rodadas (mandando **inscrever** quando nem jogador há —
> gerar rodada não destravaria), torneio concluído → diplomas, mensalidades em
> atraso e próximo evento. Sem nada pendente, a tela diz "Tudo em dia" em vez de
> ficar vazia. Cada leitura do estado é isolada: um serviço com problema vira
> ausência daquele dado, não tela em branco. Um teste garante que **todo destino
> de pendência existe no registro** — deep link quebrado seria pior que pendência
> nenhuma.

| ID | Tarefa | Esforço | Impacto | Risco | Depende | Aceite |
|----|--------|---------|---------|-------|---------|--------|
| ✅ F3.1 | Sidebar persistente com grupos + item ativo (P1-7) | 4d | A | M | F1.3 | Navegação primária visual; menu vira fallback |
| ✅ F3.2 | Dashboard contextual pós-login (pendências acionáveis) (P1-8) | 3d | A | M | F1.3 | Abre em pendências com deep-link |
| ✅ F3.3 | Tokenizar cores/fonts: 58 hex + 23 fonts + `#a3423c` (P2-1,2,3) + lint CI | 2d | M | B | F1.1 | CI barra novos literais em `screens/` |
| ✅ F3.4 | Modo Livre "não mostrar de novo" (P1-11); Aulas/Exercícios → "(em breve)" (P1-12) | 0,5d | M | B | — | Sem fricção repetida; rótulo claro |
| ✅ F3.5 | Corrigir acentuação das labels visíveis (P2-8) | 0,5d | M | B | — | "Configurações/Aparência/Segurança" |
| ✅ F3.6 | Login com split layout + branding + versão (P2-6) | 1d | B | B | — | Layout dividido; espaço p/ "primeiro acesso" |

> **Status (2026-07-25): F3.4 e F3.5 CONCLUÍDAS.** O aviso do Modo Livre ganhou
> "Não mostrar novamente" (persistido em `free_mode_notice_hidden`); marcada a
> caixa, o menu passa direto à criação — que **continua pedindo o nome**, então
> nada é criado sem confirmação. A escolha vale nos dois caminhos de saída
> (Iniciar e Cancelar). Aulas/Exercícios viraram "Aulas (em breve)" —
> desabilitado sem explicação lê como quebrado, não como escopo. F3.5 acentuou
> **93 rótulos curtos** em `src/ui` (incluindo Configurações/Aparência/Segurança
> do critério de aceite). Fronteira deliberada: só rótulos, não frases de
> diálogo — reescrever mensagens inteiras é trabalho do catálogo i18n (**B-3**).
> **Divergência conhecida:** cabeçalhos de exportação em `src/services/export_*`
> seguem sem acento (ver **B-7**) — mexer neles altera arquivo entregue e
> formato consumido por terceiros, o que não cabe nesta tarefa.

> **Status (2026-07-25): F3.6 CONCLUÍDA — Fases 0 a 3 encerradas.** O login era
> uma caixa de 420×400 sem espaço para nada. Agora são duas faixas: marca à
> esquerda (logo, nome, propósito) e formulário à direita, com um botão
> **"Primeiro acesso?"** que explica onde se cadastra um operador — **sem
> revelar credencial**, porque senha na tela de login é convite a nunca trocá-lá
> (há teste guardando isso). A versão saiu do título cravado e ganhou fonte
> única em [`src/core/version.py`](src/core/version.py); o rodapé mostra
> `v1.0 · banco v43`, e a versão do schema encurta muito o diagnóstico de um
> chamado. Divergência a resolver quando for publicar: o `pyproject.toml` diz
> `0.1.0` (versão de empacotamento) — os dois números precisam contar a mesma
> história.

### Fase 4 — Backlog em execução

- ✅ **B-1** Persistência de layout de colunas por usuário (P2-9).
- ✅ **B-2** Auditoria de contraste WCAG AA + preset alto contraste (P2-11).
- ✅ **B-3** i18n: catálogo `i18n/pt_BR.json` + a cromagem migrada (P2-12).
  **Continuação:** as telas da B-6 migraram o texto junto (o catálogo passou
  de 1.400 chaves). Seguem com texto literal as telas que a B-6 não abriu —
  calendário/ranking, clube, comunicação, painel, relatórios, configurações
  gerais e de usuários, integrações, biblioteca, auditoria e o modo livre;
  migram quando cada uma for aberta de qualquer forma.
- ✅ **B-4** `Treeview` grande (P2-13) — medida e adiada; ver o status abaixo.
- ✅ **B-5** Cache de figuras matplotlib quando dados não mudam (P2-14).
- ✅ **B-6** Migrar telas-monstro para 3 camadas (continuação de F1.5) —
  **concluída em 2026-12-02**: as cinco posições da fila mais a Configuração
  do torneio, que tinha passado de 1.000 linhas fora da fila; e a `view.py`
  de Rodadas (1.682 linhas) dividida por área; e `club.py` (889). Nenhum
  arquivo de tela passa de 750 linhas. As duas dívidas que ficavam com item
  próprio — `import *` (F1.6) e `busy_widget` (F5.9) — foram zeradas logo
  depois; as duas linhas de base estão vazias.
- ✅ **B-7** Acentuar cabeçalhos/títulos de `src/services/export_*` (F3.5) — a
  decisão de compatibilidade foi tomada: acentuar **inclusive CSV/XLSX**, com
  fronteira ASCII no pacote Access, TRF e PGN. Ver o status abaixo.
- ✅ **B-8** Estreitar o layout da tela **Exportar** — feito; o gargalo mudou de
  dono (ver o status abaixo). **Continuação CONCLUÍDA:** as cinco telas
  administrativas densas (Ranking interno, Financeiro, Calendário, Exercícios,
  Relatórios) deixaram de definir o limiar — a faixa de filtros agora quebra em
  linhas. **Segunda continuação CONCLUÍDA:** o Painel de Arbitragem saiu do
  caminho junto com a B-6, e a faixa que quebra linha ganhou o conserto que
  faltava (ver o status de 2026-07-27). O próximo dono é a tela de **Rodadas**,
  que já é a próxima da fila da B-6.

> **Status (2026-07-25): B-4 — a medição desmentiu a premissa; virtualização
> NÃO foi implementada.** O achado P2-13 dizia "lento em 1.000+ linhas". Medido:
>
> | jogadores | abrir a tela | só as linhas | fatia |
> |---|---|---|---|
> | 1.200 | 849 ms | 11 ms | 1,3% |
> | 3.000 | 597 ms | 20 ms | 3,3% |
> | 6.000 | 677 ms | 42 ms | 6,3% |
>
> O custo da tela é **praticamente constante** e não vem da tabela: vem de
> montar os widgets do formulário (14 campos, `CTkOptionMenu`, scrollbars) a
> cada visita — no perfil, quatro `CTkOptionMenu` sozinhos custam 157 ms.
> Virtualizar a tabela atacaria 6% do problema, cobrando complexidade e tirando
> do usuário a rolagem contínua. **Adiada com número, não com opinião**, e com
> um teste que reprova se encher 5.000 linhas passar do orçamento — a hora de
> virtualizar volta à pauta sozinha.
>
> O que a medição mostrou que **de fato** cresce com a base é o caminho por
> tecla: cada `<KeyRelease>` numa busca esvazia a tabela e reinsere tudo. Daí
> [`components/debounce.py`](src/ui/components/debounce.py) — agendamento
> injetado, testável sem janela — aplicado nas **14 caixas de busca e filtro de
> data**. A paleta de comandos ficou de fora de propósito: a lista é curta e
> qualquer atraso ali seria sentido como travamento.
>
> **Achado de infraestrutura de teste, e este é o mais sério.** Ao debouncear a
> busca da arbitragem, o teste que a cobria continuou verde — porque ele nunca
> havia buscado. Três detalhes silenciosos: o `bind` vive no `tk.Entry` **de
> dentro** do `CTkEntry`; evento de tecla **sem `keysym`** o Tk descarta; e sem
> **foco** ele também não é entregue. Nenhum levanta erro. A asserção antiga
> (`"mesa 1"` → 2 linhas) media a tabela **não filtrada**. Agora há
> [`tests/support/ui_input.py`](tests/support/ui_input.py) (`type_into`) e o
> teste exige filtro de verdade (0 de 2) mais o `flush()` do adiamento.

> **Status (2026-07-25): B-2 CONCLUÍDA — 77 reprovações viraram zero.**
> A auditoria foi escrita antes das correções, e o número dizia tudo: **77
> pares abaixo de AA nos 6 temas curados**. O pior deles era o rótulo do botão
> primário com accent âmbar no modo escuro — **1,30:1**, texto que só existia
> no código.
>
> A parte difícil não é a conta (dez linhas de WCAG em
> [`contrast.py`](src/ui/contrast.py)), é o **contrato**: saber que o texto de
> ajuda cai sobre o painel, e que o painel muda com o preset de frames.
> [`theme_audit.py`](src/ui/theme_audit.py) declara os 33 encontros de cor que
> a tela produz; par que existe e não está lá é ponto cego.
>
> Três causas explicaram quase tudo:
> 1. **Tinta cravada.** O branco fixo do toast e o cinza padrão do customtkinter
>    (`#DCE4EE`) não sabem sobre o que estão. Agora a tinta é **calculada**
>    (`best_ink`): botão amarelo nasce com texto escuro, botão índigo com texto
>    claro, sem tabela de exceções para alguém esquecer de atualizar.
> 2. **Accents na faixa errada.** Os tons 500 nascem para fundo escuro; sobre
>    painel claro nenhum dos 15 alcançava os 3:1 de componente — nem o azul
>    padrão (2,99:1). A face clara foi para a faixa 600/700.
> 3. **Cinzas apagados demais.** `#94A3B8` em "bye"/"anulado" dava 2,34:1 sobre
>    linha clara. Discreto continua discreto em `#5C6B80`; o que ele não pode é
>    ser ilegível, porque "anulado" muda o que o árbitro faz com aquela mesa.
>
> Resultado: **0 reprovações** nos temas curados e — efeito colateral do item 2
> — nas **5.070 combinações** que o modo avançado permite montar. O preset
> **Alto Contraste** entrou como tema curado e é o único cobrado em **AAA
> (7:1)** nas superfícies (pior par: 12,77:1); para isso, `apply_bg_preset`
> passou a aceitar override de cor de texto, e a devolvê-lá ao sair — senão o
> preto puro grudaria no tema seguinte. 21 testes, nenhum abre janela.

> **Status (2026-07-26): B-7 CONCLUÍDA.** A F3.5 tinha deixado isto de fora
> porque mexe em **arquivo entregue**. A decisão tomada: **acentuar tudo que
> gente lê**, inclusive CSV e XLSX — num app de clube, cabeçalho casado com a
> tela vale mais do que a hipótese de um script de terceiro que faz *match* por
> texto exato.
>
> **A parte que exigiu desenho foi a fronteira.** O pacote **Access** reusa os
> **mesmos** construtores de seção das exportações para humanos, e ali o texto
> vira nome de coluna de CSV lido por driver ODBC com `schema.ini` — acento é
> risco de importação, não polimento. A saída não foi manter duas listas de
> cabeçalhos (que divergem no primeiro descuido): a lista é **uma só**,
> acentuada, e [`text_ascii.py`](src/services/text_ascii.py) dobra para ASCII
> **no ponto de entrega**. A regra fica visível no código — quem exporta para
> máquina chama `to_ascii`; quem exporta para gente, não.
>
> TRF/Chess-Results e PGN não passam pelos construtores de seção (vão pelos
> `federation_exporters`), então continuaram ASCII sem esforço; o **JSON
> público** usa chaves em inglês, e por isso nunca esteve em risco.
>
> 281 literais acentuados em 8 módulos. Onze testes foram atualizados por
> asserirem o texto antigo — é exatamente o que muda quando se muda um arquivo
> entregue. Um deles, o do pacote Access, passou a **exigir ASCII** com um
> comentário dizendo por quê: era o único que poderia regredir em silêncio, já
> que quem descobriria seria o usuário, na hora de importar.

> **Status (2026-07-25): B-8 CONCLUÍDA — e o gargalo mudou de dono.** A tela
> **Exportar** punha os três seletores e as três ações numa linha só e pedia
> **1.360px**; empilhar as ações numa linha própria derrubou a exigência dela
> para **menos de 1.000px**. Mas a medição seguinte mostrou que ela nem era o
> problema inteiro: em **toda** tela de torneio, o único widget fora da janela
> era sempre o mesmo — o último item ("Diplomas") da **barra do torneio**, oito
> botões de 112px numa linha rígida de ~950px. Agora ela quebra em quantas
> linhas couberem, recalculando na mesma carona do `<Configure>` que a sidebar
> já usa. Quebrar custa ~38px de altura, que sobra; insistir numa linha custa um
> botão inacessível, que não tem substituto visível.
>
> **Limiares remedidos com as 23 telas do smoke**, e não só com as de torneio —
> foi aí que apareceu o novo dono do gargalo: as telas **administrativas
> densas** (Ranking interno, Financeiro, Calendário, Exercícios, Relatórios).
>
> | modo da sidebar | antes | depois |
> |---|---|---|
> | completa | 1.500px | **1.416px** |
> | rail (só ícones) | 1.440px | **1.260px** |
>
> Ou seja: **a navegação sobrevive a 180px a menos de janela**. O ganho não é
> maior porque a Exportar deixou de ser o limite e outras cinco telas assumiram
> — registrado como continuação da B-8, com nome e número, em vez de virar
> dívida anônima.
>
> Um detalhe que o teste pegou: medir a largura pelo **cabeçalho** não funciona
> (ele nasce junto com a tela e ainda mede 1px); pelo `content`, que sobrevive à
> troca de tela, funciona.

> **Status (2026-07-26): B-8 (continuação) CONCLUÍDA — as cinco telas densas
> saíram do caminho, e a conta de quebrar linha virou componente.**
> A B-8 tinha deixado o próximo dono do gargalo com nome e número. Medido tela a
> tela, com a barra **completa** forçada e a janela encolhendo de 20 em 20
> pixels (largura real; o CTk multiplica a geometria por 1,2):
>
> | tela | antes | depois |
> |---|---|---|
> | Ranking interno | 1.416px | **768px** |
> | Painel de Arbitragem | 1.416px | 1.200px |
> | Financeiro | 1.368px | **768px** |
> | Calendário | 1.368px | **768px** |
> | Relatórios | 1.296px | **768px** |
> | Exercícios | 1.272px | 984px |
> | Inventário | 1.200px | 1.104px |
> | Treinos | 1.200px | 936px |
>
> (768px é o **piso da varredura**, não o mínimo real: abaixo disso não medi.
> E a medição precisou ser refeita: a primeira não *forçava* o modo da barra, e
> como o app esconde a sidebar em janela estreita, ela media com a barra
> escondida — números 170px otimistas demais, comparando maçã com laranja.)
>
> O defeito era o mesmo em todas: uma **faixa de filtros numa linha rígida**.
> Agora ela quebra em quantas linhas couberem — a ideia que a B-8 provou na
> barra do torneio, agora em [`components/wrap_row.py`](src/ui/components/wrap_row.py),
> com a aritmética isolada e sem Tk em [`layout.py`](src/ui/layout.py). A barra
> do torneio passou a usar a mesma conta, em vez da cópia dela.
>
> **Três achados de medição. O primeiro explica por que a versão ingênua não
> funcionava, e o segundo é o que faz a conta fechar:**
> 1. **`CTkEntry(width=190)` não ocupa 190px.** O customtkinter multiplica pela
>    escala de UI (120% por padrão) e o widget desenha 228. Comparar largura
>    pedida (lógica) com espaço disponível (real) faz a conta concluir que cabe
>    — e era também por isso que a barra do torneio quebrava tarde demais.
> 2. **O `grid` não empilha linhas independentes.** A coluna 1 tem uma largura
>    só, e é a do item mais largo que caiu nela *em qualquer linha*. Somando
>    linha a linha, a tela Relatórios "cabia"; na tela, o último campo ficava
>    **1px** fora da janela, esticado pelo vizinho de baixo. A conta agora mede
>    pelas colunas do grid, e escolhe o maior número de itens por linha que
>    ainda cabe.
> 3. **Item ocupa ~3px a mais do que pede** (borda do frame). Três pixels não
>    parecem nada; com sete itens viram vinte. A faixa erra para o lado da
>    quebra, que custa altura — e altura sobra.
>
> **Um vazamento que o próprio desenho criou, e que o teste pegou.** A faixa
> precisa medir o `content` (largura própria, vinda da janela): medir a si mesma
> não funciona, porque no grid um container fica tão largo quanto o que ele
> pede, e uma faixa em linha única *empurra* o painel para a largura dela — daí
> nunca "ver" largura menor para justificar a quebra. Mas o `content` **não**
> morre com a tela (F1.2), então cada visita deixava mais um ouvinte de
> `<Configure>` falando com widget destruído. A faixa se desliga sozinha no
> `<Destroy>`; para conseguir, escuta o canvas interno do `CTkFrame`, porque
> `CTkFrame.bind` **não devolve** o funcid e `CTkFrame.unbind` recusa receber um
> — só sabe apagar todas as ligações da sequência, levando junto as internas do
> customtkinter. Há teste contando ouvintes depois de sete visitas.
>
> | modo da sidebar | antes | depois |
> |---|---|---|
> | completa | 1.416px | **1.200px** |
> | rail (só ícones) | 1.260px | **1.040px** |
>
> Os dois limiares não ficam só no comentário: o smoke de layout passou a
> exercitar **exatamente** essas duas larguras, tela por tela. Limiar que
> envelhece reprova antes de o usuário descobrir.
>
> **Próximo dono do gargalo:** o **Painel de Arbitragem** (1.200px, no botão
> "Atualizar agora") — e ele já está na fila da **B-6**, então será atacado lá,
> com a tela aberta de qualquer forma. Depois dele vêm Inventário (1.104px) e
> Configurações do torneio (1.080px).

> **Status (2026-12-02): B-6 — Clube migrado; nenhum arquivo de tela passa de 750 linhas.**
> `club.py` (889 linhas, três telas num arquivo) virou fachada sobre
> [`screens/club_pages/`](src/ui/screens/club_pages/): `state`, `controller` e
> uma view por tela — `units` (clubes, escolas e turmas, com o painel),
> `levels` (níveis de aprendizagem) e `guardians` (responsáveis). O pacote não
> se chama `club/` porque `club.py` segue como fachada. 125 textos foram para
> o catálogo; o arquivo saiu da linha de base de `import *`.
>
> **O defeito sério:** ao abrir, a tela marcava a primeira unidade como
> selecionada **só por dentro** — o formulário aparecia vazio, como "Nova
> unidade". Quem digitava uma unidade nova e salvava **sobrescrevia a
> primeira** (`save_profile` com id faz `UPDATE`), e a turma salva em seguida
> ia para ela. Agora a primeira unidade abre selecionada na tabela, com os
> dados no formulário: o que se vê é o que se edita. Também: o painel mostra
> dinheiro em reais (era `1500.00`), "Próx. eventos" ganhou acento, "Remover
> vínculo" pede confirmação e o menu de membros não mostra mais "()" vazio.
>
> **Cobertura:** testes sem janela em
> [tests/test_ui_club_pages.py](tests/test_ui_club_pages.py) — inclusive um que
> cobra que a seleção inicial passe pela tabela —, mais o roteiro de cliques
> reais (criar unidade com outra já existente, turma, nível, responsável,
> vincular e remover vínculo).

> **Status (2026-12-02): B-6 — a view de Rodadas dividida por área.**
> A medição de fechamento da B-6 apontou a `view.py` de Rodadas: a tela já
> estava em três camadas, mas a view tinha 1.682 linhas — o mixin com ~90
> métodos que o app expõe. Ela ficou com 450 (barra da rodada, montagem e menu
> da mesa) e herda cinco sub-mixins por área:
> [`table`](src/ui/screens/pairing_results/table.py) (carregar e marcar a
> tabela), [`results`](src/ui/screens/pairing_results/results.py) (lançar e
> desfazer), [`generation`](src/ui/screens/pairing_results/generation.py)
> (gerar e prever), [`round_flow`](src/ui/screens/pairing_results/round_flow.py)
> (progresso, fechar/excluir, retratos) e
> [`delegates`](src/ui/screens/pairing_results/delegates.py) (as portas para
> os módulos de ação). O maior tem 342 linhas, e nenhum dos cinco usa
> `import *`.
>
> **Sem mudança de comportamento, por construção:** os 93 membros foram
> copiados pela AST com o texto idêntico (conferido membro a membro), e todo
> método continua no app com o mesmo nome — os testes de tela os chamam
> direto. O menu da mesa ficou na `view.py` porque um teste troca
> `view.popup_menu`. Um teste novo guarda as três coisas.
>
> **Achado de infraestrutura:** o `ruff` do projeto ignora `F401`/`I001` em
> `src/ui/screens/*` — por isso os módulos migrados herdavam imports que não
> usam. Os cinco novos foram limpos uma vez; a regra continua desligada para
> não abrir um diff em todas as telas de uma vez.

> **Status (2026-12-02): B-6 CONCLUÍDA — Configuração do torneio migrada.**
> A fila fechou com Diplomas, mas a medição de fechamento achou uma tela-monstro
> **fora** dela: `tournament_settings_ui.py`, com 1.148 linhas (cresceu depois
> de a fila ser escrita). Ela virou fachada sobre
> [`screens/tournament_settings/`](src/ui/screens/tournament_settings/):
> `state` (campos e validação, sem Tk), `controller`, `view` e uma classe por
> aba (`general`, `rules`, `prizes_schedule`), cada uma com `build` e
> `collect`. O que outras telas e os testes alcançam pelo app ficou no mixin:
> `_settings_tab`/`_settings_stack` (Configurações gerais usa),
> `_confirm_configuration` (os testes trocam) e a seção de "mudanças
> perigosas" (RGS-20). Os rótulos não mudaram — os testes de tela acham os
> campos pelo texto. 169 textos foram para o catálogo.
>
> **Defeitos que a migração achou e corrigiu:** a aceleração personalizada
> lia com `float()`, e "0,5" digitado com vírgula era recusado como "número
> inválido"; agora passa pela leitura decimal única. "Preencher agenda" com
> rodadas inválidas mostrava a mensagem crua do Python. O cabeçalho "Por
> equipes" saía **vazio**, e os campos de equipe apareciam sob "Byes
> solicitados". E três textos sem acento ("o máximo … **é** 3 rodada(s)",
> "anterior **à** data inicial", "3**º** lugar").
>
> **Fechamento da B-6:** nenhuma tela segue como um método único de mil
> linhas. Os maiores arquivos que sobravam eram a `view.py` de Rodadas (1.682
> linhas — dividida logo em seguida, ver o status acima) e `club.py` (889,
> fora da fila por estar abaixo de mil). O resto tem item próprio: 13 telas
> com `import *` (F1.6) e 8 arquivos com `_run_background` sem `busy_widget`
> (F5.9, zerada em 2026-12-02 — ver o status dela), os dois com linha de base
> que só encolhe.

> **Status (2026-12-02): B-6 — Diplomas migrada; fecha o item 4 da fila.**
> `settings_certificates_ui.py` (1.062 linhas, 30 closures) virou fachada sobre
> [`screens/certificates/`](src/ui/screens/certificates/): `state` (contextos,
> modos de destinatário, payloads e mensagens, sem Tk), `controller`, `view` e
> `style.py` (estilo, paleta e marca d'água, antes uma tupla de closures).
> 135 textos foram para o catálogo; o arquivo saiu das duas linhas de base do
> lint.
>
> **Defeitos que a migração achou e corrigiu:** a prévia gravava sempre o mesmo
> `previa_diploma.pdf` no temporário — com o primeiro PDF aberto no leitor
> (o Windows trava o arquivo), a segunda prévia falhava; agora cada prévia tem
> nome próprio. Prévia e guia de arte rodavam na thread da UI e congelavam a
> janela; agora rodam fora, e os quatro trabalhos de arquivo travam o próprio
> botão. Sem destinatário, a contagem mostrava "list index out of range".
> Escolher um torneio na tela trocava o torneio atual do app sem atualizar a
> barra do topo. "Peca de xadrez" e "Peao" ganharam acento.
>
> **Cobertura:** testes sem janela em
> [tests/test_ui_certificates.py](tests/test_ui_certificates.py), mais o
> roteiro de cliques reais (galeria, salvar, salvar como novo, duas prévias
> seguidas, guia de arte, os cinco contextos, gerar PDF com códigos,
> verificar código, exportar verificador).

> **Status (2026-12-02): B-6 — Membros migrada.**
> `club_members_ui.py` (1.028 linhas, um método) virou fachada sobre
> [`screens/members/`](src/ui/screens/members/): `state`, `controller`, `view`,
> as seis abas laterais em `tabs.py` (frequência, títulos, desligamento,
> patrimônio, integração online, contato) e importar/exportar em `files.py`.
> 133 textos foram para o catálogo; o arquivo saiu das duas linhas de base do
> lint (`import *` e os três `_run_background` sem `busy_widget`).
>
> **Defeitos que a migração achou e corrigiu:** o alerta de inadimplência
> saía **"ÔÜá INADIMPLENTE: R$ 12.50"** — o "⚠" gravado em UTF-8 e relido como
> cp850, mais o valor em formato americano; agora "⚠ INADIMPLENTE: R$ 1.234,50
> em atraso". Frequência e títulos tinham botões "Add"/"Del" em inglês, ficavam
> **mudos** sem membro selecionado ou com campo vazio, excluíam sem perguntar e
> deixavam erro de permissão escapar; agora explicam, confirmam e tratam.
> "Desligar membro" passou a pedir confirmação. O filtro de turma listava as
> turmas de todos os clubes mesmo com um clube escolhido. Exportar evolução,
> gerar modelo e importar planilha agora travam o próprio botão enquanto rodam.
>
> **Cobertura:** testes sem janela em
> [tests/test_ui_members.py](tests/test_ui_members.py); os dois testes que liam
> o arquivo antigo (`test_rg2_42_dryer_caracterizacao`,
> `test_rg2_ratings_dos_membros`) apontam para o pacote — o segundo também
> varre os rótulos do catálogo, para o botão "Importar Ratings" não voltar por
> lá. Mais o roteiro de cliques reais.

> **Status (2026-12-02): B-6 — Exercícios + Inventário migradas.**
> `admin_exercises_inventory.py` (1.172 linhas) virou fachada sobre
> [`screens/exercises/`](src/ui/screens/exercises/) e
> [`screens/inventory/`](src/ui/screens/inventory/) (empréstimo e manutenção em
> `details.py`). As peças que as quatro telas administrativas repetiam saíram
> para [`screens/shared/`](src/ui/screens/shared/): `options.OptionMenuState`
> (o menu com id por trás do rótulo) e `tables` (tabela em painel, seleção por
> id, preenchimento de campos). 130 textos foram para o catálogo.
>
> **Defeitos que a migração achou e corrigiu:** "Ativar/Inativar" tirava o
> registro da tabela (o filtro padrão é "Ativos") e o formulário seguia dizendo
> "Ativo" — salvar de novo **reativava calado**; agora o formulário relê do
> banco. A data prevista de devolução era texto livre, e o serviço só aceita
> ISO: quem digitava "10/03/2026" levava "data inválida". Custo da manutenção e
> valor de aquisição apareciam como float cru; agora em reais, e voltam ao
> campo como "1.250,50". O resumo ganhou o cartão **Atrasados**, que o serviço
> já calculava e a tela nunca mostrava.
>
> **Cobertura:** 21 testes sem janela em
> [tests/test_ui_exercises_inventory.py](tests/test_ui_exercises_inventory.py),
> mais o roteiro de cliques reais (salvar, alternar, lista, emprestar com data
> brasileira, manutenção, devolver).

> **Status (2026-12-02): B-6 — Aulas e presenças + Financeiro migradas.**
> `admin_training_finance.py` (1.263 linhas, dois métodos) virou fachada de 14
> linhas sobre dois pacotes: [`screens/training/`](src/ui/screens/training/)
> (`state`/`controller`/`view`) e [`screens/finance/`](src/ui/screens/finance/),
> com um módulo por aba (`memberships`, `cashflow`, `sponsors`) e o molde comum
> das duas abas de cadastro simples (`records`). 169 textos foram para o
> catálogo; o arquivo saiu das duas linhas de base do lint (`import *` e
> `_run_background` sem `busy_widget`).
>
> **Defeitos que a migração achou e corrigiu:** "Imprimir recibo" quebrava com
> `TypeError` (chamava o `dict` da seleção como função); a aba **Fluxo de Caixa
> não tinha botão nenhum** — salvar e excluir existiam e ninguém os chamava —,
> a data era texto livre sem validação e o tipo aparecia cru
> ("income"/"expense"); excluir transação ou patrocinador não perguntava nem
> tratava erro; e o resumo mostrava dinheiro em formato americano
> ("R$ 1,500.00"). O formato agora é `format_brl` em `src/domain/numbers.py`,
> com teste de ida e volta pela `parse_decimal_br`. Fora do escopo, e anotado:
> `reports.py` ainda formata dinheiro do jeito americano.
>
> **Cobertura:** 30 testes sem janela em
> [tests/test_ui_training_finance.py](tests/test_ui_training_finance.py), mais o
> smoke de layout/navegação, que passou sem alteração.

> **Status (2026-07-26): B-6 EM EXECUÇÃO — Torneios migrada; a fila está aqui.**
> A B-6 é épico por natureza: sete telas de 1.000 a 1.900 linhas. Migrar todas
> num passo seria trocar um diff revisável por um irrevisável, então este passo
> migra **uma tela de verdade** e prova que o molde do piloto escala — o piloto
> de Árbitros tinha 127 linhas; a tela de Torneios tem 315 só na lista.
>
> `screens/tournaments.py` virou pacote: `state.py` (regras do formulário e
> forma da linha), `controller.py` (decide e fala com os serviços, sem Tk),
> `view.py` (monta widgets) e `pages.py` — as **outras** telas do domínio,
> intactas, registradas como as próximas. O import externo não mudou.
>
> **O que a extração expôs**, e que o teste agora guarda: a tela *desabilita*
> clube e turma fora do escopo, mas desabilitar **não esvazia**. Quem escolhesse
> um clube e voltasse para "avulso" criava o torneio carregando o clube junto —
> sem nada na tela denunciando. Agora `payload()` zera o que o escopo não pede, e
> um teste cobra que "o que a tela habilita" e "o que a validação exige" saiam da
> **mesma** função. 26 testes, nenhum abre janela.
>
> **Dois achados de infraestrutura.** O lint anti-`import *` reconhecia `.` e
> `..`, mas não `...` — mover uma tela para subpacote **escapava do lint em
> silêncio**; a regex agora aceita qualquer profundidade. E um teste corrigia
> `filedialog` no módulo errado (`screens.tournaments`), funcionando só porque o
> `import *` re-exportava o nome de lá; agora aponta para quem de fato o usa.
>
> **Fila da B-6**, por ordem de valor sobre risco:
> 1. ✅ `pairing_results_ui` (1.850) — **migrada** (ver o status de 2026-07-30);
>    era também o dono do gargalo de largura (1.220px, no "Limpar"), resolvido
>    no mesmo passo;
> 2. ✅ `tournament_players_ui` (1.613) — **migrada** (ver o status abaixo);
> 3. ✅ `pairing_arbitration_ui` (1.527) — **migrada** (ver o status de 2026-07-27);
> 4. ✅ `admin_training_finance` (1.226), ✅ `admin_exercises_inventory` (1.126),
>    ✅ `club_members_ui` (1.073) e ✅ `settings_certificates_ui` (1.062) —
>    **migradas** (ver os status de 2026-12-02);
> 5. ✅ as três telas restantes de `tournaments/pages.py` (Central, Equipes,
>    árbitros do torneio) — **migradas em 2026-12-02**: `central.py`,
>    `teams/` (state/controller/view + `tpn.py`), `referees.py` e
>    `time_control.py`, cada uma com a parte pura num `*_state.py` sem Tk;
>    124 chaves no catálogo da B-3; `tests/test_ui_tournament_pages.py` (sem
>    janela). Achados: vincular/remover árbitro não tratavam a recusa do
>    serviço, e "Vincular" sem árbitro ativo ou "Remover" sem seleção ficavam
>    em silêncio.
>
> Cada uma vale um PR próprio, e o texto delas migra para o catálogo da **B-3**
> no mesmo passo: a tela vai ser aberta de qualquer forma.

> **Status (2026-07-26): B-6 — Jogadores migrada, e o molde precisou crescer.**
> A tela de Torneios cabia em três arquivos. A de Jogadores (1.613 linhas) não:
> ela **é quatro telas** empilhadas — cadastrar jogador, importar de fora, cuidar
> de rating oficial e publicar no Chess-Results —, e foi justamente empilhá-las
> que produziu o arquivo. Então o pacote
> [`screens/tournament_players/`](src/ui/screens/tournament_players/) tem as três
> camadas do molde (`state`/`controller`/`view`) **mais** um módulo por domínio
> de ação (`imports`, `forms`, `ratings`, `chess_results`) e dois de apoio
> (`dialogs`, `file_types`). Onze arquivos, o maior com **433 linhas**
> (comentário incluso); o import externo não mudou.
>
> **O achado mais sério não estava na tela, e sim na casca.** `_clear_content`
> descobre qual tela está aberta olhando o **quadro anterior da pilha**
> (`inspect.currentframe().f_back`) e anotando o nome se começar com `show_`.
> Isso valia enquanto toda tela chamava `_clear_content` de dentro do próprio
> `show_*`. Tela migrada delega para o `build()` de uma view: o quadro anterior
> passa a se chamar **"build"**, nada é anotado, e o registro continua apontando
> para a tela anterior — **sidebar destacando o item errado e F5 recarregando
> outra tela**. A tela de Torneios já tinha embarcado com esse defeito no PR
> anterior; foi um teste de tema que o denunciou aqui, ao ver `show_club` onde
> devia estar `show_players`. A correção sobe a pilha até achar o `show_*`, o
> que cobre os dois formatos sem pedir nada de quem escreve tela — e há teste
> cobrando as duas migradas **e** uma legada.
>
> **Três achados na própria tela**, todos com teste agora:
> 1. **Botões por cima dos seletores.** `_grid_form_buttons` começava na linha
>    `control_row + 7` — exatamente onde já estavam os três widgets do grupo
>    Scheveningen. Os três primeiros botões nasciam empilhados na mesma célula do
>    grid. Passou despercebido porque o painel rola: quem não desce até lá não vê.
> 2. **"Erro inesperado" para erro de digitação.** Rating "abc" virava
>    `int("abc")` → `ValueError` → modal com código de log, como se fosse falha
>    do programa. Agora `parse_rating` é puro e devolve `None`, e a validação diz
>    qual dos **três** campos de rating recusou o valor.
> 3. **Contagem em duas varreduras.** O resumo ("Total / Visíveis / Presentes")
>    era montado num laço e o filtro em outro; `rows()` devolve linhas e resumo
>    juntos, porque dois números que precisam concordar não podem ter duas fontes.
>
> **A parte de i18n (B-3) mudou uma decisão de desenho.** A primeira versão
> guardava as colunas num dicionário de *chaves* (`("players.column.id", 60)`) e
> resolvia com `t(chave)` na hora de montar. Funciona na tela e **fura o teste**:
> o `test_ui_i18n` varre chamadas `t("literal")`, então toda chave indireta
> viraria "órfã no catálogo" — ou pior, uma chave ausente só apareceria para o
> usuário. As colunas viraram **funções** que chamam `t()` literalmente e
> devolvem o título pronto. Ganho de brinde: o título passa a ser resolvido a
> cada montagem, então trocar o catálogo troca a tabela.
>
> 198 chaves novas (catálogo de 73 → 271), 34 testes sem janela, e o
> `neutral_button` — o par `THEME_NEUTRAL`/`THEME_NEUTRAL_HOVER` repetido à mão
> em cinco telas — virou factory em `components/buttons.py`.

> **Status (2026-07-27): B-6 — Arbitragem migrada, e a B-8 fechou junto.**
> `pairing_arbitration_ui.py` (1.527 linhas) era **cinco** telas: painel do
> árbitro, Central de pendências e os três cadastros TRF25 (ajustes de pontos,
> byes solicitados, proibições de pareamento). Virou o pacote
> [`screens/pairing_arbitration/`](src/ui/screens/pairing_arbitration/) com 14
> arquivos, o maior com **392 linhas**; o import externo não mudou.
>
> **Os três cadastros TRF25 eram a mesma tela escrita três vezes** — formulário
> estreito à esquerda, tabela à direita, rodapé com Atualizar/Remover/Voltar e
> exclusão com Desfazer. Agora a casca é uma só ([`registry.py`](src/ui/screens/pairing_arbitration/registry.py))
> e cada cadastro declara só o que tem de próprio. A prova de que triplicar
> custa: **só um dos três rodapés** tinha o botão destrutivo destacado, e a
> confirmação de exclusão não pedia `danger=` em nenhum — agora os três pedem.
>
> **Três achados, e os dois primeiros são de infraestrutura de teste:**
>
> 1. **`cancel_pending_callbacks` apagava comando Tcl dos outros.** O
>    `after_cancel` do tkinter não só cancela: apaga o comando do callback
>    usando a lista de comandos de **quem chamou**. Chamado na janela para um
>    `after` agendado por um widget lá dentro, o comando some do interpretador e
>    continua anotado no widget — e o `destroy()` do `tearDown` morre com
>    `can't delete Tcl command`. Onze testes reprovaram em cascata a partir daí.
>    Agora o cancelamento vai direto pelo Tcl (`after cancel`), sem apagar
>    comando de ninguém.
> 2. **A faixa que quebra linha media antes de existir na tela.** A `WrapRow`
>    só sabe onde começa depois de **mapeada**; a única remedição vinha de um
>    `after_idle` que às vezes rodava antes disso, lia deslocamento zero e
>    concluía que tinha a largura inteira do `content`. Agora ela também escuta
>    o próprio `<Map>` e declara a largura como *desconhecida* enquanto não está
>    na tela. Isso não era teoria: **Exercícios caiu de 1.180 para 1.000px e
>    Treinos de 1.140 para 940px** só com esse conserto — telas que a
>    continuação anterior da B-8 dava por resolvidas.
> 3. **O layout antigo escondia o transbordo truncando o botão.** No rodapé dos
>    cadastros, o `pack` desenhava "Voltar ao painel" com **115px** em vez dos
>    168 que ele pede: o rótulo saía cortado e a medição — que olha a largura
>    desenhada — dizia que cabia. Trocar por faixa que quebra linha tornou o
>    problema visível antes de torná-lo resolvido.
>
> **A faixa não serve em toda parte, e a medição é que disse.** No painel do
> árbitro as preferências de atualização vivem numa coluna estreita **cuja
> largura depende da própria faixa**: a conta gira em círculo e lê a posição de
> antes de a coluna assentar, deixando "Atualizar agora" a 1px da borda.
> Ali a resposta é empilhar, que dispensa medição. A faixa ficou onde a coluna é
> larga e a posição dela não depende do resultado (busca de mesas, ações inline,
> rodapé da Central, rodapé dos cadastros).
>
> **Limiares remedidos com dados na base** (torneio com jogadores e rodada
> gerada — a medição anterior usava base vazia e era otimista), com a barra
> **completa** forçada:
>
> | tela | antes | depois |
> |---|---|---|
> | Rodadas (`pairing_results_ui`) | 1.220px | 1.220px (não mexida) |
> | Exercícios | 1.180px | **1.000px** |
> | Painel de Arbitragem | 1.160px | **1.020px** |
> | Treinos | 1.140px | **940px** |
> | Ajustes / Byes / Proibições | 1.020px (com botão cortado) | **1.020px** (inteiro) |
>
> O Painel de Arbitragem deixou de ser o dono do gargalo: o que o limita agora é
> a barra do torneio, igual a nove outras telas. Com a barra em **rail** ele cai
> para o piso da varredura (700px), junto com as outras quinze.
>
> **Os dois limiares continuam onde estavam — 1.200px e 1.040px — e agora se
> sabe por quê.** Com o rail, a exigência máxima medida é exatamente **1.040px**,
> e o dono é a tela de **Rodadas**; com a barra completa ela pede **1.220px**,
> 20px acima do limiar configurado. O smoke roda com base vazia e passa em
> 1.200, então o número não reprova hoje — mas está **otimista** para quem tem
> torneio em andamento. Fica registrado aqui em vez de virar um número corrigido
> no escuro: Rodadas é a próxima da fila da B-6, e o acerto do limiar cabe lá,
> junto com a tela que o define.
>
> **Cobertura:** 42 testes sem janela em
> [tests/test_ui_arbitration.py](tests/test_ui_arbitration.py) (estado puro,
> controlador com banco de mentira, as três páginas de cadastro) mais o smoke,
> que passou a exercitar **as quatro telas de arbitragem que ficavam de fora** —
> eram justamente elas que definiam o limiar. Dois testes guardam os achados: um
> exige que o rodapé dos cadastros quebre em janela estreita, e outro varre o
> `pairing_service` procurando **toda ação de alerta emitida** e cobra que ela
> tenha destino no painel. Esse último precisou de parser de parênteses
> balanceados: a regex ingênua perdia três das nove ações, porque metade dos
> alertas é montada com f-string que contém `)` — `"resultado(s)"`.
>
> **B-3 no mesmo passo:** 205 chaves novas (catálogo de 271 → 476) e a
> acentuação que a F3.5 tinha deixado para trás nesta tela ("Painel do árbitro",
> "Central de pendências", "Ações rápidas", "Proibições"). Sete asserções de
> teste mudaram junto — é o que muda quando o texto visível muda.

> **Status (2026-07-26): B-3 CONCLUÍDA — preparação, e só.** A ESPEC §6 e §8 são
> explícitas: extrair strings mantendo **só PT-BR**, sem implementar inglês. O
> valor imediato não é falar inglês; é ter **um lugar** onde o texto mora.
>
> Migrar as ~21 telas de uma vez seria trocar milhares de literais legíveis por
> `t("chave")` num diff que colide de frente com a **B-6** — e as telas vão ser
> abertas na B-6 de qualquer jeito. Então a fatia escolhida foi a **cromagem**:
> o registro de navegação (29 destinos), os diálogos e a casca. É exatamente o
> que uma versão em inglês precisaria primeiro, e é o que quase não muda.
>
> A decisão de desenho está no registro: `Destination` **deixou de guardar** o
> rótulo. Guarda identidade (`key`) e comportamento (`method`); rótulo, palavras
> de busca e grupo viraram **propriedades** que leem o catálogo na hora de
> exibir. Por isso trocar o catálogo troca o idioma **sem reconstruir o
> registro** — há um teste que faz exatamente isso e volta atrás.
>
> **Chave ausente devolve a própria chave**, de propósito: aparece feia na tela,
> impossível de ignorar. O que impede isso de chegar ao usuário é o teste que
> varre as chamadas de `t()` em `src/` e cobra que cada chave exista — e o
> inverso, que o catálogo não acumule chave órfã. Esse segundo **reprovou na
> primeira execução** e pegou uma chave que eu havia adicionado sem usar.
>
> Detalhe de empacotamento que passaria batido: o caminho do catálogo precisa da
> mesma checagem de `sys.frozen` que o `assets/` usa, e o `albericus.spec`
> precisou levar `i18n/` no build — senão o app empacotado abriria mostrando
> `nav.club` no lugar de "Perfil do Clube".

> **Status (2026-07-25): B-1 CONCLUÍDA — com uma divergência deliberada.**
> O backlog dizia "reaproveitar `ColumnLayoutEditor`", e **não foi isso**. Aquele
> editor escolhe *quais* colunas e em que ordem saem no **relatório de
> classificação**, por torneio, e seu registro (`LAYOUT_REGISTRIES`) só conhece
> `standings`. O achado do P2-9 é outro: as ~59 tabelas de tela nascem com
> `widths={...}` cravado e o usuário não consegue guardar um ajuste. Levar o
> editor para lá significaria abrir um diálogo para cada tabela; a interação
> natural é arrastar o separador, que já existe no ttk e ninguém escutava.
>
> Então: arrastou, ficou guardado — por **usuário** (dois operadores na mesma
> máquina não disputam largura), em tabela nova (`ui_column_layouts`, schema
> **v44**) e não em `app_settings`, cuja lista fixa de chaves permitidas não
> comporta um conjunto aberto de tabelas.
>
> Três decisões que o código registra: **a identidade da tabela sai dos dados**
> (hash de colunas + títulos), porque exigir uma chave em 59 chamadas seriam 59
> chances de errar; **guarda-se o desvio, não a largura**, para que mudar um
> padrão amanhã alcance quem nunca arrastou aquela coluna; e **largura tem piso**
> (40px), senão o arrasto consegue esconder dado sem o usuário perceber.
>
> O teste na janela real expôs o furo do primeiro desenho: **três tabelas são
> montadas à mão, fora do `_make_tree`** (frequência e títulos em Sócios, planos
> em Usuários) — o teste pegou justamente uma delas e a largura não voltava.
> Daí `_remember_column_widths(tree)` receber a tabela **pronta** e ler dela
> colunas, títulos e padrões, em vez de depender do helper: as três entraram com
> uma linha cada, sem virar exceção. Saída de emergência em Configurações →
> Aparência ("Restaurar largura das colunas"), porque arrastar não tem desfazer.
> 33 testes sem janela + 4 na janela.

> **Status (2026-07-25): B-5 CONCLUÍDA.** O achado ao medir foi outro: o caro
> não era montar a figura, era o `pyplot`. Por gráfico, no backend TkAgg —
> `plt.subplots` + embutir: **321 ms**; a mesma coisa com `Figure()` direto,
> sem o manager global: **76 ms**; vinda do cache: **55 ms**. Então a tarefa
> virou duas: o Dashboard deixou de passar pelo `pyplot` (o que já resolve 3/4
> do custo e dispensa o `plt.close()` para não vazar) e ganhou um cache de
> figuras. Visita repetida com dois gráficos: ~640 ms → ~110 ms.
>
> A separação segue o molde da F1.5: [`charts.py`](src/ui/charts.py) é puro
> (cache e chaves, sem Tk **nem matplotlib**),
> [`dashboard_figures.py`](src/ui/screens/dashboard_figures.py) monta as figuras
> sem Tk, e a tela ficou só com painéis e embutir.
>
> **O risco de um cache é mostrar número velho**, então o contrato é a chave:
> tudo que entra no desenho entra nela. A paleta virou um `dataclass` congelado
> com as **sete** cores usadas — a tela antes lia três e usava sete, e uma cor
> fora da chave devolveria o gráfico do tema anterior. Coberto em
> [tests/test_ui_charts.py](tests/test_ui_charts.py) (20 casos, nenhum abre
> janela). O que só a janela real prova ganhou dois testes em
> `test_ui_layout`: a figura cacheada **sobrevive à troca de canvas** — cada
> visita destrói o conteúdo e cria um `FigureCanvasTkAgg` novo sobre a mesma
> figura, inclusive entre raízes Tk destruídas (verificado à parte).

### Fase 5 — Campos de entrada e adoção do design system (auditoria 2026-07-29) · ~21 dias

> **Motivação:** a auditoria de 2026-07-29 mostrou que a fundação (Fases 0–3) foi
> **criada** mas não **adotada** — e que os campos de entrada nunca entraram no
> design system (catálogo P3 acima; estado-alvo em
> [ESPEC_UI_UX.md §4.6](ESPEC_UI_UX.md)). Esta fase é o que o usuário vê: é aqui
> que o visual dos campos, tabelas e diálogos muda de fato. Ordem interna pensada
> para percepção imediata: F5.1 sozinha corrige a cor de 141 OptionMenus e liga os
> campos aos 13 presets.

| ID | Tarefa | Esforço | Impacto | Risco | Depende | Aceite |
|----|--------|---------|---------|-------|---------|--------|
| ✅ F5.1 | Tokens de campo (`THEME_FIELD_*`, `THEME_PLACEHOLDER`) + patch do `ThemeManager` p/ `CTkEntry`/`CTkTextbox`/`CTkOptionMenu` (corpo + tinta via `best_ink`) + bloco de pares de campo no `theme_audit` (P3-1, P3-2) | 2d | A | M | F1.1 | 141 selects e 162 campos seguem o preset; auditor reprova par de campo abaixo de AA; Alto Contraste alcança campos |
| ✅ F5.2 | `components/fields.py`: `text_field`/`select_field`/`text_area`/`date_field`/`labeled_field` — altura única 36px, raio único, escala `FIELD_SM/MD/LG/FULL`, placeholder obrigatório, `font_field()` (P3-3, P3-5, P3-6) | 2d | A | B | F5.1 | Campo e botão alinhados na mesma linha; escala de larguras fechada |
| ✅ F5.3 | Estados de campo: anel de foco (borda accent no `FocusIn`), `set_field_error(widget, msg)`/`clear_field_error` únicos com mensagem sob o campo, desabilitado distinto (P3-4) | 1,5d | A | B | F5.2 | Foco visível em navegação por Tab; 3 implementações locais de erro removidas |
| ✅ F5.4 | Migrar formulários p/ `fields.py` + `components/form.py` (promover `_settings_stack`, com seções) — ordem: Config. torneio, Jogadores, Torneios, Arbitragem, Config. app (P3-12) | 3d | A | M | F5.2 | 5 telas com seções visuais e largura de painel unificada |
| ✅ F5.5 | `_make_tree`: zebra (tokens já existentes), ordenação por clique no cabeçalho, `stretch=True` na coluna principal, `EmptyState` embutido, nulos renderizados vazios (P3-9, "None") | 1,5d | A | B | — | 57 tabelas ganham zebra+sort+vazio sem tocar call-sites |
| ✅ F5.6 | Quebrar o muro de Jogadores (25 → ~5: primárias + `Importar ▾`/`Bases oficiais ▾`/`Publicar ▾` + danger isolada) e aplicar o molde F2.1 aos 15 call-sites de `_grid_form_buttons` (P3-7) | 2d | A | M | — | Nenhuma tela com >8 ações visíveis no mesmo nível |
| ✅ F5.7 | Separar `_show_info`: toast só p/ confirmação curta; `_show_report(title, body)` rolável com botão **Copiar** p/ relatórios; validações → `_show_warning` (~35 call-sites reclassificados) (P3-8) | 1,5d | A | B | — | URL do QR e narrativa de desempate legíveis e copiáveis |
| ✅ F5.8 | Migrar os 21 diálogos ad-hoc p/ `Dialog` canônico (Esc, centralização, tamanho × `ui_scale_percent`, ordem [secundário][primário]); corrigir o aviso de BYE e o diálogo sem saída de Usuários (P3-10) | 2,5d | M | M | — | Todo diálogo fecha com Esc e cabe na tela em 160% |
| ✅ F5.9 | `ProgressOverlay` local sobre o painel em ação + `busy_widget` obrigatório por convenção de lint (P3-11) | 1,5d | M | B | — | Duplo clique não duplica operação; espera visível no local |
| ✅ F5.10 | Teclado: ordem de Tab explícita nos formulários, `Return` → ação primária, `takefocus=False` em botões secundários (P3-13) | 1,5d | M | B | F5.4 | Lançar 20 resultados usando só o teclado |
| ✅ F5.11 | `tk.Menu` gerado do registro `DESTINATIONS`; sidebar vira **rail** (não some) abaixo de 1.040px (P3-14) | 1d | M | B | F1.3 | Menu e sidebar com os mesmos destinos e rótulos |
| ✅ F5.12 | Lint de acentuação em `text=`/`t()` + correção dos ~26 rótulos; caça aos defeitos pontuais: truncamento dos botões do painel, data corrompida na Config. do torneio (P3-15, P3-16) | 1d | M | B | — | Grep de palavras-alvo zerado no CI; screenshots do manual re-tirados |

> **Status (2026-07-29): F5.1 CONCLUÍDA.** As cores dos campos deixaram de ser
> escolhidas e passaram a ser **derivadas**: `field_palette(painel)` em
> [`theme.py`](src/ui/theme.py) calcula fundo, borda, texto e placeholder a
> partir da cor do painel em que o campo vive — borda e placeholder são
> *procurados* (`_least_mix`), a menor mistura de tinta que alcança 3:1 sobre o
> painel e 4.5:1 sobre o campo, então **qualquer** preset de painel passa por
> construção, inclusive os que ainda não existem. No painel sépia o campo sai
> branco-quente; no floresta, branco-esverdeado — fim do cinza-azulado de
> fábrica destoando em 12 dos 13 presets.
>
> `apply_frame_bg_preset` muta os tokens novos (`THEME_FIELD_BG/BORDER/TEXT`,
> `THEME_PLACEHOLDER`) e patcha os padrões do `ThemeManager` para `CTkEntry`,
> `CTkTextbox` e `CTkComboBox` — com isso o [`restyle.py`](src/ui/restyle.py),
> que **já sabia** repintar essas classes e rodava a vazio (o padrão nunca
> mudava), passou a propagar a troca de tema aos ~162 campos existentes sem
> nenhuma mudança de código. `THEME_FIELD_BORDER_FOCUS` e
> `THEME_FIELD_BORDER_ERROR` são *aliases vivos* de `THEME_ACCENT` e
> `THEME_DANGER` — trocar o accent move o anel de foco junto (consumo na F5.3).
>
> O corpo do `CTkOptionMenu` agora segue o accent com tinta calculada
> (`best_ink`): morre o azul de fábrica nos 141 seletores (P3-1) e a reprovação
> de 2.74:1 do rótulo (P3-2). A setinha usa o tom de hover para manter a
> distinção. A anatomia de *campo* para selects fica para a F5.2.
>
> O [`theme_audit.py`](src/ui/theme_audit.py) ganhou os três pares de campo
> (borda×painel, texto×campo, placeholder×campo) usando a **mesma** função pura
> do preset — auditor e tema não podem divergir. O placeholder entra na família
> FILL de propósito: exigir AAA dele no alto contraste o tornaria tão escuro
> quanto o texto real. Testes: garantias da paleta nos 13 presets × 2 faces,
> temperatura preservada (sépia sai quente), tokens mutados no lugar, patch do
> `ThemeManager` verificado, e os dois gates existentes (curados AA + 5.070
> combinações) agora cobrem os campos automaticamente.

> **Status (2026-07-29): F5.2 CONCLUÍDA.** Nasce
> [`components/fields.py`](src/ui/components/fields.py) com as cinco factories
> (`text_field`, `select_field`, `text_area`, `date_field`, `labeled_field`) e
> a anatomia fechada: **altura 36px** — a mesma de `buttons._DEFAULT_HEIGHT`,
> com teste que quebra se um dos lados mudar sozinho —, raio único, fonte
> `font_field()` (novo token `SIZE_FIELD=13`; rótulo em `font_field_label()` =
> `SIZE_BODY`), e a escala de larguras `FIELD_SM/MD/LG` (120/240/360; FULL não
> é largura, é `sticky="ew"` com o `width` virando mínimo). `placeholder` é
> **keyword obrigatória** do `text_field` — campo sem dica de formato não
> compila mais (P3-6, eram 94 caixas mudas).
>
> `select_field` encerra o dilema do P3-5: seleção com anatomia de **campo**
> (corpo em `THEME_FIELD_BG`, tinta de campo, chevron na cor da borda, dropdown
> no painel), não o bloco de accent — que desde a F5.1 ficou correto para o
> `CTkOptionMenu` cru, mas continua linguagem de botão. As cores são os tokens
> vivos, então o `restyle` propaga a troca de tema. `text_area` nasce com
> `border_width=1` (o de fábrica é 0 = área invisível) e `wrap="word"`;
> `date_field` embrulha o `MaskedDateEntry` na escala (import tardio — o
> `support` importa `components`, não o contrário); `labeled_field` fecha o
> espaçamento rótulo→campo em `SPACE_XS`.
>
> **Piloto do aceite** na linha de lançamento de Rodadas
> ([`pairing_results_ui.py`](src/ui/screens/pairing_results_ui.py)): os dois
> seletores crus (28px, azul de fábrica) viraram `select_field`, e os botões
> rápidos 1-0/1/2/0-1 subiram para `FIELD_HEIGHT` — a linha inteira (campo,
> campo, primária, rápidos) alinhada nos mesmos 36px, verificado em screenshot
> sobre o tema sépia. A migração ampla dos formulários é a F5.4.
> Testes: contratos puros (paridade de altura com botão, escala fechada,
> placeholder obrigatório) + anatomia real com janela (marcados `gui`).

> **Status (2026-07-29): F5.5 CONCLUÍDA.** Nasce
> [`components/tree.py`](src/ui/components/tree.py) com a `ThemedTreeview`, e o
> `_make_tree` passa a instanciá-lá — **nenhum dos ~57 call-sites mudou**, que
> era o aceite. Tudo acontece por dentro de `insert`/`delete`:
>
> - **zebra**: os tokens `THEME_TREE_ODD/EVEN` existiam desde a B-2 e nunca
>   tinham sido aplicados; a tag entra por ÚLTIMO na lista do item (no ttk a
>   primeira tag que define uma opção vence), então as tags semânticas das
>   telas — estado QR com fundo próprio, verde de "registrado" — continuam
>   mandando. Excluir e ordenar reaplicam a alternância; cada instância se
>   inscreve em `on_theme_change` + `AppearanceModeTracker` e se **desinscreve
>   no `<Destroy>`** (testado — sem isso cada tela visitada viraria ouvinte
>   imortal);
> - **ordenação por clique**: numérica quando a coluna inteira é numérica
>   ("1740", "1.5" e "1,5"), texto `casefold` caso contrário, vazios sempre ao
>   fim, segundo clique inverte, indicador ▲/▼ no cabeçalho. Tela que registra
>   o próprio `heading(command=...)` depois (explicação de desempates em
>   `pairings.py`) substitui a ordenação naquela coluna — comportamento certo.
>   O fluxo "próxima mesa" do lançamento rápido não quebra: ele recaptura o
>   índice a cada recarga;
> - **`stretch=True` na coluna mais larga** (nome, em geral): a sobra de
>   largura é absorvida em vez de virar barra horizontal permanente;
> - **nulos viram célula vazia**: `None` e a string `"None"` (nunca é dado
>   legítimo em PT-BR) — era o "None" vazando na coluna Turma de Jogadores;
> - **estado vazio embutido**: `EmptyState` central aparece quando a tabela
>   fica sem linhas e some na primeira inserção; `_make_tree` ganhou
>   `empty_title`/`empty_description` opcionais com default genérico — P1-9
>   sai de 4 para as ~57 tabelas.
>
> 9 testes novos (`tests/test_ui_tree.py`, marcados `gui`) + smoke de layout
> completo verde. Screenshot de Jogadores confirma zebra e "None" eliminado
> sobre o tema sépia.

> **Status (2026-07-29): F5.6 CONCLUÍDA — 25 controles viraram 8.** O muro da
> tela de Jogadores era o pior caso do P3-7, e o mais irônico: a F2.1 tinha
> comemorado a redução de ~18 botões em Rodadas e nunca olhado para os 25 daqui.
>
> O `_grid_form_buttons` ganhou **vocabulário** em vez de mais um caso especial
> ([`components/action_group.py`](src/ui/components/action_group.py), puro, sem
> Tk): além do `(rótulo, comando)` de sempre, aceita `ActionGroup` (vira
> `menu_button` recolhido) e `DangerAction` (vira `danger_button` com respiro
> extra, isolado). **As 16 chamadas existentes seguem idênticas** — quem passa
> lista plana continua desenhando lista plana.
>
> O agrupamento vive em
> [`tournament_players/menu.py`](src/ui/screens/tournament_players/menu.py),
> módulo puro que recebe `chave -> callable` e devolve a estrutura. O critério é
> **de onde o jogador vem**, que é a pergunta que o operador faz: avulso
> (Adicionar/Atualizar/Limpar soltos) · `Inscrever ▾` (membro, todos ativos,
> status, os três caminhos de formulário) · `Importar ▾` (modelos, planilha,
> mapeamento, online, Chess-Results) · `Bases oficiais ▾` (FIDE, CBX, LBX,
> estrangeira, atualizar, comparar) · Publicar solto (é saída, não entrada) ·
> **Excluir jogador** isolado em vermelho no fim.
>
> **Sem permissão, o gatilho do menu continua clicável e os itens nascem
> acinzentados** — desabilitar o gatilho esconderia atrás de um botão morto a
> razão pela qual ele está morto.
>
> Três decisões que os testes guardam: `t()` recebe **string literal**, nunca
> f-string (chave montada em runtime vira órfã no `test_ui_i18n` — mesma
> armadilha da B-3); nenhum menu nasce com um item só (seria hierarquia sem
> ganho); e o teste que sustenta tudo compara o `flatten_actions` contra **todas**
> as chaves `players.action.*` do catálogo — recolher não pode virar sumir.
> O `_click_button` do smoke passou a alcançar itens de menu (via `_menu_items`,
> exposto pelo `menu_button` justamente para automação): as três falhas que ele
> acusou eram honestas — a ação mudou de um clique para dois.
>
> 8 testes novos, sem janela. Gate completo verde.

> **Status (2026-07-29): F5.7 CONCLUÍDA — MVP de percepção v2 fechado.** A F2.2
> acertou ao aposentar os 26 `messagebox` nativos, mas mandou tudo para o mesmo
> canal: `_show_info` virava toast de 320px que some em 3,5 segundos. Serve para
> "Torneio salvo"; não serve para o que se **lê** e se **copia** — e aí o toast
> ficou pior que o `messagebox` que substituiu, porque o antigo ao menos
> esperava um clique.
>
> A decisão virou **regra pura** em [`feedback.py`](src/ui/feedback.py)
> (`plan_feedback`), que olha o formato porque é o formato que denuncia a
> intenção: **1 linha** → toast, como sempre; **2 linhas** → toast **com ação
> Copiar** (o segundo pedaço quase sempre é um caminho ou endereço); **3+** →
> `report_dialog` rolável, selecionável e copiável. Erro e aviso ficam fora da
> regra (são curtos, e o inesperado já tem modal com código e caminho do log).
> Como a regra vive no `_feedback`, os 77 call-sites de `_show_info` foram
> corrigidos **sem tocar em 77 lugares**.
>
> Migrações explícitas para `_show_report`, onde o conteúdo *é* a entrega: link
> e servidor QR, backup criado e restaurado, narrativa "Por que esta posição?" e
> detalhe de tabuleiros da tabela cruzada. E **10 validações que apareciam em
> verde de sucesso** ("Selecione um jogador...", "Membro não possui email.")
> viraram `_show_warning` — dizer "sucesso" para quem errou é o tipo de detalhe
> que corrói a confiança na interface inteira.
>
> **Dois achados de infraestrutura de teste, e o segundo é sério.** (1) O
> `cget` do `CTkTextbox` não repassa `state`/`wrap` — pergunta-se ao `Text`
> interno. (2) Exceção dentro de um callback agendado por `_quando_abrir` era
> **impressa e engolida** pelo Tk: o diálogo nunca fechava e o teste ficava
> pendurado no `wait_window` — foi assim que o primeiro teste desta tarefa
> travou por 100s sem dizer por quê. Agora o erro é guardado, o diálogo é
> fechado à força e o `tearDown` o relança. O guard **imediatamente expôs um
> teste verde pelo motivo errado**: `test_enter_nao_confirma_dialogo_destrutivo`
> exigia que o Enter fosse totalmente inerte, essa asserção falhava em silêncio
> havia tempo, e o teste passava pelo `assertFalse` final. O que o código
> garante — e que agora é cobrado — é que o Enter vale "Não": fecha sem
> confirmar. Mesma família do achado da B-4.
>
> 9 testes puros de roteamento + 3 de janela para o `report_dialog` (corpo
> íntegro, cópia real para a área de transferência, Esc).
>
> **Terceiro achado, na mesma família:** o smoke de layout capturava
> `_show_info` e `_show_toast`, mas nada capturava o canal novo — dois testes
> passaram a travar no `wait_window` de um modal que ninguém fecharia. O
> `setUp` agora captura `_show_report` na mesma lista de mensagens (o conteúdo
> segue sendo a entrega; só mudou o canal). Vale como regra: **canal de
> feedback novo precisa nascer com o dublê do smoke**, senão a suíte trava em
> vez de falhar.

> **Status (2026-07-29): F5.3 CONCLUÍDA — fecha o assunto "campos de entrada".**
> Os tokens de foco e erro existiam desde a F5.1 (aliases vivos de accent e
> perigo) e ninguém os consumia. Agora há uma **máquina de estados única** em
> [`fields.py`](src/ui/components/fields.py) com precedência explícita —
> **erro > aviso > foco > repouso** —, e é ela que justifica o componente: sem
> precedência, focar um campo em erro apagaria o erro.
>
> - **Anel de foco**: `<FocusIn>` pinta a borda no accent e engrossa para 2px.
>   O bind vai no widget Tk **de dentro** (`_entry`/`_textbox`), porque é lá que
>   o foco chega — a mesma pegadinha registrada na B-4. Antes não havia **um**
>   binding de `<FocusIn>` no app inteiro: navegar por Tab era invisível.
> - **Erro e aviso componentizados**: `set_field_error` / `set_field_warning` /
>   `clear_field_error` substituem as **três cópias locais** (`MaskedDateEntry`,
>   Config. do app, Config. do torneio), que pintavam a borda à mão, guardavam a
>   cor padrão cada uma do seu jeito e **não tinham mensagem no campo**. A
>   mensagem agora aparece sob o campo, na linha que o `labeled_field` reserva
>   mesmo vazia — reservar evita que o formulário salte quando o primeiro erro
>   aparece, que é o que faz o usuário perder de vista o campo que errou.
> - **Desabilitado distinto**: o `CTkEntry` não tem `text_color_disabled` e só
>   esmaece o texto, então habilitado e desabilitado eram quase idênticos. O
>   campo desabilitado passa a perder o fundo próprio (fica chapado sobre o
>   painel), sumindo a afordância de "dá para digitar aqui". Para alcançar as
>   ~36 chamadas cruas de `configure(state=...)` que ainda existem nas telas, o
>   `configure` da instância é embrulhado — assim o estado vale para quem nunca
>   ouviu falar do helper novo.
>
> 12 testes novos, incluindo os dois que sustentam o desenho: *foco não apaga
> erro* e *erro sobrevive a desabilitar/reabilitar*. Um deles falhou primeiro
> por um motivo instrutivo: o widget não estava mapeado, e o Tk **não entrega
> evento de foco a widget fora da tela** — mesma família da B-4, agora anotada
> no teste.

> **Status (2026-07-29): F5.4 CONCLUÍDA — os campos da F5.2/F5.3 chegam às
> telas.** O `_settings_stack`, que vivia dentro da Config. do torneio, virou
> [`components/form.py`](src/ui/components/form.py). Ele já era a melhor das
> **três** formas de montar formulário no app — empilhava sozinho, sem
> `row=index * 2 + 1` —, e por isso foi ele que virou componente, em vez de um
> quarto padrão novo.
>
> A aritmética de linha não era estética: a versão anterior da tela de
> Jogadores somava `linha + 7` onde precisava de `+10` e empilhava **três
> botões por cima dos seletores do Scheveningen**, na mesma célula do grid.
> Com a pilha, a próxima linha é a próxima linha; há teste para isso.
>
> O ritmo vertical saiu para [`form_layout.py`](src/ui/form_layout.py), que é
> **puro** (molde da F1.5): quem decide espaço não abre widget, e as regras
> ficam testáveis por aritmética. São poucas de propósito — campo carrega o
> respiro de cima e nada embaixo (a linha de mensagem do `labeled_field` já é
> o rodapé), seção abre com o dobro disso (é essa diferença que agrupa, não
> régua nem cor), e a primeira linha do painel nunca recebe respiro de cima.
>
> **Seções nas cinco telas** (P3-12: formulários de 14 a 25 campos não tinham
> nenhuma): Config. do torneio ganhou 3 + 4 + 4 grupos nas abas de dados
> gerais, oficiais e regras; Jogadores passou a agrupar os 14 campos do
> cadastro em Identificação / Ratings / Registros oficiais / Clube e categoria
> — divisão que é **dado puro** em `state.py`, com teste cobrando que as
> seções cubram exatamente `PLAYER_FIELDS` (campo fora de seção seria campo
> que some da tela, porque a montagem percorre as seções); Torneios, Config.
> do app e o painel de Arbitragem seguiram o mesmo molde.
>
> **Largura de painel unificada**: o mesmo painel de formulário media 272,
> 280, 292, 300 ou 302 conforme a tela — cinco ajustes no olho para a mesma
> coisa. Agora é `FORM_PANEL_WIDTH`, com `_make_scrollable_panel` usando-a por
> padrão; quem precisa de outra largura (a redação de mensagem, o editor de
> certificado) passa `width` de propósito. E os `width=` soltos dos campos
> sumiram: `sticky="ew"` faz o campo ocupar a coluna, que era de onde vinham
> as 67 larguras distintas do P3-3.

> **Status (2026-07-29): F5.8 CONCLUÍDA.** Nasce o `Dialog` em
> [`components/dialogs.py`](src/ui/components/dialogs.py) — a casca dos modais
> que **têm conteúdo próprio** (tabelas, editores, formulários) e por isso não
> cabiam nas quatro funções que já existiam. Junto vieram `actions_bar` (rodapé)
> e `choice_dialog` (escolha entre três ou mais caminhos, com estilo por papel).
>
> **O tamanho fixo não era teórico.** O customtkinter escala a geometria que
> recebe (`CTkToplevel.geometry` multiplica pelo *window scaling*) e **não olha
> para o monitor**. O app nasce em 120% e vai a 160%: um diálogo escrito como
> `geometry("900x700")` vira 1440×1120 nesse ajuste — maior que a tela inteira
> de um notebook de 1366×768. O que sai para fora é o rodapé, onde ficam Salvar
> e Cancelar; sem barra de rolagem e sem poder arrastar para além do topo, o
> diálogo fica sem saída. A conta que corrige isso mora em
> [`dialog_layout.py`](src/ui/dialog_layout.py), puro: reduzir o pedido **antes**
> da escala, e prender a posição à tela (centralizar sobre uma janela encostada
> na borda joga metade do modal para fora — de novo, a metade de baixo).
>
> **A ordem dos botões virou consequência da assinatura.** `actions_bar` recebe
> *papéis* (`primary`, `danger`, `secondary`, `close_text`) e escolhe a posição:
> **[secundário…][perigo][primário]**. Não é preferência — a auditoria achou
> "Cancelar à direita" numa tela e o oposto na outra, e num modal o usuário
> decora a posição, não o rótulo. `choice_dialog` reordena até o que o chamador
> passar fora de ordem.
>
> **Os dois defeitos nomeados:**
> - *Usuários sem saída*: o diálogo tinha "Novo" e "Excluir" e mais nada — sem
>   Fechar, sem Esc, sem tratar o X, e com `grab_set` **sem** `transient`, o que
>   ainda o deixava sumir atrás da janela principal. Havia **duas** cópias da
>   tela; a que ninguém chamava foi apagada. De quebra, a senha provisória
>   aparecia em texto limpo (faltava `show="*"`).
> - *Aviso de BYE*: tinha os três problemas juntos — saída segura pintada de
>   **verde** (a cor de confirmar), a destrutiva no meio, Cancelar à direita, e
>   nenhum Esc. Virou um `choice_dialog` de três papéis.
>
> Também: o **Modo Projetor** ganhou botão "Sair" e Esc em dois passos (sai da
> tela cheia; se já estava fora dela, fecha) — maximizado e sem barra de título,
> ele era o mesmo problema com outra roupa. E o detalhe técnico de auditoria e
> de integrações virou `report_dialog`: era conteúdo para **ler e copiar**, que
> é justamente o que o modal a mão não deixava fazer.
>
> **Lint** (`scripts/check_ui_conventions.py`): `ctk.CTkToplevel` cru em
> `src/ui` reprova, com linha de base que só encolhe — 4 arquivos, todos com
> motivo anotado (paleta de comandos, projetor, doação, aviso do Modo Livre).
> A regra existe porque um modal a mão **parece** correto em revisão: o que
> falta nele só aparece usando.

> **Status (2026-07-29): F5.9 CONCLUÍDA.** O app já tinha indicador de tarefa
> longa — uma barra de **6px na statusbar**, no rodapé da janela. Ela responde
> "há algo rodando", mas deixava duas coisas de fora: **onde** (quem clicou
> "Importar lista CBX" no meio da tela procura a resposta ali, não a 700px de
> distância) e **o clique seguinte** — o `busy_widget` que desabilita o botão
> era *opcional*, e em **33 das 40** chamadas ninguém o passava. Sem ele, o
> segundo clique dispara a operação de novo: dois backups, duas importações,
> duas exportações para o mesmo arquivo.
>
> [`components/progress.py`](src/ui/components/progress.py) resolve os dois, e
> o segundo **por construção**: o véu é um painel posicionado por cima da área
> em ação, então o clique repetido acerta o véu, não o botão. Não depende de
> ninguém lembrar de passar parâmetro — e o teste correspondente pergunta ao
> próprio Tk quem está sob o ponto do botão, em vez de confiar no binding.
>
> **Qual painel o véu cobre** é a única decisão do `_run_background`, e ela
> tem regra: ação disparada de dentro de um modal cobre o **modal**; as demais
> cobrem a área de conteúdo. Cobrir `self.content` quando o clique veio de um
> diálogo deixaria o diálogo livre para o segundo clique — exatamente o que o
> véu existe para impedir. A regra é testada com dublês, sem abrir janela.
>
> O `busy_widget` continua valendo como **segunda camada** (o botão esmaecido
> diz "essa ação já está rodando" e continua dizendo depois de o véu sair), e
> virou convenção de lint: a linha de base é um **número por arquivo**, e ele
> só pode cair. As duas chamadas da tabela cruzada já saíram da lista — o
> botão entra no próprio comando (`lambda b=botao: ...`), padrão para as
> demais. Contagem de partida: 33 chamadas em 11 arquivos.

> **Status (2026-12-02): F5.9 — linha de base zerada.** Sobravam 25
> chamadas em 8 arquivos, e o motivo era sempre o mesmo: a ação sai de um
> **item de menu** ("Exportar ▾", "Importar ▾") ou de um botão criado num laço,
> e não havia botão à mão para passar. A regra adotada é uma só: o
> `busy_widget` é **o controle que o usuário clicou** — o botão, ou o gatilho
> do menu quando a ação é um item dele (travar o gatilho impede reabrir o menu
> e disparar a mesma geração de novo). Para as telas montadas com
> `_grid_form_buttons` isso virou mecanismo: ela registra o controle que
> disparou a ação enquanto a ação roda (`_current_action_trigger`), e a
> importação de Jogadores — 15 chamadas por um mesmo helper — lê dali. As
> demais (Rodadas, Painel de Arbitragem, Relatórios, Exportar, Ranking,
> Integrações, Backup) passam o botão explicitamente.
>
> **O que a revisão achou no caminho:** ao terminar, o `_run_background`
> devolvia o botão a `"normal"` **incondicionalmente** — um botão desabilitado
> por falta de permissão (`_disable_if_unauthorized`) seria liberado pelo fim
> de uma tarefa que o apontasse. Agora ele volta ao estado que tinha.
> `BUSY_WIDGET_PENDENTE` ficou vazia: chamada nova sem `busy_widget` reprova.
> Testes com a janela real em
> [tests/test_ui_f59_busy_widget.py](tests/test_ui_f59_busy_widget.py).

> **Status (2026-07-29): F5.10 CONCLUÍDA — e o achado mudou ao medir.** O
> catálogo dizia "ordem de Tab = ordem de criação" e pedia `takefocus=False`
> nos botões secundários. Medindo com `tk_focusNext`, o problema era outro e
> maior: **select e caixa de seleção não entram na ordem de Tab de jeito
> nenhum**. A travessia visita `Entry` e `Text` e pula o resto — e no
> customtkinter todo botão, select e checkbox é um frame com um canvas dentro,
> invisível para ela. A aba "Regras e desempates", com sete selects e dez
> caixas, não tinha **um único** ponto de parada do teclado. Não havia ordem
> errada; não havia ordem.
>
> Pelo mesmo motivo, `takefocus=False` em botão secundário **não era
> necessário**: eles já são pulados. Verificado, não suposto — é o tipo de
> item que se copia do catálogo e se implementa sem efeito nenhum.
>
> O que a fase entrega:
>
> - **`keyboard_select`**: o select entra na ordem de Tab (`takefocus` no
>   canvas, que é quem recebe o foco), `↑`/`↓` trocam o valor sem abrir a lista
>   — o gesto de quem preenche um formulário inteiro sem tirar a mão do teclado
>   — e `Espaço`/`Enter` abrem. Trocar o valor **dispara o `command`**: sem
>   isso o formulário mudaria na tela e não no estado.
> - **`keyboard_toggle`**: caixa de seleção alcançável e alternável com
>   `Espaço`. Aplicado automaticamente pelo `FormStack.widget`.
> - **`FormStack.submit(ação)`**: `Enter` em qualquer campo dispara a ação
>   primária, inclusive nos campos criados **depois** da chamada — um
>   formulário é montado em partes, e exigir `submit` por último seria a ordem
>   implícita que a F5.4 tirou do caminho. Não alcança `text_area` (ali Enter é
>   quebra de linha) nem `select` (ali Enter abre a lista). Ligado em Torneios,
>   Jogadores e nas cinco abas da Config. do torneio.
> - **`actions_bar`**: `Enter` dispara a primária do diálogo — **exceto** com
>   ação de perigo na faixa, mesma regra do `_ModalDialog` (Enter reflexo não
>   pode apagar nada).
>
> O anel de foco da F5.3 passou a alcançar selects e caixas na mesma tacada: o
> `attach_field_states` agora liga os eventos de foco ao canvas quando não há
> `_entry`/`_textbox`.

> **Status (2026-07-29): F5.11 CONCLUÍDA.** O `tk.Menu` era **31 itens escritos
> à mão**, em paralelo a `DESTINATIONS` — e os rótulos já tinham divergido da
> sidebar, que lê o mesmo registro pelo catálogo. Duas listas da mesma coisa só
> ficam iguais por disciplina; agora ficam por construção. O menu ganhou de
> quebra o que faltava nele (Início, Biblioteca) e perdeu o risco de esquecer
> um destino novo. O teste que sustenta isso compara os rótulos do menu real
> com os do registro **e** com os da sidebar.
>
> Os aceleradores viraram uma tabela só (`MENU_ACCELERATORS`), lida pelo menu —
> antes o texto "Ctrl+4" era escrito à mão no item e o binding à mão no shell,
> sem nada garantindo que combinassem. Os dois itens "(em breve)" continuam
> explícitos, porque são exceção: não são destinos navegáveis. Os rótulos deles
> são resolvidos com `t("chave")` **literal** — chave vinda de variável é
> invisível para o `test_ui_i18n`, e chave órfã hoje é texto perdido amanhã.
>
> **O rail virou o piso.** Abaixo de 1.040px reais a barra ficava *oculta* e
> sobrava o menu nativo — que ninguém procura depois de ter uma barra. Não
> existe largura em que "some" seja melhor que "encolhe": o rail custa 52px e
> não tem rótulo para espremer. O modo `hidden` continua existindo para quem
> quiser escondê-lá de propósito; o que mudou é que a **largura** não a esconde
> mais sozinha. O smoke de layout ganhou a faixa de 800px pedidos (960 reais) —
> as 23 telas foram verificadas com o rail ligado, e nenhuma empurra controle
> para fora.

> **Status (2026-07-29): F5.12 CONCLUÍDA — fase 5 encerrada.** O lint de
> acentuação ([`check_ui_accents.py`](scripts/check_ui_accents.py)) não usa
> dicionário: a regra é a **auto-consistência**. O app é quem diz como se
> escreve cada palavra — se "Classificação" aparece no catálogo e
> "Classificação" aparece numa tela, a segunda está errada. Isso vale sem
> manter lista de palavras portuguesas, sem dependência nova, e **melhora
> sozinho** a cada texto novo escrito direito.
>
> Duas exclusões, e ambas são decisões, não preguiça:
> - **`{codigo}` não é palavra**, é o nome do parâmetro que o `t()` preenche.
>   A primeira versão do lint "corrigiu" `{codigo}` para `{código}` e quebrou a
>   chamada — o texto entre chaves sai do corpus.
> - **`nav.*.keywords` não se lê, digita-se**: é o que o usuário escreve no
>   command palette, e "classificação" ali é o comportamento correto.
>
> Mais os **homógrafos**, onde as duas grafias existem em português ("esta
> mesa" × "está pronto", "eu público" × "público alvo"): lista curta, cada
> entrada com o par anotado. Nesses o lint se cala e a revisão decide — dois
> casos de "esta oculta"/"está fechada" foram corrigidos à mão.
>
> **O corpus foi onde estava o buraco.** A primeira versão só lia argumento
> **nomeado** (`text=`), e por isso passou batido pela tela de Configurações do
> app inteira: `_page_title("Configurações do aplicativo", "Ajuste preferências
> locais...")` não tem nenhum `text=`. Cabeçalho de tabela, idem — ele chega
> como **dicionário** no terceiro posicional do `_make_tree`, e "Ação" é dos
> textos mais lidos da tela. Com os posicionais das factories de UI e os
> dicionários de cabeçalho, o corpus foi de 977 para **1.526 textos**.
>
> Resultado: **90 ocorrências** corrigidas em 19 arquivos e no catálogo, mais
> **20 palavras** que a auto-consistência não podia ver — o app nunca as tinha
> escrito certo em lugar nenhum ("horário", "solução", "posição"). Essas foram
> à mão, e a partir de agora o lint protege cada uma: a forma acentuada entrou
> no corpus. O gate passa a rodar o lint no CI e no `check_quality.ps1`.
>
> **Defeitos pontuais (P3-16), com os screenshots re-tirados para conferir:**
> - *Botões cortados no Painel do árbitro* — em três colunas o botão tem ~137px
>   e "Ajustes de pontos (TRF25)" não cabe; o `CTkButton` **corta pelos dois
>   lados** ("justes de pontos (TRF25"). Rótulo do botão e nome da ação deixaram
>   de ser a mesma string: o botão leva a forma curta e o tooltip guarda o nome
>   inteiro — que é onde a referência ao TRF25 faz falta, na hora de conferir a
>   regra, não na de clicar. O nome do grupo já dá o contexto ("Configuração
>   arbitral" → "Ajustes"), então o rótulo não precisa repeti-lo.
> - *Subtítulo cortado dos dois lados na Config. do torneio* — mesma família:
>   `sticky` posiciona o **widget** na célula, mas quem alinha o **texto** é o
>   `anchor` do `CTkLabel`, e ele nasce centralizado. Espremido pela barra do
>   torneio, o texto era cortado à esquerda **e** à direita ("rneio: Aberto
>   Primavera - Clube Modelo Alberic"). Com `anchor="w"` ele corta só onde deve.
> - *Data corrompida ("2026-05-182026-06-07")* — já não reproduz: o
>   `MaskedDateEntry` substitui o conteúdo no `insert`, e a F5.4 levou os dois
>   campos de data para o `date_field`. Confirmado no screenshot novo.
> - *"None" literal em coluna* — resolvido na F5.5, que faz nulo (e a string
>   "None") virar célula vazia no `ThemedTreeview`.

> **Status (2026-07-30): B-6 — Rodadas migrada; a maior das sete.** 1.850 linhas
> num arquivo só viraram o pacote
> [`screens/pairing_results/`](src/ui/screens/pairing_results/), e a lição das
> duas anteriores se confirmou: **quando o arquivo é várias telas, o pacote
> ganha um módulo por tela**. A tela de Rodadas era seis coisas.
>
> | módulo | o que é | linhas |
> |---|---|---|
> | `state.py` | dado puro: estado do resultado, resultados aceitos, rodadas recomendadas, prévia, paginação do projetor | 290 |
> | `view.py` | o que a tela **é**: barra da rodada, tabela de mesas, lançamento | 957 |
> | `projector.py` | Modo Projetor — uma tela inteira, com cores próprias | 379 |
> | `initial_call.py` | a chamada inicial: a *outra* tela, antes da 1ª rodada | 289 |
> | `exports.py` | as cinco exportações/impressões da rodada | 180 |
> | `qr.py` | link da mesa, servidor local, fila de aprovação | 158 |
> | `swaps.py` | inverter cores, substituir jogador (individual e equipes) | 160 |
>
> **O que a extração expôs.** O Modo Projetor tinha a paginação em **três
> closures** dentro de um método de 290 linhas — e era ela que decidia se a
> última mesa aparecia na parede. Agora é função pura com teste: "31 mesas em
> páginas de 30" tem resposta antes de ligar o projetor. A fila de aprovação do
> QR abria seu diálogo com `Dialog(self, ...)` onde `self` já era o objeto de
> ações e não a janela — um pai errado que o `ruff` só apontou depois da
> extração, porque antes `self` **era** o app e o código funcionava por acidente.
>
> **O gargalo de largura morreu com a tela.** A linha de lançamento — dois
> seletores, "Salvar resultado" e os quatro botões rápidos — exigia 1.220px,
> medidos no **"Limpar"**: o último da fila e, por isso, o primeiro a sair da
> tela. O que ficava inacessível era justamente a ação de desfazer um resultado
> lançado por engano. Ela virou uma `WrapRow` (continuação da B-8), e aqui a
> faixa **funciona** — ao contrário do painel de arbitragem — porque mede o
> `content`, que tem largura própria vinda da janela, e não uma coluna estreita
> cuja largura depende da própria faixa. Teste novo cobra as duas pontas: uma
> linha em janela larga, mais de uma em 900px, e nada para fora da borda.
>
> **Cobertura:** 41 testes sem janela em
> [tests/test_ui_pairing_results.py](tests/test_ui_pairing_results.py) — a
> precedência dos estados (correção de auditoria vence QR, QR vence rodada
> fechada), os resultados que só um bye aceita, a busca da primeira mesa
> pendente com a **coluna certa em cada modo**, as rodadas recomendadas e a
> paginação do projetor. Mais a suíte de janela inteira, que passou sem
> alteração de comportamento.
>
> **Próxima da fila:** as quatro telas administrativas densas
> (`admin_training_finance`, `admin_exercises_inventory`, `club_members_ui`,
> `settings_certificates_ui`), e depois as três de `tournaments/pages.py`.

---

## 3. Sequenciamento recomendado

```
Semana 1   ██ Fase 0 (tokens, botões, tooltip, empty state)        ← começa já, baixo risco
Semana 2   ██ F1.1 theme.py + F1.3 Navigator        + F2.1 toolbar  ← UX em paralelo
Semana 3   ██ F1.4 AppShell + F1.5 piloto           + F2.2/F2.3
Semana 4   ██ F1.6 imports/lint + F1.2 tema s/ rebuild (mais arriscado, isolado)
Semana 5   ██ F3.1 sidebar
Semana 6   ██ F3.2 dashboard contextual + F3.3 tokenização + polish (F3.4-6)
Semana 7   ██ folga/estabilização + início do backlog B-6 (telas-monstro)
```

**Princípios de ordem:**
1. **Fase 0 primeiro** — fundação reutilizável de baixo risco; tudo depois reusa.
2. **Tema sem rebuild (F1.2) por último na fundação** — é o mais arriscado; isolar.
3. **UX (Fase 2) corre em paralelo** — toca pouco a arquitetura; entrega percepção cedo.
4. **Refactor é incremental** — piloto valida o padrão; nunca _big-bang_.

### MVP de percepção (~10 dias, se for cortar)

`F0.2` + `F0.3` (botões/tooltip) → `F2.1` (toolbar) → `F2.2`+`F2.3` (erro/loading) →
`F3.1` (sidebar). Transforma a cara do app sem depender do refactor estrutural completo.

### MVP de percepção v2 (~1,5 semana · Fase 5)

`F5.1` (campos entram no tema — 141 selects deixam de ser azuis de fábrica) →
`F5.2`+`F5.3` (anatomia e estados dos campos) → `F5.5` (zebra/sort/vazio nas 57
tabelas, sem tocar call-sites) → `F5.6` (muro de Jogadores) → `F5.7` (relatório
copiável). É o menor corte que ataca diretamente a reclamação de origem — o visual
dos campos de entrada — e as telas de uso diário.

> **Status (2026-07-29): MVP de percepção v2 CONCLUÍDO, e a F5.3 fechou junto.**
> Entregues `F5.1`, `F5.2`, `F5.3`, `F5.5`, `F5.6` e `F5.7`. O que muda na tela,
> em uma frase por tarefa: os campos passaram a seguir o tema escolhido;
> ganharam anatomia única de 36px e escala fechada de largura; ganharam foco
> visível, erro com mensagem e desabilitado distinto; as 57 tabelas ganharam
> zebra, ordenação e estado vazio; o muro de 25 botões virou 8 controles; e o
> que precisa ser lido/copiado parou de sumir em 3,5 segundos. **O assunto
> "campos de entrada" — a reclamação que originou a auditoria — está fechado
> ponta a ponta: cor, anatomia e estados.**
>
> Restavam da Fase 5, em ordem de retorno: `F5.4` (migração ampla dos
> formulários), `F5.8` (21 diálogos ad-hoc), `F5.9` (progresso local), `F5.10`
> (teclado), `F5.11` (menu/rail) e `F5.12` (lint de acentuação). **Todas
> concluídas** — cada uma com a sua nota de status adiante.

---

## 4. CI, testes e qualidade

- **Lints novos no CI:** (a) proibir `from ..support import *` em `src/ui`; (b) proibir
  `#RRGGBB` e `CTkFont(size=` novos em `src/ui/screens`. Implementáveis como grep/ruff.
- **Gate de tipos:** ampliar mypy (hoje só `src/core`) para `src/ui/core` e telas
  migradas — controladores são puros e tipáveis.
- **Testes:** controladores testáveis sem Tk (cobertura nova); `test_ui_layout.py`
  permanece como _smoke_ de montagem. Validar troca de tema (F1.2) com checklist
  claro/escuro por componente.
- **Regra de PR:** cada tarefa = 1 PR pequeno, alinhado à modularização rígida.

---

## 5. Rastreabilidade

Todo achado (P0/P1/P2) mapeia para ≥1 tarefa (F*) ou item de backlog (B*). Métricas-alvo
e Definição de Pronto global em [ESPEC_UI_UX.md §10](ESPEC_UI_UX.md).
