# Roadmap de Implantação: Paridade com Swiss-Manager

Sequência de execução das lacunas especificadas em
[`ESPEC_PARIDADE_SWISSMANAGER.md`](ESPEC_PARIDADE_SWISSMANAGER.md), derivadas do
[`relatório de comparação`](docs/RELATORIO_SWISSMANAGER_VS_ALBERICUS.md).

As fases são pequenas e incrementais, na linha dos roadmaps já entregues. Cada
fase é independentemente testável e não altera emparceiramento/resultados
existentes.

## Definição de pronto (geral)

Uma fase só está pronta quando:

- tem migração de banco compatível com bancos antigos (backup antes de alterar);
- tem testes automatizados do serviço principal (em `tests/`);
- registra auditoria quando altera estado crítico;
- sequência/relatório vazio reproduz o comportamento atual (regressão);
- tem mensagem clara ao árbitro quando bloqueia/avisa;
- está documentada no README e/ou neste roadmap quando afeta operação;
- passa `.\scripts\check_quality.ps1` (compila, `ruff`, `mypy`, testes).

## Visão de fases

| Fase | Tema | Itens (spec) | Prioridade |
|---|---|---|---|
| A | Desempates configuráveis + completos ✅ | E1, E2 | P0 (feito) |
| B | Variação de Elo FIDE ✅ | E3 | P1 (feito) |
| C | Distribuição de prêmios ✅ | E4 | P1 (feito) |
| D | Estatísticas e fichas FIDE ✅ | E6 | P2 (feito) |
| E | Normas e títulos (assistente) ✅ | E5 | P2 (feito) |
| F | Editor de listas/colunas ✅ | E7 | P3 (feito) |
| G | Scheveningen ✅ | E8 | P3 (feito) |
| H | Importação de Swiss-Manager ◐ (só TRF16; XML pendente) | E9 | P3 (parcial) |
| I | Mudar tipo / dividir torneio ✅ | E10 | P4 (feito) |
| J | Integrações externas e publicação ✅ | #11, #12 | (feito) |

Status: **todas as fases A–J implementadas** (a H, em parte: importa TRF16, mas
ainda não o XML do Swiss-Manager). A–C entregaram o maior valor
arbitral; D–E consolidaram o perfil FIDE; F–I foram os refinamentos e
conveniências; **J reverteu os itens antes "fora de escopo"** (Chess-Results,
listas estrangeiras, FTP/Access, lote multi-destino), de forma honesta e
coerente com o offline-first.

---

## Fase K — Robustez do emparceiramento Dutch (BBP/Swiss-Manager)

> **Mudança de rumo (2026-06-14, registrada em 2026-12-02).** Desde o commit
> `6119fb1`, o emparceiramento padrão é o **Gacrux** (motor FIDE oficial, Otto
> Milvang), e o motor interno (`fide_dutch.py`) passou a ser o motor reserva,
> com o rótulo `RESERVE_ENGINE_LABEL` ("motor reserva — não homologado FIDE").
> A conferência de cada rodada gravada contra o holandês do Gacrux já existe
> (`src/services/pairing/pairing_check.py`, RGS-16), e a divergência vai para o
> diagnóstico arbitral. Com isso, K3–K5 deixam de ser caminho para a paridade
> do motor padrão: só valem se o motor reserva precisar se aproximar do FIDE.
> Ver a situação de cada item abaixo.

**Status: K0 e K2 concluídas; K1 quase concluída; K3–K5 reclassificadas
(ver acima); K6 parcial.** K0 concluída em 2026-06-09; K1 iniciada com auditoria
ampliada. Nova frente criada para reduzir falhas e repetições evitáveis de cor
nos emparceiramentos, especialmente no fundo da tabela, usando o BBP Pairings
como referência técnica local e mantendo comparação operacional com
Swiss-Manager quando houver massa de dados disponível.

### K0 — Bateria de referência com BBP Pairings

**Status: concluída em 2026-06-09.**

Implementação entregue:

- Script reprodutível `scripts/run_bbp_reference_tests.py`.
- Download sob demanda do release oficial `v6.0.0` para
  `bbpPairings-6.0.0/.bin/v6.0.0/`.
- Validação SHA256 do asset Windows x86_64:
  `d2bfc61cbd291a5458f18adccb43b19b6f1be40a9c0cc86a5142b605298dc0d7`.
- Comparação textual normalizada para absorver diferença esperada de `LF` vs
  `CRLF` no Windows.

Resultado da bateria local:

