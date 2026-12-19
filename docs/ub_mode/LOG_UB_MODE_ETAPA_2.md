# ub-mode no programa inteiro — log da etapa 2 (defeitos, telas e biblioteca)

Branch `refactor/ub-mode-etapa-2`. Pedido do dono: usar a **ub-mode** para
analisar o programa inteiro e fazer as melhorias, com os testes numa área de
trabalho oculta. A etapa 1 está em [LOG_UB_MODE.md](LOG_UB_MODE.md).

## 1. Base

A branch parte da pilha de PRs abertos, porque eles reescrevem as mesmas telas:
#158–#167 (B-6, F1.6, F5.9, Rodadas), #168 (etapa 1), #157 (replay) e #156
(apostila). O conteúdo dos PRs antigos #140–#145 já estava coberto por ela. O
#155 (roadmaps) conflita em `ROADMAP_UI_UX.md` e ficou de fora.

## 2. Como foi feito

1. Cinco auditorias, uma por área (clube, exportações, emparceiramento, banco e
   interface), cada uma com scripts que reproduzem o defeito.
2. Cada área corrigida na própria worktree, com teste que falha antes, e o diff
   relido antes de juntar.
3. Na integração: biblioteca, ajustes do torneio, diplomas, prêmios, código
   morto e cópias.
4. `scripts/hidden_desktop.py` roda qualquer comando com janela numa área de
   trabalho do Windows que não é a do usuário. O `check_quality.ps1` passou a
   usá-lo (`-Visivel` volta a mostrar as janelas).

## 3. Medição

Suíte inteira, com as janelas (Windows), um processo por arquivo. "Antes" é a
base da seção 1 (`1291b40`). Nela, dois arquivos de tela estouraram o tempo, e
parte da cobertura da UI saiu subestimada por isso.

| Medida | Antes | Depois |
|---|---|---|
| Testes que passam | 3.174 (2 falhas, 1 erro, 2 arquivos sem terminar) | 3.542 (0 falhas) |
| Cobertura de `src` | 65,6 % | 74,1 % |
| Funções com CRAP ≥ 10 | 504 | 395 |
| Funções com CRAP ≥ 50 | 20 | 3 |
| Pares do dryer ≥ 0,8 (`--sql`) | 1.012 | 956 |
| Pares idênticos (1,00) | 104 | 93 |

Das três funções ≥ 50, duas são a cascata de migração, com 100 % de cobertura; a
terceira é `CertificatesView.reload_templates`, que o teste de diplomas não abre.

Depois dessa suíte entraram só 13 testes (backup, recibo, importação, placar).

## 4. Defeitos corrigidos

### Emparceiramento e arbitragem

- Corrigir um tabuleiro de rodada fechada, por equipes, não refazia o placar do
  confronto: a classificação ficava errada. Os placares antigos são refeitos na
  abertura do banco.
- Quem já foi escalado em rodada podia sair do elenco da equipe.
- Duas mudanças de participação na mesma rodada: valia a errada.
- Corrigir resultado podia deixar mesa vazia em rodada fechada.
- Excluir a rodada gerada não desfazia o sorteio de cor nem a entrada tardia.
- Trocar cores ou jogador mantinha válidos o QR e o envio pendente da mesa.
- Dividir o torneio perdia as categorias do edital.
- A lista FIDE, que só traz o ano, apagava o dia e o mês do nascimento.

### Exportação e importação

- TRF: dupla ausência (0F-0F) reimportada dava o ponto a um dos ausentes.
- TRF25 de equipes gerado pelo Albericus não era importado por ele mesmo.
- Boletim de rodada passada mostrava a classificação de hoje; o "Pts acum." da
  ficha não fechava; árbitro com vírgula no nome virava dois.
- PDF de tabela larga saía cortado.
- XLSX falhava com "/" ou ":" no nome do torneio.
- O QR de cada mesa tinha sumido do site.
- O pacote Access sem rodadas herdava os emparceiramentos do torneio anterior.
- Recibo: nome incompleto, valor sem formato brasileiro, isento com recibo de pago.
- Importação: "Cidade" era lida como Idade; a importação simples descartava
  colunas sem avisar; linha de membro recusada deixava criadas a escola e a turma.
