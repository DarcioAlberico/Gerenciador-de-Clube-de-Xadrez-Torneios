# ub-mode no programa inteiro: log da etapa 3 (verificação com crítico)

Branch `refactor/ub-mode-etapa-3`, a partir do `main` em `1c15524`. Pedido do
dono: verificar o programa inteiro com o poteto mode, a ub-mode e as skills de
engenharia, com os testes numa área de trabalho oculta, análise revisada e um
crítico. A etapa 2 está em [LOG_UB_MODE_ETAPA_2.md](LOG_UB_MODE_ETAPA_2.md).

## 1. Como foi feito

1. Base medida antes de mexer: lint, tipos e suíte inteira no `main`.
2. Seis auditorias (banco, arquivos, clube, segurança, pareamento, interface),
   cada uma com scripts que reproduzem o defeito.
3. Um crítico independente refez cada prova. Rebaixou, corrigiu ou recusou parte
   dos achados e das correções propostas.
4. Cada área corrigida na própria worktree: um commit por defeito, com teste que
   falha antes.
5. Revisão das correções por quem não as escreveu, em quatro frentes. Ela achou
   regressões criadas pelas próprias correções (seção 4).
6. Suíte inteira na versão final (seção 2).

As janelas só abriram pela área oculta. `scripts/hidden_desktop.py` ganhou
`--prioridade normal`: com a CPU cheia, a prioridade baixa deixava o disco umas
17 vezes mais lento e a suíte não terminava.

## 2. Medição

| Medida | Base (`main`) | Versão final |
|---|---|---|
| Testes que passam | 3.485 | 3.828 |
| Falhas | 1, da própria montagem (três janelas disputando o foco) | 0 |
| `test_ui_layout` | 49 de 84, cortado aos 900 s | 84 de 84 |
| Lint, tipos (Windows e Linux), convenções, acentos | limpos | limpos |

Na base, um lote também estourou o tempo; repetido, os 81 testes dele passaram.
Ficam pulados o estresse de 10 mil torneios (horas), três testes que pedem os
arquivos do bbpPairings e um que espera a RGS-10; um teste de janela foi pulado por
falha passageira do Tk e passou sozinho. As provas originais foram refeitas na versão final.

## 3. Defeitos corrigidos

### Rating, importação e exportação
- **Rating nacional virava Elo FIDE.** CBX, LBX e listas estrangeiras gravavam o
  nacional no campo do FIDE, e ele ia para o TRF. A regra agora está em
  `services/official_records.py` e vale na leitura, então conserta as listas já
  gravadas.
- Chess-Results: "No." virava ID FIDE, "Type" virava sexo, "1.850" virava 1.
- Uma célula a mais no CSV derrubava a importação no meio, e repetir duplicava os
  jogadores. Agora só a linha é recusada, e as inscrições gravam tudo ou nada.
- Nome e título longos saíam da folha no diploma e no pôster; o pôster parava na
  15ª categoria.
- Portal: 0 ponto e desempate 0 saíam em branco.
- Boletim não contava decisão do árbitro; o DRE saía "R$ 1,500.00".

### Emparceiramento, desempates e equipes
- **O motor de desempate escolhido na tela nunca era gravado.** Valia o motor com
  que o torneio nasceu.
- Elenco incompleto, jogador sem equipe ou classificação de rodada antiga
  derrubavam o motor FIDE nas equipes.
- Ligar ou desligar o modo estrito só valia depois de limpar o cache.
- Refazer a R1 excluída usava a numeração velha das equipes, também no TRF25 e na
  coluna TPN.
- Dividir perdia o Modo Livre, os byes pedidos e as proibições.
- Mesa de bye aceitava derrota e empate; a prévia escrevia na auditoria.
- Progressivo do motor próprio errava para quem saiu ou entrou tarde.
- Critério que o Gacrux não ordena era oferecido como se ordenasse.
- Torneio importado de TRF pedia motivo para salvar sem mudança nenhuma.

### Permissões, mensagens e portal
- **O perfil Consulta gravava em 22 pontos** (duplicar torneio, importar, emitir
  diploma, desbloquear rodada). A varredura do teste agora deduz a escrita pelo
  SQL, em vez de confiar em uma lista de verbos.
- **Mensagem agendada repetia envios** se o programa fechasse no meio, travava a
  tela sem internet e falhava em silêncio. A migração **v64** guarda cada entrega
  na hora; o envio saiu da thread da janela.
- Exportar qualquer relatório cancelava os QR já impressos.
- Jogador e Capitão liam o clube inteiro: os perfis saíram da criação de usuário.
- Publicar o álbum apagava o `index.html` de outro site na raiz do FTP.
- Relógio em 0 segundo não gerava alerta. Torneio publicado e excluído dava erro
  500 no portal.
- A exclusão de torneio ficava na auditoria sem o nome de quem excluiu.
- Dois eventos de auditoria iguais no mesmo instante derrubavam a operação que os
  gerou: o identificador vinha da hora, que no Windows repete. Só apareceu ao
  refazer as provas na versão final.