| Caso | Sistema | Linhas | Resultado |
|---|---|---:|---|
| `dutch_2025_C5` | Dutch | 4 | passou |
| `dutch_2025_C9` | Dutch | 4 | passou |
| `issue_7` | Dutch | 31 | passou |
| `issue_15` | Burstein check | 11 | passou |

Observação: não havia `bbpPairings.exe`, `g++`, `make`, `clang`, `cl` ou
`cmake` disponível no PATH; o WSL também não estava instalado. Por isso a
bateria usa o binário oficial do release em vez de compilar localmente.

Detalhamento original:

1. Preparar execução local do `bbpPairings.exe` a partir de
   `bbpPairings-6.0.0`.
2. Rodar os fixtures oficiais/locais do BBP (`dutch_2025_C5`,
   `dutch_2025_C9`, `issue_7`, `issue_15`) e salvar as evidencias.
3. Criar um script de apoio para executar o BBP com entrada TRF e comparar a
   saída esperada, sem depender da interface gráfica.
4. Documentar se o ambiente local tem compilador/binario suficiente ou se será
   necessário adicionar o binário do BBP como dependência opcional.

### K1 — Testes e auditoria interna do Albericus

**Status: em execução.** Auditoria pura ampliada para detectar jogador
duplicado na mesma rodada e floater repetido na mesma direção. Fixtures BBP
pequenos C5/C9 portados para regressão interna do Albericus.

Evidencias em 2026-06-09:

- `tests/test_pairing_pure.py`: passou.
- `tests/test_core_pairing.py`: passou.
- Bateria ad hoc Albericus: 57 cenários, 228 rodadas, jogadores pares e
  ímpares de 10 a 30, padrões de resultado por rating/ciclo/upset, sem
  duplicidade de jogador, bye repetido, adversário repetido ou violação dura de
  cor.

Evidencias adicionais:

- Adaptador mínimo TRF(bx)/BBP nos testes para `dutch_2025_C5` e
  `dutch_2025_C9`.
- Fixture grande `issue_7` portado como regressão de robustez: o Albericus
  gera 30 mesas sem repetição de adversário e sem violação dura de cor, mas
  ainda diverge do snapshot exato do BBP. A paridade exata fica condicionada a
  K3/K5.
- Correção C9: na escolha do bye alocado, jogadores com mais partidas não
  jogadas deixam de ser preferidos quando há candidato equivalente no menor
  grupo de pontuação.
- `Z` e `H` deixam de bloquear elegibilidade futura ao bye alocado; `BYE` e
  `F` seguem bloqueando.
- Bateria pos-correção: 33 cenários, 132 rodadas, jogadores pares e ímpares de
  10 a 20, sem falhas estruturais.

**Situação em 2026-12-02:** o item 1 está coberto por testes, entre eles
`test_swiss_avoids_avoidable_color_third_repeat_after_many_floats` e
`test_swiss_bye_tiebreak_avoids_avoidable_color_violation`
(`tests/test_core_pairing.py`), além dos de duplicidade e float em
`tests/test_pairing_pure.py`. Falta o item 2 como teste permanente: a bateria
par/ímpar de fundo de tabela só foi rodada ad hoc.

Próximas entregas de K1:

1. Adicionar auditoria pura de rodada: jogador duplicado, bye repetido,
   adversário repetido, violação dura de cor, float repetido e casos em que a
   repetição de cor era evitável.
2. Rodar bateria com quantidades pares e ímpares de jogadores, incluindo grupos
   pequenos de fundo de tabela.

### K2 — Modelo formal de preferência de cor

**Status: implementada em 2026-06-09.**

Implementação entregue:

- `ColorPreference` e `color_preference` em `src/services/pairing/constraints.py`.
- Classificação de preferência em `absolute`, `strong`, `mild` e `none`,
  alinhada ao critério estudado no BBP.
- `assignment_color_penalty` passa a usar o perfil formal de cor, mantendo a
  API pública e a separação entre violação dura e preferência.
- `choose_colors` e `choose_team_colors` passam a se beneficiar da nova
  penalidade sem alteração de assinatura.
- Testes puros para histórico sem cor, preferência absoluta, forte, leve e
  escolha com preferências absolutas opostas.

Evidencias:

- `tests/test_pairing_pure.py`: passou.
- `tests/test_core_pairing.py`: passou.
- `scripts/run_bbp_reference_tests.py`: BBP C5, C9, issue_7 e issue_15 passaram.
- Bateria ad hoc pos-K2: 33 cenários, 132 rodadas, jogadores pares e ímpares de
  10 a 20, sem duplicidade, bye repetido, adversário repetido ou violação dura
  de cor.

Detalhamento original:

1. Criar um perfil de cor explicito: preferência absoluta, forte, leve ou
   neutra.