- Diplomas e ata: rodapé não impresso, sobrenome, categorias do edital e prêmios
  da ata por equipes.
- Biblioteca: item cadastrado em PGN saía como "Erro ao renderizar tabuleiro".

### Banco, backup e servidor

- Cópia interrompida aparecia como backup bom. Agora só ganha o nome quando está
  inteira e conferida, também a da nuvem.
- Restaurar confere o arquivo antes de tocar no banco em uso.
- Pasta de backup fora do ar: cai na pasta padrão, com aviso na tela.
- Banco v28–v43 só abria completo na segunda vez.
- Banco levado a outro computador não imprimia QR (a chave é do Windows de origem).
- Porta ocupada era dada como servidor no ar; o álbum por FTP sobrescrevia o
  `index.html` do usuário.

### Clube

- DRE e resumo contavam o pagamento pelo vencimento, e não pelo dia em que entrou.
- "Inadimplentes" mostrava sempre zero.
- Mensalidade lançada à mão era cobrada de novo pela geração em lote.
- Valor negativo, data em branco e "0" digitado.
- Editar empréstimo trocava as datas gravadas.
- Salvar um cadastro trocava o clube, a turma, o nível ou o plano inativado.
- Relatórios cortados em 100 linhas.
- `viewer` publicava e disparava mensagens; agendado que falhou virava "enviado".
- "Sincronizar torneio" desfazia o que foi editado no evento.
- Chamada reaberta não mostrava todos os marcados.

### Interface

- A ordem pedida no cabeçalho se perdia a cada recarga, e o cursor ia para a
  mesa errada depois de lançar um resultado.
- "Reverter…" e depois outro resultado gravava a reversão, não o escolhido.
- Enter em Jogadores com alguém selecionado duplicava o jogador.
- O segundo empréstimo (ou manutenção) sobrescrevia o primeiro.
- Restaurar um backup deixava aberto um torneio que podia nem existir mais.
- Registro salvo que saía do filtro ficava preso no formulário com dados velhos.
- Comunicação usava a turma errada (nomes iguais) e a conta de e-mail antiga.
- Cancelar o ritmo "Personalizado..." perdia o ritmo escolhido.
- Trocar de tela durante backup ou importação perdia o resultado.
- O rating online buscado para um membro caía no formulário de outro.
- Fechar um diálogo no instante em que ele abre mostrava "Erro: bad window path
  name" (defeito do CustomTkinter 5.2.2, contornado em `ctk_patches.py`).

## 5. Estrutura

- `LibraryService` virou o pacote `src/services/library/`.
- Ajustes do torneio: uma tabela de colunas no lugar de três listas em sincronia.
- Diplomas: `certificates/variables.py` (uma só troca de variáveis para a tela e
  o PDF) e `certificates/selection.py`.
- Backups saíram de `database.py` para `database_backup.py` e `backup_files.py`.
- `allocate_prizes` dividida; 20.000 torneios sorteados dão o mesmo resultado.
- 20 funções e 6 constantes sem nenhum chamador apagadas (vulture + conferência
  uma a uma); 49 imports mortos em diplomas.
- Cinco regras que tinham duas ou três cópias ficaram com uma.

## 6. O que muda para quem usa (conferir)

1. **Financeiro:** os totais de meses passados mudam, por contarem o dia do pagamento.
2. **Árbitros:** vários árbitros são separados por ";" ou linha, e não mais
   por vírgula. Torneio já gravado com vírgula sai numa linha só até ser editado.
3. **Jogadores:** depois de "Atualizar", o formulário volta vazio.
4. **Backup:** banco em uso danificado agora faz o backup falhar com explicação, e
   isso impede gerar rodada. Antes, uma cópia ruim era guardada em silêncio.
