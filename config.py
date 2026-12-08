"""Configuração central do sistema (pode ser sobrescrita por variáveis de ambiente)."""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

# Banco de dados SQLite compartilhado pelos 3 servidores
DB_PATH = Path(os.environ.get("QUIZ_DB", RAIZ / "banco" / "quiz.db"))

# Balanceador (único ponto de acesso; é ele que o ngrok expõe)
BALANCEADOR_HOST = os.environ.get("QUIZ_BALANCEADOR_HOST", "0.0.0.0")
BALANCEADOR_PORTA = int(os.environ.get("QUIZ_BALANCEADOR_PORTA", 8000))
ARQUIVO_LOG = Path(os.environ.get("QUIZ_LOG", RAIZ / "logs" / "balanceador.log"))

# Pasta com a interface web (HTML e CSS)
PASTA_WEB = RAIZ / "web"

# Servidores de aplicação (todos locais, na mesma máquina do balanceador)
SERVIDOR_PORTA_BASE = int(os.environ.get("QUIZ_SERVIDOR_PORTA_BASE", 5001))
QTD_SERVIDORES = 3
SERVIDORES = [
    {"nome": f"servidor-{i + 1}", "url": f"http://127.0.0.1:{SERVIDOR_PORTA_BASE + i}"}
    for i in range(QTD_SERVIDORES)
]

# Estrutura de um jogo: (nível, quantidade de perguntas sorteadas, pontuação de cada nível quando o jogador acerta)
ESTRUTURA_JOGO = [("facil", 3), ("medio", 3), ("dificil", 3), ("final", 1)]
TOTAL_PERGUNTAS = sum(q for _, q in ESTRUTURA_JOGO)  # 10
PONTOS_NIVEL = {"facil": 50, "medio": 100, "dificil": 300, "final": 1000}

# Bônus por tempo: max(0, 60 - segundos) * fator
FATOR_BONUS = {"facil": 1, "medio": 1.5, "dificil": 2, "final": 10}