2. Usar esse perfil em `choose_colors` e nas penalidades de cor, preservando a
   API atual do serviço.
3. Cobrir por testes os casos de duas cores iguais seguidas, desequilíbrio
   maior que 1 e desempates entre preferências compatíveis.

### K3 — Qualidade lexicográfica do par

**Status: não iniciada; só vale para o motor reserva.** Existe apenas
`AbsoluteQuality` (tupla) em `diagnostics.py`, usada no diagnóstico; a busca
exata `legal_round` (`round_search.py`) já trata rematch e PAB como arestas
proibidas.

1. Substituir a comparação por penalidade escalar por uma tupla/objeto de
   qualidade com prioridades fixas.
2. Separar critérios duros (rematch, cor absoluta, bye inelegível) de critérios
   de qualidade (score, floater, preferência de cor, distancia de ranking).
3. Evitar que uma penalidade menor compense indevidamente uma violação mais
   grave.

### K4 — Transposições e trocas determinísticas

**Status: não iniciada; só vale para o motor reserva.** O motor reserva tem
apenas trocas locais heurísticas em `fide_dutch.py`.

1. Gerar candidatos S1/S2 em ordem explicável: padrão, transposições, trocas
   pequenas e fallback limitado.
2. Usar esse gerador antes dos fallbacks mais heurisiticos.
3. Registrar no diagnóstico qual reparo foi necessário para fechar o grupo.

### K5 — Comparador opcional BBP/Swiss-Manager

**Status: atendida pelo Gacrux, em outro formato.** O oráculo de cada rodada é
o holandês do Gacrux (`pairing_check.py`, RGS-16), com a diferença exibida
como diagnóstico arbitral, que era o objetivo do item 4. Não há comparador com
o BBP dentro do app: o BBP segue só como referência nos testes
(`scripts/run_bbp_reference_tests.py`).

1. Exportar o torneio atual para TRF compatível.
2. Rodar BBP como oráculo opcional quando o binário estiver disponível.
3. Comparar pares, cores, bye e floaters contra BBP e/ou Swiss-Manager.
4. Exibir diferenças como diagnóstico arbitral, não como alteração automática
   de resultado.

### K6 — Checklist arbitral de emparceiramento

**Status: parcial.** A explicação "evitável/inevitável" existe
(`diagnostics.py`, campo `avoidable`), mas só quando a busca exata cabe
(`max_exact_players = 17`). Falta a tabela por rodada com pontos, histórico e
preferência de cor, elegibilidade de bye, float anterior e par proposto. O
checklist em `pairing_arbitration/checklist.py` é outro: é o de fechamento da
rodada.

1. Gerar checklist por rodada com pontos, histórico de cores, preferência de
   cor, elegibilidade de bye, float anterior e par proposto.
2. Explicar quando uma repetição de cor foi inevitável e quando foi escolha
   subotima do algoritmo.

**Ordem recomendada:** K0, K1, K2, K3, K4, K5 e K6. O BBP deve ser tratado
primeiro como referência e oráculo de testes; substituir o motor interno só deve
ser considerado depois de evidencia suficiente.

---

## Fase A — Desempates configuráveis e completos (E1 + E2)

**Status: implementada (schema v35).** Maior valor/menor risco: muda como a
classificação é **ordenada e explicada**, sem tocar no pareamento.

### Implementação entregue

- Registro de critérios `PLAYER_TIEBREAKS`/`TEAM_TIEBREAKS` e ordenação dinâmica
  em `src/services/pairing/tiebreaks.py`. Sequência vazia reproduz a ordem
  histórica byte a byte (pontos sempre primário; rating/nome técnicos finais).
- Novos critérios: Buchholz Cut-1/Cut-2 (param `unplayed: real|self`),
  progressivo, progressivo dos adversários, Koya, ARO/ARO cortado, partidas e
  vitórias com pretas, partidas jogadas, confronto direto escalar. Todos puros.
- Persistência: `tournament_settings.tiebreak_sequence` e
  `team_tiebreak_sequence` (migração v35, retrocompatível; coluna vazia mantém o
  comportamento anterior). `PairingService.standings/team_standings` leem e
  aplicam a sequência; `TournamentService._validated_settings` valida/normaliza.