5. **Segundo computador:** ao gerar QR, a chave é nova e os QR já impressos deixam
   de valer. Um aviso pede para imprimir de novo.
6. **Permissão:** `viewer` deixa de escrever em comunicação e calendário. Remover
   jogador da equipe e trocar cores passam a exigir `tournament_write`.
7. **TRF com resultados que se contradizem:** dois vencedores deixam a mesa sem
   resultado e a rodada aberta, com aviso.
8. **PDF:** a margem lateral caiu de 72 para 36 pontos.
9. **Equipes:** quem já foi escalado não sai do elenco. Se alguém foi removido numa
   versão antiga, corrigir aquela rodada pede que ele volte (como reserva, por
   exemplo). Placar antigo com elenco mudado não é adivinhado: só vai para o log.
10. **QR:** trocar cores ou jogador cancela o QR da mesa, e a súmula é reimpressa.
11. **Lista de backups:** junta a pasta configurada e a padrão; podem reaparecer
    cópias antigas.

## 7. Só relatado (decisão do dono)

- Reimportar o mesmo arquivo na importação **simples** duplica os jogadores (a
  online e a mapeada já detectam).
- Regra "já aplicado" do rating interno.
- Patrocínio aceita valor negativo.
- Ranking interno no relatório do clube limitado a 50.
- Vários relatórios e telas do clube mostram só o primeiro nome do membro.
- Categorias gravadas antes da correção não foram recalculadas em massa.
- PGN: decisão do árbitro e W.O. saem `*`; o arquivo é UTF-8; por equipes, sai vazio.
- Amistoso: excluir a rodada não refaz quem escolheu "entrar na próxima".
- Gerar rodada e trocar de tela: ao terminar, o app volta para Emparceiramentos.

## 8. Testes que mentiam ou travavam

- O teste do lint estragava o `home.py` real; agora usa uma cópia das telas.
- A trava de instância única matava o lançador do venv, e não o programa.
- Diálogos: seis esperas fixas de 300 ms viraram `tests/support/modal.py`, que
  espera o diálogo ficar visível e firme e desiste com mensagem.
- Aviso com 120 ms sumia antes do clique na máquina ocupada.

## 9. O que falta

1. **Serviços grandes.** 292 funções fora da UI com CRAP de 10 a 64, quase todas
   bem cobertas: o número é complexidade. As maiores: `adjust_team_board_player`,
   `calculate_player_standings`, `calculate_team_standings`, `split_tournament`.
   Valem a divisão quando outra mudança passar por elas.
2. **`_validated_payload`** de membros, eventos e inventário: cobertura perto de
   70 %; faltam testes das recusas.
3. **Dryer:** os pares que sobram são, na maioria, a mesma forma com conteúdo
   diferente (cada `save_X`, cada `reload`).
4. **Seção 7**, que espera decisão do dono.

## 10. Depois de abrir o PR

O CI roda em Linux e achou três coisas que o Windows escondia:

- `ctypes.windll` sem guarda de plataforma: o mypy do runner recusava. O gate
  local passou a checar tipos também com `--platform linux`.
- `fitz` usado nos testes de PDF sem estar no projeto: `pymupdf<2` no extra dev.
- **Defeito do programa:** o servidor do QR devolvia o endereço antes de escutar a
  porta. Quem abrisse o link nesse instante podia ser recusado. Agora a porta
  escuta desde a reserva, e a conexão espera o servidor subir.

Mutantes dos módulos das outras áreas, rodados por último:

| Módulo | Resultado |
|---|---|
| `backup_files`, `import_headers`, `payment_receipt`, `team_match_closing` | os sobreviventes de regra ganharam teste, sem nova rodada do mutador |
| `player_card` | 11 de 15 viviam; ganhou teste direto, sem nova rodada |
| `arbiters` | 0 sobreviventes em 14 |
| `prizes` | 0 sobreviventes nos 61 primeiros de 148 (parou no limite de 15 min) |
| `shapes`, `pdf_tables` | sobrevivem medidas de desenho |
