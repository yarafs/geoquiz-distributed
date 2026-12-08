-- Modelagem do banco do Quiz Online (SQLite3)

CREATE TABLE IF NOT EXISTS perguntas (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    enunciado     TEXT    NOT NULL,
    alternativa_a TEXT    NOT NULL,
    alternativa_b TEXT    NOT NULL,
    alternativa_c TEXT    NOT NULL,
    alternativa_d TEXT    NOT NULL,
    correta       CHAR(1) NOT NULL CHECK (correta IN ('a','b','c','d')),
    nivel         TEXT    NOT NULL CHECK (nivel IN ('facil','medio','dificil','final'))
);

CREATE TABLE IF NOT EXISTS jogadores (
    id        INTEGER  PRIMARY KEY AUTOINCREMENT,
    nickname  TEXT     NOT NULL UNIQUE COLLATE NOCASE,  -- "Ana" e "ana" contam como o mesmo
    criado_em DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS partidas (
    id                INTEGER  PRIMARY KEY AUTOINCREMENT,
    jogador_id        INTEGER  NOT NULL REFERENCES jogadores(id),
    pontuacao_total   INTEGER  NOT NULL DEFAULT 0,
    status            TEXT     NOT NULL DEFAULT 'em_andamento'
                      CHECK (status IN ('em_andamento','finalizado','vencedor')),
    pulo_usado        BOOLEAN  NOT NULL DEFAULT 0,
    meio_a_meio_usado BOOLEAN  NOT NULL DEFAULT 0,
    passe_livre_usado BOOLEAN  NOT NULL DEFAULT 0,
    data_inicio       DATETIME NOT NULL,
    data_fim          DATETIME
);

-- Histórico detalhado: uma linha por pergunta sorteada para a partida.
-- A pergunta atual é a primeira linha (menor ordem, depois menor id) com respondida = 0.
-- Um pulo marca a linha como respondida/ajuda 'pulo' e insere uma nova linha
-- (mesma ordem) com a pergunta substituta; por isso 'ordem' não é UNIQUE.
CREATE TABLE IF NOT EXISTS partida_perguntas (
    id                      INTEGER  PRIMARY KEY AUTOINCREMENT,
    partida_id              INTEGER  NOT NULL REFERENCES partidas(id),
    pergunta_id             INTEGER  NOT NULL REFERENCES perguntas(id),
    ordem                   INTEGER  NOT NULL CHECK (ordem BETWEEN 1 AND 10),
    nivel                   TEXT     NOT NULL,
    respondida              BOOLEAN  NOT NULL DEFAULT 0,
    acertou                 BOOLEAN,
    tempo_resposta_seg      INTEGER,
    pontos_obtidos          INTEGER  NOT NULL DEFAULT 0,      -- inclui bônus
    ajuda_usada             TEXT     CHECK (ajuda_usada IN ('pulo','meio_a_meio','passe_livre')),
    exibida_em              DATETIME,   -- NOVO: instante em que o servidor entregou a pergunta (base do cálculo de tempo)
    alternativas_eliminadas TEXT,       -- NOVO: ex. 'b,d' (resultado do meio a meio)
    UNIQUE (partida_id, pergunta_id)
);

CREATE INDEX IF NOT EXISTS idx_pp_partida ON partida_perguntas(partida_id, respondida, ordem, id);
CREATE INDEX IF NOT EXISTS idx_partidas_ranking ON partidas(status, pontuacao_total DESC);