### Banco e clube
- Ler as configurações do torneio gravava no banco: trocar de tela durante a
  importação dava "database is locked".
- Abrir o programa desfazia renomeações de níveis e recalculava categorias de
  torneio encerrado. Com 4.000 jogadores custava de 3,4 a 3,7 s; agora, menos de
  0,2 s.
- Apagar apostila levava junto o histórico da turma.
- Datas antigas em dd/mm/aaaa sumiam do caixa e do mural.
- Estorno guardava a data do pagamento desfeito; "2026/12" cobrava de novo.
- "Todos presentes" apagava a falta justificada e as notas.
- Menor cadastrado só com o ano sumia do alerta de responsável.
- O portal escondia as aulas mais próximas e mostrava as canceladas.
- WhatsApp com DDD 55 saía sem o código do país. Senha com espaço na ponta nunca
  entrava.

### Telas
- **O segundo cadastro seguido sobrescrevia o primeiro** (mensalidade, caixa,
  patrocinador, evento, plano). Nas telas em que o registro fica aberto, o botão
  diz "Salvar alterações de…".
- **O painel do árbitro, por equipes, olhava a mesa individual de mesmo número** e
  recusava lançamento em rodada aberta.
- **Entrada tardia gravava a identidade de um jogador buscado antes.**
- A auditoria filtrava depois do limite; ranking exportado ignorava os filtros.
- Trocar o tema deixava parte da tela na cor antiga e podia gravar valor velho.
- Excluir usuário e remover árbitro não pediam confirmação.
- Botões e caixas cortados em 1366x768 a 120 %: Painel, painel do árbitro,
  Auditoria e Disparo em massa.

### Suíte de testes
- **A suíte gravava backups na pasta real de quem a roda**, desde maio: 11 testes
  não diziam a pasta. O `conftest.py` agora desvia a pasta de dados inteira.

## 4. O que a revisão das correções pegou

Regressões criadas nesta etapa e corrigidas antes de juntar:
- A lista de Exercícios sumia em 1366x768 a 120 %, por causa do botão mais largo.
- Data escolhida no calendário (▾) não filtrava a tabela.
- Data de pagamento digitada num lançamento pendente sumia.
- "-" no rating do Chess-Results tirava o jogador da importação.
- A mensagem agendada que falhou só para alguns ficava como enviada, sem volta.
- Aplicar a lista oficial apagava o aviso de Elo FIDE suspeito.

O crítico recalculou os desempates do zero: 3.417 linhas de torneios sorteados,
individuais e por equipes, com 6 valores diferentes no motor FIDE. Três eram
de entrante tardio e foram corrigidos; os outros três são de uma só equipe com
confronto empatado por W.O., em que a regra não é clara.

## 5. O que muda para quem usa (conferir)

- **Quem já tem Elo FIDE errado no cadastro** não é corrigido sozinho. A prévia da
  atualização e o resultado dela dizem quem conferir.
- Trocar o motor de desempate com rodada gerada pede motivo.
- Professor e auxiliar não importam jogadores, não emitem diploma de torneio e não
  aplicam o rating interno. Auxiliar e árbitro não emitem diploma de aula.
- Mensagem que não chegou a alguém fica em "falhou" até ser retomada ou
  descartada. As falhas parciais antigas continuam como enviadas: não há registro
  de quem recebeu.
- Exportar não cancela mais o QR. Para cancelar um QR vazado, peça um novo link.
- O álbum não publica por cima de um `index.html` que não seja dele.
- A importação recusa a linha com rating ilegível e diz o motivo.

## 6. Decisão do dono

1. **Diplomas:** logo, logo secundário, imagem de fundo e três tamanhos de fonte
   do modelo não têm efeito, e a segunda assinatura some no estilo Moderno.
   Ligar os campos ou tirá-los da tela?
2. **Contas Jogador e Capitão já criadas** continuam vendo tudo, e o programa não
   deixa trocar o perfil. Excluir as contas ou ligar usuário a membro?
3. **Mural:** existe, mas não tem entrada no menu.
4. **Cópias de teste antigas:** cerca de 19.500 arquivos (17,5 GB) em
   `%LOCALAPPDATA%\Albericus\backups`, com nomes `test_*`, `tbk03_*`, `koya_*` e
   `t*_*`. Os backups de verdade começam por `albericus_`. Nada foi apagado.

## 7. Só relatado

- Importar 2.000 linhas ou mais de uma vez pode fazer outra gravação esperar mais
  de 5 s e ser recusada.
- O certificado do servidor de e-mail não é conferido (já era assim).
- Se o servidor aceitar a mensagem e não responder em 30 s, "Tentar de novo" pode
  repetir para aquela pessoa.
- TRF25 com o motor próprio e corte que o Gacrux não faz: o registro 212 declara o
  Buchholz mais próximo, sem aviso. Lido no código, não testado.
- Salvar uma turma descarta o que foi digitado e não salvo na unidade.
- O selo "★" sai como quadradinho no diploma Clássico.
- Não executado: FTP, SMTP e listas oficiais reais, duas cópias do programa
  abertas, restaurar backup durante um envio.