- UI: editor ordenável (subir/descer, adicionar, remover, "Restaurar padrão
  FIDE") na aba de `Config. torneio` para o individual
  (`TiebreakSequenceEditor`). O "Por que esta posição?" segue a ordem
  configurada.
- Testes: regressão (sequência vazia = ordem atual), valor manual de cada
  critério novo, bye/WO no Buchholz, flip de ordem entre sequências,
  persistência/threading ponta a ponta e migração v35. Gate completo
  (compile + ruff + mypy + pytest) verde.
- **Equipes:** o cálculo e a persistência (`team_tiebreak_sequence`) aceitam
  sequência configurável e agora há **editor ordenável dedicado a equipes** na
  seção *Desempates por equipes* de `Config. torneio` (reusa o
  `TiebreakSequenceEditor` com `TEAM_TIEBREAKS`). Os menus *critério
  principal/secundário* permanecem (alimentam o TRF25 reg.192 e o fallback de
  ordenação quando a sequência está vazia).

Detalhamento original abaixo.

### Sprint A1 — Registro de critérios e cálculo dinâmico

1. Criar `TIEBREAK_REGISTRY` em `src/services/pairing/tiebreaks.py` com os
   critérios atuais (points, buchholz, buchholz_median, sonneborn_berger,
   direct_encounter, wins, performance), cada um com `code`, `label`,
   `compute`, `explain`.
2. Refatorar `order_player_standings(stats, sequence=None)` para montar a chave
   de ordenação a partir do registro quando `sequence` vier; manter default.
3. Garantir que `calculate_player_standings` continue calculando os campos
   atuais (sem regressão) e que `player_tiebreak_components` use o registro.
4. **Testes**: rodar as fixtures existentes com `sequence=None` e confirmar
   classificação idêntica byte a byte (regressão).

### Sprint A2 — Novos critérios

1. Implementar no registro: `buchholz_cut1`, `buchholz_cut2`, `aro`, `aroc`,
   `cumulative`, `cumulative_opp`, `koya`, `black_games`, `black_wins`,
   `games_played`.
2. Implementar o parâmetro `unplayed` (virtual/real/self) para Buchholz e
   ajustar partidas não jogadas (bye/WO/ausência) conforme FIDE (default
   "virtual opponent").
3. **Testes**: uma fixture por critério com resultado manual documentado no
   teste; caso dedicado de bye+WO no Buchholz.

### Sprint A3 — Persistência e UI

1. Migração `schema_version++`: `tournament_settings.tiebreak_sequence TEXT
   DEFAULT ''` e `team_tiebreak_sequence TEXT DEFAULT ''`.
2. `TournamentService` lê/grava a sequência (JSON) e valida (points primeiro,
   sem duplicado).
3. Aba **Desempates** em `Config. torneio` (`tournaments.py`): lista ordenável
   (subir/descer), campos de corte para Buchholz, botão "Restaurar padrão FIDE".
4. Classificação e relatório de desempate passam a respeitar a ordem configurada.
5. **Testes**: dois torneios com sequências distintas → ordens distintas;
   sequência vazia → comportamento atual; migração de banco antigo.

**Pronto quando**: árbitro escolhe os desempates pela UI, a classificação
reflete a escolha, o "Por que esta posição?" explica na ordem certa e bancos
antigos não mudam de resultado.

---

## Fase B — Variação de Elo FIDE (E3)

**Status: implementada (schema v36).**

### Implementação entregue

- Núcleo puro em `src/services/rating/` (era `fide_rating.py`, que virou
  fachada na `FED-07`): `tables` com a expectativa FIDE e a **regra dos 400**,
  `regulation`/`profiles` com o regulamento como DADO (faixas de K, piso, teto
  de K×n, regra de estreia) por base e ritmo, `kfactor` e `initial` aplicando-o,
  e `report` montando as linhas (Ro, K, n, W, We, ΔElo, Rc, Rp). Conta só
  partidas jogadas no tabuleiro (exclui bye/WO/forfait) e contra adversários
  **com rating**; quem não tem rating recebe Rp e a estimativa de rating
  inicial (B.02 8.2). Ver `FED-07` na `ESPEC_PAINEL_ARBITRO.md`.
- Persistência: tabela `fide_rating_reports` (idempotente por torneio+base) e
  coluna opcional `players.k_factor` (migração v36, retrocompatível, sem alterar
  classificações). `FideRatingService` (compute/save/get) + métodos de banco.
- UI/exportação: opção **`Rating FIDE`** na tela `Relatorios`, exportável em
  CSV/XLSX/PDF (colunas Ro, K, n, Pts, We, ΔElo, Rc, Rp, >400), com aviso de
  estimativa e snapshot persistido para reimpressão.
- Testes: expectativa + regra dos 400, fator K, ΔElo manual (2–3 jogadores),
  adversário sem rating, exclusão de bye/WO, idempotência da persistência,
  exportação e migração v36. Gate completo verde (ruff + mypy + pytest).
- **Decisão de escopo:** a coluna `tournament_settings.fide_rating_evaluation`
  prevista na spec foi dispensada — a base (FIDE/CBX) é escolhida no momento do
  relatório (`rating_type`), evitando coluna sem leitor. O esqueleto já suporta
  CBX além de FIDE.

Detalhamento original abaixo.

### Sprint B1 — Núcleo de cálculo

1. Novo módulo `src/services/fide_rating_service.py` (funções puras de
   expectativa Elo: tabela `p(d)`, `expected_score` com regra dos 400).
2. `k_factor(player)` com regras 40/20/10 e override `players.k_factor`.
3. `compute_tournament_report(tournament_id, rating_type)` somando We/W/ΔElo/Rc/Rp
   por jogador, ignorando adversário sem rating e partidas não jogadas.
4. **Testes**: 2–3 jogadores com ratings conhecidos batendo ΔElo manual,
   incluindo regra dos 400 e sem-rating.

### Sprint B2 — Persistência, UI e exportação

1. Migração: tabela `fide_rating_reports`, coluna `players.k_factor`,
   `tournament_settings.fide_rating_evaluation`.
2. Ação "Relatório de rating FIDE" em `Classificação`/`Relatórios`, idempotente.
3. Exportação CSV/XLSX/PDF (colunas Ro, K, n, W, We, ΔElo, Rc, Rp) via
   `export_service`.
4. Texto fixo de "estimativa de apoio, não homologação".
5. **Testes**: recálculo não duplica; exportação com cabeçalho correto.

**Pronto quando**: o árbitro gera um relatório de variação de Elo conferível e
exportável, com aviso de conformidade.

---

## Fase C — Distribuição de prêmios (E4)

**Status: implementada (schema v37).**

### Implementação entregue

- Motor puro em `src/services/prizes.py`: `allocate_prizes(standings, prizes,
  policy, tax_percent)` com **divisão igual entre empatados por pontos**,
  políticas `best_only` / `cumulative` / `hort`, prêmios geral + categoria
  alocados automaticamente, dedução de imposto e prêmios `special`/`board`
  listados como manuais.
- Persistência: tabela `tournament_prizes` (CRUD via `replace_tournament_prizes`)
  + `tournament_settings.prize_policy` e `prize_tax_percent` (migração v37,
  retrocompatível). `PrizeService` (list/replace/allocate) em
  `src/services/prize_service.py`, wired em `app.py`/`support.py`/`core/services.py`.
- UI: seção **Premiação** em `Config. torneio` com política, imposto e o editor
  de prêmios em linhas (`PrizeEditor`, com botão próprio "Salvar prêmios").
- Exportação: opção **`Premiacao`** na tela `Relatorios` →
  `export_prize_report` (CSV/XLSX/PDF) com resumo, premiação por jogador e
  prêmios manuais.
- Testes: empate dividido, `best_only` sem dupla contagem, `cumulative`,
  `hort`, imposto, prêmios manuais, persistência+validação do serviço,
  exportação e migração v37. Gate completo verde (ruff + mypy + pytest).
- **Decisões de escopo:** o `prize_policy` é **global** por torneio (a coluna
  `cumulative` por prêmio da spec foi dispensada para evitar duas fontes de
  verdade); `currency` foi omitida (real único, formatado). O Hort usa a
  interpretação `max(geral, (geral+categoria)/2)`, documentada no módulo. A
  divisão de empates segue a regra usual de **prêmios em dinheiro divididos por
  pontuação** (desempates decidem troféus, não o rateio do dinheiro). Prêmios de
  tabuleiro (`board`, equipes) e especiais ficam como manuais nesta fase.

Detalhamento original abaixo.

### Sprint C1 — Modelo e motor

1. Migração: tabela `tournament_prizes`,
   `tournament_settings.prize_policy` e `prize_tax_percent`.
2. `src/services/prize_service.py`:
   - `allocate(tournament_id)` com políticas `best_only`, `cumulative`, `hort`;
   - divisão igualitária entre empatados;
   - dedução de imposto.
3. Usa a classificação final (com desempates da Fase A) para posição/categoria.
4. **Testes**: total distribuído = soma dos prêmios − imposto; sem dupla
   contagem em `best_only`; casos Hort e cumulative manuais.

### Sprint C2 — UI e saída

1. Aba **Prêmios** em `Config. torneio`: CRUD (geral/categoria/tabuleiro/especial),
   faixas de colocação, valores, política, imposto.
2. Lista "Premiação" exportável (CSV/XLSX/PDF) e opção de incluir no site
   HTML/portal.
3. **Testes**: CRUD persiste; lista de premiação confere com a alocação.

**Pronto quando**: árbitro cadastra prêmios e gera a lista de premiação correta
para conferência e publicação.

---

## Fase D — Estatísticas e fichas FIDE (E6)

**Status: implementada (sem mudança de schema).**

### Implementação entregue

- `export_service.py`: `export_federation_statistics` (jogadores, % e pontos por
  federação), `export_game_statistics` (vitórias de brancas/empates/pretas, WO e
  byes, com %) e `export_player_cards` (resumo por jogador com V/E/D, cores e
  performance + resultados rodada a rodada). Tudo derivado da classificação e
  dos pareamentos, sem nova tabela.
- As fichas usam **seções planas** (resumo + rodada a rodada) em vez de uma
  seção por jogador, evitando explosão de abas no XLSX em torneios grandes.
- UI: opções `Estatistica de federacoes`, `Estatistica de partidas` e `Fichas
  individuais` no hub de `Relatorios`, exportáveis em CSV/XLSX/PDF.
- Restrito a torneios individuais (mensagem clara para equipes).
- Testes: contagem de resultados, agrupamento por federação, resumo/rodadas das
  fichas, exportação e bloqueio para equipes. Gate completo verde.

Detalhamento original abaixo.

1. `report_engine.py`: relatórios de **estatística de federações** e de
   **estatística de partidas** (brancas/empates/pretas/WO/bye).
2. **Fichas individuais** (uma por jogador) com adversários, cores, resultados,
   Rp; layout próximo ao FIDE.
3. Exportação reaproveitando `export_service`. Sem mudança de schema.
4. **Testes**: contagens batem com fixture de 8 jogadores.

**Pronto quando**: as três saídas são geradas e conferem com a contagem manual.

---

## Fase E — Normas e títulos FIDE — assistente (E5)

**Status: implementada (sem mudança de schema).**

### Implementação entregue

- Motor puro `src/services/norms/` (era `fide_norms.py`, que virou fachada):
  `handbook` só com o regulamento, `opponents` com o que conta como partida e
  com que rating, `evaluation` com o veredito por título e `report` com o
  relatório do torneio. Indicadores conforme o Handbook B.01 §1.4 — ver
  `FED-06` na `ESPEC_PAINEL_ARBITRO.md`. Reaproveita
  `fide_performance`/`player_rating_for_type`.
- Certificado `IT3` preenchido em PDF (`norms/it3.py` + `norms/it3_pdf.py`),
  exportado por `export_it3_certificate`, um por norma detectada.
- `NormAssistantService` (`evaluate_tournament` / `evaluate`) em
  `rating_service.py`, wired em app/support/core.services.
- UI/export: opção **`Normas FIDE`** no hub de `Relatorios` →
  `export_norm_report` (CSV/XLSX/PDF) com aviso de estimativa, resumo por
  jogador e detalhe por título (pendências).
- Restrito a individual. Testes: veredito atende/não atende, candidato a GM
  ponta a ponta, serviço+export e bloqueio para equipes. Gate verde.
- **Escopo:** é **assistente informativo**, não homologação (texto explícito).
- **Formulário de árbitro (IA/FA):** `export_arbiter_norm_report` reúne os dados
  do torneio (local, datas, ritmo, federação, FIDE Event-ID, jogadores/rated) e
  os árbitros designados (`list_tournament_referees`, com fallback para
  `chief_arbiter`/`arbiters` da configuração), com colunas de função, FIDE ID,
  norma e assinatura, como base para o formulário oficial FIDE. Opção
  `Formulario de arbitro (IA/FA)` no hub de `Relatorios`; teste de geração.

Detalhamento original abaixo.

1. Tabela de limiares por título em `constants.py` (parametrizável).
2. `src/services/norm_assistant_service.py`: `evaluate(tournament_id, player_id)`
   retorna Rp, rating médio dos adversários, nº de partidas, federações
   distintas, titulados enfrentados e **veredito textual** por título.
3. UI: "Relatório de norma (estimativa)" na ficha do jogador; formulário
   IA/FA pré-preenchido (XLSX) usando os modelos do SM como referência de layout.
4. Texto explícito de "apoio, não certificação oficial".
5. **Testes**: jogador que atende GM → "atende" com números certos; quem não
   atende → lista o que falta.

**Pronto quando**: o assistente informa norma de forma transparente, sempre como
estimativa.

---

## Fase F — Editor de listas/colunas (E7)

**Status: implementada (schema v38).**

### Implementação entregue

- Módulo puro `src/services/list_layouts.py`: registro `STANDINGS_COLUMNS`
  (17 colunas), `DEFAULT_STANDINGS_COLUMNS` (= comportamento histórico) e
  `normalize_columns`/`resolve_columns` (layout vazio → padrão).
- Persistência: tabela `report_layouts` (por torneio, `report_key`) com
  migração v38; `db.get_report_layout_columns`/`save_report_layout`.
  `ListLayoutService` (get/save/reset com validação) wired em
  app/support/core.services.
- `ExportService._standings_section` passou a ser **dirigido por layout**: usa as
  colunas salvas (ou as padrão), aplicando a CSV/XLSX/PDF da classificação.
- UI: editor `ColumnLayoutEditor` (mostrar/ocultar + ordem, com "Restaurar
  padrão") na seção **Colunas da classificação** de `Config. torneio`, com botão
  próprio "Salvar colunas".
- Testes: colunas padrão inalteradas (regressão), layout altera as colunas,
  normalização/validação, reset e migração v38. Gate verde.
- **Larguras de coluna:** o layout guarda largura por coluna (JSON
  `{key, width}`, retrocompatível); o `ColumnLayoutEditor` tem campo de largura
  por coluna e o export XLSX aplica as larguras explícitas (vazio = automático).
  Testes cobrem persistência das larguras e aplicação no XLSX.
- **Escopo:** cobre a **classificação** (lista mais usada); o registro é
  extensível a outras listas. A geração em lote multi-destino ficou para depois
  e foi entregue na Fase J (`src/services/batch_export.py` e
  `batch_export_service.py`).

Detalhamento original abaixo.

1. Modelo `report_layouts` (JSON por tipo de lista; global ou por torneio).
2. Camada de layout sobre `export_service` (seleção/ordem/largura de colunas,
   bordas, quebra de página, dados do torneio no topo).
3. UI: editor simples de colunas (mostrar/ocultar, ordem, largura %).
4. Opcional: geração em lote multi-destino (impressão + HTML + texto).
5. **Testes**: dois layouts → saídas distintas; layout vazio → saída atual.

**Pronto quando**: o usuário customiza colunas das listas sem alterar o código.

---

## Fase G — Sistema Scheveningen (E8)

**Status: implementada.** `scheveningen_pairings` puro em `fide_dutch.py` (grupos
= metades por ranking inicial; exige número par; N rodadas com todos os
cruzamentos A×B e cores alternadas), integrado em `generate_next_round` quando
`pairing_method == "scheveningen"`, opção adicionada a `PAIRING_METHODS`
(selecionável em `Config. torneio`). **Grupos manuais** (campo
`players.scheveningen_group` A/B, migração v40, atribuível na tela de jogadores)
têm prioridade; sem atribuição, caem nas metades por ranking. Testes cobrem
todos os cruzamentos A×B, grupos manuais (que não são as metades), exigência de
grupos do mesmo tamanho e rejeição de campo ímpar.

Detalhamento original abaixo.

1. `scheveningen_pairings(group_a, group_b, rounds)` em `fide_dutch.py`
   (individual) e equivalente em `team_swiss.py`.
2. `tournament_settings.pairing_method` aceita `scheveningen`.
3. UI: escolher os dois grupos na configuração.
4. **Testes**: grade 4×4 → 4 rodadas com todos os cruzamentos A×B e cores
   equilibradas.

**Pronto quando**: um torneio Scheveningen roda do início ao fim.

---

## Fase H — Importação de Swiss-Manager (E9)

**Status: implementada (parcial, documentada).** Parser puro `trf_import.py` do
formato FIDE/Krause TRF16 (cabeçalho + linhas 001 por colunas fixas, o mesmo
layout do `TRF16Exporter` — garante round-trip e lê TRFs do Swiss-Manager).
`ImportService.import_trf` cria um **novo torneio + jogadores** (nome, rating,
federação, FIDE ID, nascimento, título, sexo) **e reconstrói as rodadas jogadas**
(`build_trf_rounds`: mapeia start_rank→player_id, deduplica jogos, decodifica os
códigos TRF 1/0/=/+/-/U/H/Z, cria as rodadas fechadas com `create_round_with_pairings`
+ `close_round`). Botão `Importar TRF (Swiss-Manager)` na tela de torneios.
Testes: round-trip de jogadores+cabeçalho, reconstrução de rodada com
classificação idêntica à original, e rejeição de arquivo sem jogadores. O
torneio importado fica pronto para classificação/tabela cruzada/exportações.

**Pendente (2026-12-02):** os itens 1 (parser do XML) e 3 (estudo sobre o
`.TUN`) do detalhamento abaixo; só o item 2 (TRF16) foi entregue. Equipes e
escalações, que só o XML traz, ainda não são importadas.

Detalhamento original abaixo.

1. Parser do export **XML** do SM (jogadores, equipes, escalações).
2. Reuso do leitor **TRF16** existente para importar resultados por rodada de um
   TRF gerado pelo SM.
3. Estudo (documentado) sobre ler `.TUN` direto — provável manter só XML/TRF.
4. **Testes**: importar XML/TRF de exemplo recria jogadores e rodadas conferíveis.

**Pronto quando**: dá para migrar um torneio do SM via XML/TRF.

---

## Fase I — Mudar tipo / dividir torneio (E10)

**Status: implementada (schema v39).** `TournamentService.change_tournament_type`
troca o método de pareamento (via `db.update_pairing_method`), **bloqueado após a
primeira rodada**; o mesmo bloqueio foi adicionado ao `save_profile` (só dispara
quando o método é explicitamente alterado com rodadas existentes).
`split_tournament` reparte os jogadores em N torneios-filho por ranking inicial
(A = mais fortes), vinculados por `tournaments.parent_tournament_id` (migração
v39); bloqueado se já houver rodada e exige jogadores suficientes. UI: botão
`Dividir` na tela de torneios. Testes cobrem bloqueio pós-R1, partição por
ranking, vínculo ao pai, estados inválidos e migração v39.

Detalhamento original abaixo.

1. "Mudar tipo" (RR ⇄ Suíço) antes da R1: troca `pairing_method`, regenera
   ranking inicial, **bloqueado após a R1** com mensagem clara.
2. "Dividir torneio": `tournaments.parent_tournament_id` opcional, grupos
   A/B/C como torneios vinculados, classificação consolidável.
3. **Testes**: conversão antes da R1 preserva inscritos; bloqueio após R1.

**Pronto quando**: as duas operações são seguras e auditadas.

---

## Fase J — Integrações externas e publicação (#11, #12)

**Status: implementada (schema v41).** Reverte, de forma honesta e coerente com
o offline-first, os itens antes "fora de escopo". Quatro frentes:

1. **Chess-Results.com (ponte):** o site **não tem API pública de upload** (o
   envio é exclusivo do binário Swiss-Manager). A integração é uma ponte:
   `chess_results.py` (puro) + `ChessResultsService` geram o pacote TRF16 e os
   passos de envio manual (abrir a página de registro no navegador) e **importam
   inscrições/start lists publicadas** (CSV). Link publicado guardado por torneio
   (`tournament_settings.chess_results_url`, migração v41). UI na tela de
   Jogadores do torneio.
2. **Listas de rating estrangeiras:** `foreign_rating_lists.py` (registro semeado
   + `map_row` por aliases/mapeamento) + `OfficialRatingService.import_foreign_list`
   / `import_foreign_list_from_url` / registro extensível em `app_settings`. O
   snapshot aceita qualquer `source` (federação). UI: "Importar lista estrangeira".
3. **Álbum de fotos (FTP) + Access:** `ftp_publish.py` + `PhotoAlbumService`
   publicam uma pasta de imagens (com galeria `index.html`) por FTP/FTPS (senha
   protegida por DPAPI); `access_export.py` + `ExportService.export_access` geram
   um **pacote importável** (CSV por tabela + `schema.ini`) e, quando o driver ACE
   existe, também um `.accdb` real. UI: aba "Álbum/FTP" em Integrações e opção
   "Access (banco)" no hub de Relatórios.
4. **Geração em lote multi-destino:** `batch_export.py` (registro) +
   `BatchExportService.run_batch` geram vários relatórios × formatos numa pasta de
   uma vez, com site HTML e impressão opcionais, isolando erros. UI: diálogo
   "Geração em lote" no hub de Relatórios.

Testes: 20 casos novos em `tests/test_core_services.py`; gate completo verde.

## Itens ainda fora do roadmap (registro)

Mantidos fora por serem **nicho** sem demanda no Brasil:

- **Listagens especiais de Olimpíada** (saídas FIDE de Olimpíada) — nicho.
- Detalhes em [`ESPEC_PARIDADE_SWISSMANAGER.md`](ESPEC_PARIDADE_SWISSMANAGER.md).

## Sequência recomendada de entrega

1. **Fase A** (desempates) — destrava conformidade de classificação e é base de C.
2. **Fase B** (Elo FIDE) — valor alto para árbitros e jogadores.
3. **Fase C** (prêmios) — fecha o ciclo "fim de torneio".
4. **Fases D/E** — perfil FIDE (estatísticas, fichas, normas).
5. **Fases F–I** — refinamentos e conveniências, sob demanda.
