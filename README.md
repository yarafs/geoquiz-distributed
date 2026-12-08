# Quiz Online Distribuído — Geografia Mundial (Entrega Final)

Trabalho prático de Sistemas Distribuídos (DIN6920 – UEM).
Equipe: Guilherme José Monteiro Meirelles (RA133994), Matheus Kochepki Campaner (RA126609), Yara Furuzawa Scramin (RA130296).

## Estado da entrega (Entrega Final)

| Item exigido | Situação |
| --- | --- |
| Cliente (terminal): tela inicial, ranking, novo jogo (nickname), tela de pergunta, fim de jogo e vencedor | Implementado |
| Balanceador de carga (Round-Robin, log de requisições) | Implementado |
| 3 servidores operantes | Implementado |
| Banco de dados (SQLite) com as tabelas e as 48 perguntas | Implementado |
| Responder perguntas, pontuação/bônus, ranking dos vencedores | Implementado |
| Ajudas (meio a meio, pulo, passe livre) e listagem das ajudas disponíveis na tela de pergunta | Implementado |

Em caso de erro, a pontuação final é a obtida até a pergunta anterior (estratégia padrão da especificação).

## Requisitos

- **Python 3.12 ou superior** (testado com Python 3.15)
- Bibliotecas extras (as únicas fora da biblioteca padrão): **Flask** e **requests**

  ```bash
  pip install -r requirements.txt
  ```

- O SQLite3 já vem com o Python (módulo `sqlite3`), então não precisa instalar nada.
- **ngrok** (só pra acessar o balanceador de fora da máquina): <https://ngrok.com/>

Não precisa compilar nada.

## Como executar

### 1. Máquina do servidor (balanceador + 3 servidores + banco)

Na raiz do projeto:

```bash
python iniciar_servicos.py
```

Esse comando cria o banco (`banco/quiz.db`, com as tabelas e as 48 perguntas, se ainda não existir), sobe os
servidores em `127.0.0.1:5001`, `5002` e `5003` e o balanceador em `0.0.0.0:8000`. `Ctrl+C` encerra tudo.

Pra recriar o banco do zero: `python -m banco.criar_banco --recriar` (com o sistema parado).

Se preferir, dá pra iniciar cada processo na mão, um em cada terminal:

```bash
python -m banco.criar_banco
python -m servidor.servidor --porta 5001 --nome servidor-1
python -m servidor.servidor --porta 5002 --nome servidor-2
python -m servidor.servidor --porta 5003 --nome servidor-3
python -m balanceador.balanceador
```

### 2. ngrok (só no balanceador)

Em outro terminal da mesma máquina:

```bash
ngrok http 8000
```

Copie a URL pública que aparecer (`https://xxxx.ngrok-free.dev`). Só o balanceador fica exposto.

### 3. Cliente (qualquer outra máquina)

```bash
python -m cliente.cliente --url https://xxxx.ngrok-free.dev
```

Na mesma máquina, sem ngrok, basta `python -m cliente.cliente` (usa `http://localhost:8000`).

O cliente só conhece o endereço do balanceador, nunca o dos servidores.

## Arquitetura

```text
 Cliente(s) ──HTTP/JSON──> ngrok ──> Balanceador (:8000, Round-Robin) ──> Servidor 1 (:5001)
                                          │                           ├─> Servidor 2 (:5002)
                                          └── logs/balanceador.log    └─> Servidor 3 (:5003)
                                                                              │
                                                                       SQLite (banco/quiz.db)
```

- **Comunicação:** REST (HTTP + JSON), com Flask e requests.
- **Balanceador** (`balanceador/balanceador.py`): feito sem NGINX. Usa Round-Robin com um ponteiro circular
  protegido por lock. Repassa a requisição pro servidor da vez e devolve a resposta pro cliente.
  Se o servidor da vez estiver fora do ar (conexão recusada), tenta o próximo. Em caso de *timeout* não reenvia a
  requisição, pra não duplicar uma escrita. Se todos estiverem fora do ar, responde `503`.
- **Log do balanceador** (`logs/balanceador.log`), uma linha por requisição:
  `IP:porta cliente; tipo requisicao; horario; servidor atribuido`, por exemplo
  `200.17.1.5:-; POST /jogos; 2026-11-03T21:22:13-03:00; servidor-2`.
  Com o ngrok, o IP real do cliente vem no cabeçalho `X-Forwarded-For`; o ngrok não informa a porta de origem, então
  ela aparece como `-`. Sem ngrok (acesso direto), a porta real é registrada.
- **Servidores** (`servidor/servidor.py`): são *stateless*, todo o estado do jogo fica no banco. Por isso, requisições
  seguidas de uma mesma partida podem cair em servidores diferentes.
- **Banco** (`banco/schema.sql`): as 4 tabelas planejadas (`perguntas`, `jogadores`, `partidas`,
  `partida_perguntas`). Usamos modo WAL, `busy_timeout` e `BEGIN IMMEDIATE` nas escritas pros 3 processos
  conseguirem compartilhar o mesmo arquivo.

