import sys
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from config import DB_PATH

RAIZ = Path(__file__).resolve().parent

def horario_atual():

    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def conectar():

    connection = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None) # as transações são abertas explicitamente (BEGIN IMMEDIATE)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection

def inicializar_banco(recriar=False):

    """Cria as tabelas e carrega as 48 perguntas"""
    if recriar and DB_PATH.exists():
        DB_PATH.unlink()

    connection = conectar()
    connection.execute("PRAGMA journal_mode = WAL") # leituras e escritas concorrentes entre os servidores.
    connection.executescript((RAIZ/"schema.sql").read_text(encoding="utf-8"))

    if connection.execute("SELECT COUNT(*) FROM perguntas").fetchone()[0] == 0:

        perguntas = json.loads((RAIZ/"perguntas.json").read_text(encoding="utf-8"))
        sql = """INSERT INTO perguntas (enunciado, alternativa_a, alternativa_b, alternativa_c,
        alternativa_d, correta, nivel) VALUES (?, ?, ?, ?, ?, ?, ?)"""
        for p in perguntas:
            connection.execute(sql,(p["enunciado"], p["a"], p["b"], p["c"], p["d"], p["correta"], p["nivel"]))


if __name__ == "__main__":

    inicializar_banco(recriar="--recriar" in sys.argv)
    connection = conectar()
    print(f"Banco pronto em {DB_PATH}")
    for nivel, quantidade in connection.execute("SELECT nivel, COUNT(*) FROM perguntas GROUP BY nivel"):
        print(f" {nivel:8s}: {quantidade} perguntas")