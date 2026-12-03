# ub-mode no programa inteiro — log da etapa 1 (serviços e banco)

Branch `refactor/ub-mode-servicos`, a partir do `main` em `998fe50` (PR #154).
Pedido do dono: aplicar a skill **ub-mode** ao programa inteiro. As regras são:
fazer funcionar, depois fazer direito, seguir a prática; CRAP < 10, dryer < 0,8,
mutantes mortos e commits pequenos com prova.

## 1. Escopo desta etapa e por quê

| Área | Situação | Motivo |
|---|---|---|
| `src/services`, `src/core`, `src/domain` | **feita** (lote CRAP ≥ 50 + duplicação real) | Nenhum PR aberto mexe nesses arquivos |
| `src/ui` (346 funções com CRAP ≥ 10, 469 pares do dryer) | **fora** | Os PRs #158–#167 (B-6, F1.6, F5.9, rodadas) reescrevem justamente essas telas. Mexer agora seria conflito certo |
| `LibraryService` (`education_service.py`, da linha ~480 em diante) | **fora** | A branch `fix/apostila-seguranca` corrige o escape de HTML nessas funções |
| `src/services/pairing/gacrux/` | fora | Motor FIDE vendorizado (o dryer já o exclui) |

## 2. Medição — antes × depois

Suíte sem GUI, com cobertura (`-m "not gui"`, como no CI). A cobertura da UI aparece
subestimada pelo mesmo motivo.

| Medida | Antes (`998fe50`) | Depois |
|---|---|---|
| Funções medidas | 3.615 | 3.702 |
| CRAP ≥ 10 (total) | 683 | 652 |
| CRAP ≥ 10 fora da UI | 337 | 306 |
| CRAP ≥ 50 fora da UI | 21 | 5 |
| CRAP ≥ 100 fora da UI | 3 | 1 (`export_collection_html`, bloqueada) |
| Cobertura de `src` | 51 % | 52 % |
| Dryer ≥ 0,8 fora da UI, `--sql` | 628 pares | 501 pares |
| Dryer 1,00 fora da UI, `--sql` | 56 pares | 33 pares |

Os cinco que ficaram ≥ 50 fora da UI:

- `LibraryService.export_collection_html` 251,8;
- `export_to_html` 79,0;
- `check_repetition` 77,9;
- `_ensure_current_schema` 64,0;
- `_backup_before_schema_migration_if_needed` 61,0.

As três primeiras estão bloqueadas pela apostila. As duas últimas já têm 100 % de
cobertura: o CRAP delas é só a complexidade de uma cascata de migração.

## 3. Unidades

| Unidade | CRAP antes → depois | Mutantes / sobreviventes | Commit |
|---|---|---|---|
| `tiebreak_narrative_from_standings` | 1331,3 → 9 (maior peça) | 51 / 0 | `edd61de` |
| dryer `--sql` (ferramenta) | — | — | `7ba1f5b` |
| bye solicitado + proibição, jogador × equipe | dryer 1,00 → núcleo único | 16 / 0 | `ea12f9e` |
| `fit_text` (4 cópias) + rótulo de IDs oficiais (2) | dryer 1,00 → uma função | 10 / 0 | `c16271a` |
| registro 260 do TRF, jogador × equipe | dryer 1,00 → função pura | 11 / 0 | `9062c88` |
| `_get_by_id` / `_set_active` (10 métodos de banco) | dryer 1,00 → infraestrutura | 1 / 0 | `2a5851f` |
| lançar/corrigir resultado, mesa × tabuleiro | dryer 1,00 → `_record_result` | 14 / 0 | `cc55ae1` |
| Frente A — `_validated_session_payload` | 67,9 → 6 | 38 / 0 | `4e2db00` |
| Frente A — `_validated_attempt_payload` | 75,6 → 5 | 21 / 0 | `491547a` |
| Frente A — `list_exercises` | 64,3 → 1 | 6 / 0 | `5512a51` |
| Frente A — `list_training_lists` | 49,3 → 1 | 5 / 0 | `9b53787` |
| Frente B — `export_pgn` | 165,1 → 5 | 10 / 0 | `451739b` |
| Frente B — `_validated_settings` | 99,5 → 5 | 68 / 0 | `e0b00c9` |
| Frente C — `import_official_xml` | 81,6 → 1 | 14 / 0 | `647b902` |
| Frente C — `import_official_excel` | 51,9 → 2 | 27 / 0 | `6ddd448` |
| Frente C — `_resolve_class_id` / `_resolve_club_id` | 50,5 / 36,6 → 8 / 6 | 56 / 0 | `6324f84` |
| Frente C — `make_ftp_client` | 73,0 → 2 | 20 / 0 | `3ee8846` |
| Frente C — `_get_credentials` (Google) | 80,7 → 1,6 | 21 / 2 (casca Google, justificados) | `dbe0b7f` |
| Frente D — `_draw_watermark` | 86,6 → 7 | 34 / 0 | `4428d9b` |
| Frente D — `_range_text` | 65,9 → 8 | 29 / 0 | `dfd8d65` |
| Frente D — `generate_receipt` | 51,8 → apagada (sem chamador) | — | `fed1771` |
| Frente D — `choose_bye_player_with_pairing_quality` | 51,5 → 7 | 69 / 13 (limites de busca, equivalentes) | `4cd6ff5` |
| Frente D — `TRF16Exporter.validate` | 51,0 → 8 | 82 / 1 (rating 1 não existe) | `05cdeae` |
| `except` do ID ilegível justificado (RGS-32) | — | — | `d78c44f` |
| varredura de permissão conta gravação por referência | — | — | `843937b` |
| `save_X` (9) e `toggle_X_active` (5) → `records.py` | dryer 1,00 → `save_record` / `toggle_active` (CRAP 3 / 5) | 15 / 0 | `42f77f7` |

## 4. Bugs

**Corrigidos.** Em cada um, o teste do comportamento certo falhou antes, pelo motivo esperado.

1. Narrativa do desempate: "1.5 ponto" em vez de "1.5 pontos", porque o plural vinha de `int(pontos) == 1`.
2. PGN: as aspas e a barra das tags saíam sem escape, e um nome com aspas gerava um PGN inválido.
3. PGN: a data saía `2026-03-14`; o padrão pede `2026.03.14`.
4. PGN: local e data ausentes saíam `""`; o padrão pede `?` e `????.??.??`.
5. Planilha oficial de rating: descartava calada a linha sem nome ou sem ID (CSV e XML avisavam). Agora avisa "Linha N: …".
6. Importação de membros: um clube recusado virava clube 1, e a turma informada pelo nome era criada no clube errado antes de a linha ser recusada.
7. Faixa de categoria: "sem limite de de rating".

**Só relatados (comportamento mantido; decisão do dono):**

- PGN: resultado por decisão do árbitro e W.O. sai `*`.
- PGN: o arquivo sai em UTF-8 (o padrão pede ISO-8859-1), e o docstring de `test_export_acentos` diz "ASCII".
- PGN: num torneio por equipes, sai um arquivo vazio.
- Configuração do torneio: uma coluna de texto NULL no banco vira `"None"` ao salvar o perfil.
- Configuração do torneio, efeito da refatoração: com vários campos inválidos ao mesmo tempo, a recusa mostrada pode ser a de outro campo, e um tipo absurdo vira AppError em vez de TypeError. Cada campo mantém a sua mensagem.
- Importação de membros: uma linha recusada por outro motivo ainda cria a escola ou a turma nova informada pelo nome.
- XML de rating: o rótulo de erro é "Registro 0", contado a partir de zero.
- Tentativa de exercício: pontuação só com espaços grava 0,0 mesmo com resultado "correct". Nenhuma tela chama esse caminho hoje.
- Filtros de `list_exercises` e `list_training_lists`: um texto só com espaços conta como filtro ligado.
- `choose_bye_player` (`constraints.py`) quebra com `points` ou `name` `None`. Os dados reais sempre trazem os dois.
- `CategoryDefinition.describe()` não tem chamador em `src/`.
- O único recibo de verdade (`export_payment_receipt`) só tem um teste raso (o arquivo começa com `%PDF`).

## 5. Log de ações (ordem em que aconteceram)

1. Carreguei a skill e li as memórias. O código está em `C:\PythonCurso\Albericus`, e a pasta aberta é só de dados.
2. Achei as três ferramentas da skill já no projeto (`scripts/crap.py`, `dry.py` e `mutate.py`).
3. Achei os 10 PRs abertos (#158–#167), quase todos em `src/ui`. Daí a decisão de começar pelos serviços e pelo banco.
4. Criei uma worktree descolada do `main` para medir sem tocar no checkout, que está em outra branch e é usado por outras sessões.
5. Medi o programa inteiro: suíte sem GUI sob cobertura, crapper em todo `src`, dryer em todo `src`.
6. **Narrativa do desempate.** 12 testes de caracterização (o do plural falhou pelo motivo esperado). Dividi a função, os `or 0` defensivos saíram porque a fronteira garante o dado, e os mutantes que sobreviveram mostraram justamente isso. Commit.
7. Dividi o lote de CRAP ≥ 50 fora da UI em quatro frentes, cada uma numa worktree e em arquivos diferentes, com o mesmo protocolo.
   - A `LibraryService` ficou fora por causa da `fix/apostila-seguranca`, que mexe nela.
8. **Bye e proibição.** Caracterizei os dois alvos (6 testes × 2), juntei num núcleo único e rodei o mutator. Commit.
9. **Dryer `--sql`.** Medi o dryer de novo e vi que a maioria dos 1,00 do banco era moldura igual com SQL diferente. Fiz a alavanca: 4 testes, 3 falharam pela falta do parâmetro e 1 pegou um `\b` que virou caractere de controle no script. Commit.
10. **`fit_text`.** Teste primeiro (ImportError), uma regra no lugar de quatro cópias. O rótulo de IDs ganhou teste (falhou com o prefixo antigo). Os 2 mutantes de fronteira morreram com o teste de largura exata. Commit.
11. **Registro 260.** Função pura com teste primeiro. O `or 0` sobrevivente saiu porque os ids são NOT NULL no esquema. Commit.
12. **Frente A.** Juntei a frente A ao branch.
13. **`_get_by_id` / `_set_active`.** A infraestrutura já tinha `_fetch_one`, `_update` e `_delete`. Caracterizei os cinco ativar/inativar (quatro não tinham teste) e troquei as cópias.
    - Também apaguei o meu `_delete_by_id`, que era cópia de `_delete`.
    - O mypy acusou o `params` que eu tinha deixado no commit dos byes; corrigi junto.
    - Commit.
14. **`_record_result`.** O fluxo de lançar/corrigir resultado era igual para mesa e tabuleiro. As 276 suítes de correção e arbitragem passaram, e o mutator deu 14 mutantes, 0 sobreviventes. Commit.
15. **Frentes B, C e D.** Juntei as três, uma de cada vez, depois de conferir por conta própria que `generate_receipt` não tem chamador.
16. **Gate completo, 1ª tentativa.** Falhou por ambiente: o disco C: chegou a 100 % no meio da suíte. O que encheu não foi desta sessão (o scratchpad soma ~0,5 GB), e o espaço voltou sozinho (17 GB, depois 43 GB livres).
    - O disco cheio zerou o `src/ui/screens/home.py` da minha worktree. A versão do commit estava íntegra.
    - Restaurei o arquivo e conferi que nenhum outro arquivo, nem nos commits nem nas outras worktrees do projeto, saiu zerado.
17. **Gate completo, 2ª tentativa.**
    - Compilação, ruff, mypy, convenções de UI e acentos: OK.
    - Suíte sem GUI: um único teste falhou, `test_rgs32`, por causa de um `except` sem justificativa criado na frente C. Comentei o porquê e fiz o commit.
18. Remedi o CRAP e o dryer (seção 2), removi as quatro worktrees das frentes (os branches já estavam juntos e limpos) e escrevi este log.
19. **Gravar cadastro e ativar/inativar** (pedido do dono: "Sim, segue aqui").
    - Antes de juntar, conferi a varredura de permissão (RG2-04): ela só contava `self.db.update_x(...)` *chamado*. Passar `self.db.update_x` a um ajudante tiraria o método da varredura, e o `@requires` poderia sumir sem teste reclamar. Escrevi o teste (falhou), passei a contar a referência também. Commit `843937b`.
    - Caracterização pelos serviços, como a tela chama: 9 cadastros × (criar, editar, editar id inexistente) e 5 ativar/inativar × id inexistente, mais a regra do item com empréstimo aberto. 32 subtestes passaram no código antigo.
    - `src/services/records.py`: `save_record` e `toggle_active`. Cada serviço continua validando na fronteira e mantém o `@requires`; a regra do inventário virou `_refuse_open_loans`, passada como `before_deactivate`. O `or 0` saiu porque `borrowed_quantity` já vem com `COALESCE(..., 0)` do banco.
    - A troca dos 14 corpos foi feita por script com regex estrito (só casa o formato exato; contou 9 + 5).
    - Mutator em `records.py`: 15 mutantes, 0 sobreviventes. mypy: mesmos erros antigos nos 5 serviços antes e depois (o gate só cobre `src/core`); `records.py` limpo.
    - Dryer fora da UI (`--sql`): 493 → 474 pares ≥ 0,8, 33 → 27 em 1,00. Todos os pares de `toggle_*` saíram.
    - **Ficou de propósito:** os 36 pares entre os próprios `save_X` (0,96–1,00). Cada um agora é só a fiação (validar → `save_record` com as funções do banco e a mensagem daquele cadastro); o dryer normaliza os nomes e vê forma igual. Tirar isso pediria amarrar o banco por nome (`getattr`), o que cegaria o mypy e a varredura de permissão — pior do que o par.
    - Logs: viraram `Cadastro <rótulo> criado/atualizado: <id>`; nenhum teste nem tela lê esse texto.

## 6. O que falta para "o programa inteiro"

1. ~~**Serviços: o padrão `save_X` / `toggle_X_active`.**~~ Feito (ação 19).
   - Ficaram de fora `toggle_referee_active` (outra forma: não devolve o valor) e os pares `IntegrityError` de `create_level` / `create_template`.
2. **`LibraryService`**, depois que a `fix/apostila-seguranca` entrar: `export_collection_html` (251,8), `export_to_html` e `check_repetition`.
3. **Os 306 que restam fora da UI com CRAP 10–49.** Começar pelos de cobertura baixa: `render_overlay`, `import_foreign_list_from_url`, `chess_strip_border`.
   - Os de cobertura ≥ 90 % e cc alto (`calculate_player_standings`, `save_tournament_settings`, as migrações) são cascatas. Só valem a divisão quando outra mudança passar por eles.
4. **UI: 346 funções e 469 pares do dryer**, depois que os PRs da B-6, F1.6, F5.9 e rodadas entrarem.
   - Medir com a suíte `gui` (no Windows), senão a cobertura da UI sai subestimada.
5. **Os bugs só relatados (seção 4):** cada um pede decisão do dono antes de mudar comportamento.