### Rotas REST

| Método e rota | Função |
| --- | --- |
| `GET /saude` | Verifica se o servidor está no ar e mostra qual respondeu |
| `POST /jogos` `{"nickname": "..."}` | Registra o nickname, cria a partida, sorteia as 10 perguntas (3 fáceis, 3 médias, 3 difíceis e 1 final) e devolve a 1ª, sem a alternativa correta. `409` se o nickname já existe, `400` se tiver menos de 3 ou mais de 20 caracteres |
| `GET /ranking` | Devolve as 10 maiores pontuações, só de partidas com status `vencedor`. Empate: fica na frente quem terminou primeiro |
| `POST /jogos/<id>/resposta` `{"ordem": 1, "alternativa": "b"}` | Confere a resposta da pergunta atual, calcula pontos + bônus (tempo medido no servidor) e devolve a próxima pergunta. Se errar, a partida fica `finalizado`; se acertar a final, `vencedor`. `409` se a partida já terminou ou se a `ordem` não é a da pergunta atual |
| `POST /jogos/<id>/ajuda` `{"ordem": 3, "ajuda": "meio_a_meio" \| "pulo" \| "passe_livre"}` | Aplica uma ajuda na pergunta atual e devolve o novo estado (pontuação, ajudas restantes e a pergunta a exibir). `409` se a ajuda já foi usada, se a `ordem` não é a da pergunta atual, se a partida já terminou ou se for passe livre na pergunta final |

A alternativa correta nunca é enviada pro cliente. As respostas de `POST /jogos`, `/resposta` e `/ajuda` trazem o campo
`ajudas` (`{"meio_a_meio": true, "pulo": true, "passe_livre": false}`), que o cliente usa pra listar só as ajudas
disponíveis.

### Regras das ajudas

Cada ajuda pode ser usada **uma vez por partida** (controlado pelas colunas `*_usado` de `partidas`, então vale mesmo
que as requisições caiam em servidores diferentes).

- **Meio a meio**: o servidor sorteia 2 das 3 alternativas incorretas, grava em `partida_perguntas.alternativas_eliminadas`
  e a pergunta passa a ser enviada só com 2 alternativas (a correta e uma incorreta). Responder uma alternativa
  eliminada retorna `400`. O tempo da pergunta **não é zerado** (continua contando desde `exibida_em`).
- **Pulo**: troca a pergunta atual por outra **do mesmo nível** que ainda não saiu na partida, na mesma ordem. A pulada
  continua no histórico com `ajuda_usada = 'pulo'` e a substituta começa com o tempo zerado. Pode ser usado depois do
  meio a meio (a substituta vem com as 4 alternativas) e também na pergunta final (a substituta é outra pergunta final).
- **Passe livre**: o jogador acerta a pergunta automaticamente e ganha os pontos do nível, **sem bônus de tempo**.
  Não pode ser usado na pergunta final.
- Nenhuma ajuda altera a pontuação por si só, a não ser o passe livre (que soma os pontos base do nível).

No cliente, as ajudas são acionadas digitando `M` (meio a meio), `P` (pulo) ou `L` (passe livre) na tela de pergunta.

## Ajustes na modelagem do banco em relação à Entrega 01

Durante o desenvolvimento a modelagem teve alguns ajustes pequenos (já refletidos em `slides_entrega02.pdf`):

1. `partida_perguntas.exibida_em` (novo): o servidor registra quando entregou a pergunta, pra calcular o tempo de
   resposta no próprio servidor (sem depender do relógio do cliente).
2. `partida_perguntas.alternativas_eliminadas` (novo): guarda o resultado do "meio a meio", pro estado continuar todo
   no banco.
3. `jogadores.nickname` agora ignora maiúsculas e minúsculas (`COLLATE NOCASE`), pra não existir "Ana" e "ana" ao
   mesmo tempo.
4. `partida_perguntas`: `ordem` não é única por partida, porque o pulo insere uma pergunta substituta na mesma ordem
   (a pulada continua no histórico com `ajuda_usada = 'pulo'`).
5. As 10 perguntas são sorteadas quando a partida é criada e gravadas em `partida_perguntas`.

## Estrutura do projeto

```text
config.py              portas, caminhos e estrutura do jogo
iniciar_servicos.py    sobe banco + 3 servidores + balanceador
banco/                 schema.sql, perguntas.json (48 perguntas), criar_banco.py (gera banco/quiz.db)
servidor/servidor.py   servidor REST
balanceador/           balanceador Round-Robin
cliente/cliente.py     interface de terminal
slides_entrega01.pdf   slides da Entrega 01 (versão original)
slides_entrega02.pdf   slides da Entrega 02 (modelagem do banco atualizada)
logs/                  balanceador.log (gerado ao executar)
```
