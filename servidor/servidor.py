"""
Servidor do Quiz Online

Recebe as requisições repassadas pelo balanceador e responde em JSON
Execução: python -m servidor.servidor --porta 5001 --nome servidor-1
"""
import argparse
import random
import sqlite3
from datetime import datetime, timezone

from flask import Flask, jsonify, request

from banco.criar_banco import conectar, horario_atual
from config import ESTRUTURA_JOGO, TOTAL_PERGUNTAS, FATOR_BONUS, PONTOS_NIVEL, PASTA_WEB

app = Flask(__name__, static_folder=PASTA_WEB, static_url_path="")
app.json.ensure_ascii = False

NOME_SERVIDOR = "servidor"


def montar_pergunta(linha):
    """Monta o JSON da pergunta enviado ao cliente (sem a alternativa correta).
    As alternativas eliminadas pelo "meio a meio" não são enviadas"""
    eliminadas = (linha["alternativas_eliminadas"] or "").split(",")
    return {
        "ordem": linha["ordem"],
        "nivel": linha["nivel"],
        "enunciado": linha["enunciado"],
        "alternativas": {letra: linha[f"alternativa_{letra}"] for letra in "abcd" if letra not in eliminadas},
    }


def ajudas_disponiveis(partida, nivel):
    """Quais ajudas o jogador ainda pode usar na pergunta de nível 'nivel'"""
    return {
        "meio_a_meio": not partida["meio_a_meio_usado"],
        "pulo": not partida["pulo_usado"],
        "passe_livre": not partida["passe_livre_usado"] and nivel != "final",  # não vale para a pergunta final
    }

@app.route("/")
def pagina_inicial():
    """Entrega a interface web (web/index.html)"""
    return app.send_static_file("index.html")

@app.route("/saude")
def saude():
    """Rota simples para verificar se o servidor está no ar"""
    return jsonify({"status": "ok", "servidor": NOME_SERVIDOR})


@app.route("/jogos", methods=["POST"])
def novo_jogo():
    """Registra o nickname, cria a partida, sorteia as perguntas e devolve a primeira"""
    dados = request.get_json(silent=True) or {}
    nickname = str(dados.get("nickname", "")).strip()

    if not 3 <= len(nickname) <= 20:
        return jsonify({"erro": "O nickname deve ter de 3 a 20 caracteres."}), 400

    connection = conectar()
    try:
        connection.execute("BEGIN IMMEDIATE")  # os 3 servidores escrevem no mesmo banco, então uma escrita por vez

        try:
            cursor = connection.execute(
                "INSERT INTO jogadores (nickname, criado_em) VALUES (?, ?)",
                (nickname, horario_atual()),
            )
        except sqlite3.IntegrityError:
            connection.execute("ROLLBACK")
            return jsonify({"erro": "Este nickname já foi utilizado. Escolha outro."}), 409

        jogador_id = cursor.lastrowid
        partida_id = connection.execute(
            "INSERT INTO partidas (jogador_id, data_inicio) VALUES (?, ?)",
            (jogador_id, horario_atual()),
        ).lastrowid

        # Sorteia as perguntas de cada nível e grava na partida
        ordem = 0
        for nivel, quantidade in ESTRUTURA_JOGO:
            ids = [linha["id"] for linha in connection.execute(
                "SELECT id FROM perguntas WHERE nivel = ?", (nivel,))]

            for pergunta_id in random.sample(ids, quantidade):
                ordem += 1
                connection.execute(
                    "INSERT INTO partida_perguntas (partida_id, pergunta_id, ordem, nivel) VALUES (?, ?, ?, ?)",
                    (partida_id, pergunta_id, ordem, nivel),
                )

        # Busca a primeira pergunta e marca a hora em que foi exibida
        primeira = buscar_pergunta_atual(connection, partida_id)

        connection.execute(
            "UPDATE partida_perguntas SET exibida_em = ? WHERE id = ?",
            (horario_atual(), primeira["pp_id"]),
        )

        connection.execute("COMMIT")
    finally:
        connection.close()

    return jsonify({
        "partida_id": partida_id,
        "jogador": nickname,
        "pontuacao": 0,
        "total_perguntas": TOTAL_PERGUNTAS,
        "ajudas": {"meio_a_meio": True, "pulo": True, "passe_livre": True},  # a 1ª pergunta nunca é a final
        "pergunta": montar_pergunta(primeira),
    }), 201


def buscar_pergunta_atual(connection, partida_id):
    """Retorna a pergunta que o jogador tem que responder agora (a primeira que ainda não foi respondida)"""
    return connection.execute(
        "SELECT pp.id AS pp_id, pp.ordem, pp.nivel, pp.exibida_em, pp.alternativas_eliminadas, "
        "q.correta, q.enunciado, q.alternativa_a, q.alternativa_b, q.alternativa_c, q.alternativa_d "
        "FROM partida_perguntas pp JOIN perguntas q ON q.id = pp.pergunta_id "
        "WHERE pp.partida_id = ? AND pp.respondida = 0 "
        "ORDER BY pp.ordem, pp.id LIMIT 1",
        (partida_id,),
    ).fetchone()


@app.route("/jogos/<int:partida_id>/resposta", methods=["POST"])
def responder(partida_id):
    """Confere a resposta da pergunta atual, calcula os pontos e devolve a próxima pergunta (ou o fim do jogo)"""
    dados = request.get_json(silent=True) or {}
    alternativa = str(dados.get("alternativa", "")).strip().lower()
    ordem = dados.get("ordem")  # o cliente manda qual pergunta está respondendo

    if alternativa not in ("a", "b", "c", "d"):
        return jsonify({"erro": "Alternativa inválida. Escolha A, B, C ou D."}), 400

    connection = conectar()
    try:
        connection.execute("BEGIN IMMEDIATE")

        partida = connection.execute(
            "SELECT p.status, p.pontuacao_total, p.pulo_usado, p.meio_a_meio_usado, p.passe_livre_usado, "
            "j.nickname FROM partidas p JOIN jogadores j ON j.id = p.jogador_id WHERE p.id = ?",
            (partida_id,),
        ).fetchone()

        if partida is None:
            connection.execute("ROLLBACK")
            return jsonify({"erro": "Partida não encontrada."}), 404

        if partida["status"] != "em_andamento":
            connection.execute("ROLLBACK")
            return jsonify({"erro": "Essa partida já terminou."}), 409

        atual = buscar_pergunta_atual(connection, partida_id)

        # Se a ordem não bate, essa resposta é de uma pergunta que já passou
        # (ex: o cliente reenviou a mesma requisição), então não conta de novo
        if ordem != atual["ordem"]:
            connection.execute("ROLLBACK")
            return jsonify({"erro": "Essa pergunta já foi respondida."}), 409

        # Alternativa eliminada pelo "meio a meio" não pode ser escolhida
        if alternativa in (atual["alternativas_eliminadas"] or "").split(","):
            connection.execute("ROLLBACK")
            return jsonify({"erro": "Essa alternativa foi eliminada pelo meio a meio."}), 400

        # Tempo de resposta calculado no servidor, a partir de quando a pergunta foi entregue
        exibida_em = datetime.fromisoformat(atual["exibida_em"])
        segundos = int((datetime.now(timezone.utc) - exibida_em).total_seconds())

        acertou = alternativa == atual["correta"]
        nivel = atual["nivel"]

        bonus = 0
        pontos = 0
        if acertou:
            # int() porque o fator do nível médio é 1.5 e a pontuação é sempre inteira
            bonus = int(max(0, 60 - segundos) * FATOR_BONUS[nivel])
            pontos = PONTOS_NIVEL[nivel] + bonus

        connection.execute(
            "UPDATE partida_perguntas SET respondida = 1, acertou = ?, tempo_resposta_seg = ?, "
            "pontos_obtidos = ? WHERE id = ?",
            (acertou, segundos, pontos, atual["pp_id"]),
        )

        # Se errou, os pontos são 0, então fica com o que tinha até a pergunta anterior
        pontuacao = partida["pontuacao_total"] + pontos

        proxima = None
        if not acertou:
            status = "finalizado"
        elif atual["ordem"] == TOTAL_PERGUNTAS:
            status = "vencedor"  # acertou a pergunta final
        else:
            status = "em_andamento"
            proxima = buscar_pergunta_atual(connection, partida_id)
            connection.execute(
                "UPDATE partida_perguntas SET exibida_em = ? WHERE id = ?",
                (horario_atual(), proxima["pp_id"]),
            )

        if status == "em_andamento":
            connection.execute(
                "UPDATE partidas SET pontuacao_total = ? WHERE id = ?",
                (pontuacao, partida_id),
            )
        else:
            connection.execute(
                "UPDATE partidas SET pontuacao_total = ?, status = ?, data_fim = ? WHERE id = ?",
                (pontuacao, status, horario_atual(), partida_id),
            )

        connection.execute("COMMIT")
    finally:
        connection.close()

    resposta = {
        "acertou": acertou,
        "correta": atual["correta"],
        "tempo_seg": segundos,
        "pontos_obtidos": pontos,
        "bonus": bonus,
        "pontuacao": pontuacao,
        "status": status,
        "jogador": partida["nickname"],
        "total_perguntas": TOTAL_PERGUNTAS,
        "ajudas": None,
        "pergunta": None,
    }

    # Só manda a próxima pergunta se o jogo continua (de novo sem a alternativa correta)
    if proxima is not None:
        resposta["pergunta"] = montar_pergunta(proxima)
        resposta["ajudas"] = ajudas_disponiveis(partida, proxima["nivel"])

    return jsonify(resposta)


@app.route("/jogos/<int:partida_id>/ajuda", methods=["POST"])
def usar_ajuda(partida_id):
    """Aplica uma ajuda (meio_a_meio, pulo ou passe_livre) na pergunta atual e devolve o novo estado do jogo.
    Cada ajuda só pode ser usada uma vez por partida"""
    dados = request.get_json(silent=True) or {}
    ajuda = str(dados.get("ajuda", "")).strip().lower()
    ordem = dados.get("ordem")  # o cliente manda em qual pergunta está usando a ajuda

    if ajuda not in ("meio_a_meio", "pulo", "passe_livre"):
        return jsonify({"erro": "Ajuda inválida. Use meio_a_meio, pulo ou passe_livre."}), 400

    sql_partida = ("SELECT p.status, p.pontuacao_total, p.pulo_usado, p.meio_a_meio_usado, p.passe_livre_usado, "
                   "j.nickname FROM partidas p JOIN jogadores j ON j.id = p.jogador_id WHERE p.id = ?")

    connection = conectar()
    try:
        connection.execute("BEGIN IMMEDIATE")

        partida = connection.execute(sql_partida, (partida_id,)).fetchone()

        if partida is None:
            connection.execute("ROLLBACK")
            return jsonify({"erro": "Partida não encontrada."}), 404

        if partida["status"] != "em_andamento":
            connection.execute("ROLLBACK")
            return jsonify({"erro": "Essa partida já terminou."}), 409

        atual = buscar_pergunta_atual(connection, partida_id)

        if ordem != atual["ordem"]:
            connection.execute("ROLLBACK")
            return jsonify({"erro": "Essa pergunta já foi respondida."}), 409

        if not ajudas_disponiveis(partida, atual["nivel"])[ajuda]:
            connection.execute("ROLLBACK")
            if ajuda == "passe_livre" and atual["nivel"] == "final" and not partida["passe_livre_usado"]:
                return jsonify({"erro": "O passe livre não pode ser usado na pergunta final."}), 409
            return jsonify({"erro": "Você já usou essa ajuda."}), 409

        resposta = {"ajuda": ajuda}

        if ajuda == "meio_a_meio":
            # Sorteia 2 das 3 alternativas incorretas e elimina. O tempo da pergunta continua correndo
            incorretas = [letra for letra in "abcd" if letra != atual["correta"]]
            eliminadas = random.sample(incorretas, 2)
            connection.execute(
                "UPDATE partida_perguntas SET alternativas_eliminadas = ?, ajuda_usada = 'meio_a_meio' WHERE id = ?",
                (",".join(sorted(eliminadas)), atual["pp_id"]),
            )
            connection.execute("UPDATE partidas SET meio_a_meio_usado = 1 WHERE id = ?", (partida_id,))

        elif ajuda == "pulo":
            # Troca a pergunta por outra do mesmo nível que ainda não saiu nessa partida. A pulada fica no
            # histórico (ajuda_usada = 'pulo') e a substituta entra na mesma ordem, com o tempo zerado
            candidatas = [linha["id"] for linha in connection.execute(
                "SELECT id FROM perguntas WHERE nivel = ? AND id NOT IN "
                "(SELECT pergunta_id FROM partida_perguntas WHERE partida_id = ?)",
                (atual["nivel"], partida_id),
            )]
            if not candidatas:
                connection.execute("ROLLBACK")
                return jsonify({"erro": "Não há pergunta substituta disponível."}), 409

            connection.execute(
                "UPDATE partida_perguntas SET respondida = 1, ajuda_usada = 'pulo' WHERE id = ?",
                (atual["pp_id"],),
            )
            connection.execute(
                "INSERT INTO partida_perguntas (partida_id, pergunta_id, ordem, nivel, exibida_em) "
                "VALUES (?, ?, ?, ?, ?)",
                (partida_id, random.choice(candidatas), atual["ordem"], atual["nivel"], horario_atual()),
            )
            connection.execute("UPDATE partidas SET pulo_usado = 1 WHERE id = ?", (partida_id,))

        else:  # passe_livre: acerta automaticamente, vale os pontos do nível mas sem bônus de tempo
            exibida_em = datetime.fromisoformat(atual["exibida_em"])
            segundos = int((datetime.now(timezone.utc) - exibida_em).total_seconds())
            pontos = PONTOS_NIVEL[atual["nivel"]]

            connection.execute(
                "UPDATE partida_perguntas SET respondida = 1, acertou = 1, tempo_resposta_seg = ?, "
                "pontos_obtidos = ?, ajuda_usada = 'passe_livre' WHERE id = ?",
                (segundos, pontos, atual["pp_id"]),
            )
            connection.execute(
                "UPDATE partidas SET pontuacao_total = pontuacao_total + ?, passe_livre_usado = 1 WHERE id = ?",
                (pontos, partida_id),
            )
            # O passe livre nunca é na pergunta final, então sempre existe uma próxima pergunta
            proxima = buscar_pergunta_atual(connection, partida_id)
            connection.execute(
                "UPDATE partida_perguntas SET exibida_em = ? WHERE id = ?",
                (horario_atual(), proxima["pp_id"]),
            )
            resposta.update({"acertou": True, "correta": atual["correta"], "tempo_seg": segundos,
                             "pontos_obtidos": pontos, "bonus": 0})

        # Estado atualizado depois da ajuda (pontuação, ajudas restantes e a pergunta a exibir)
        partida = connection.execute(sql_partida, (partida_id,)).fetchone()
        pergunta = buscar_pergunta_atual(connection, partida_id)

        connection.execute("COMMIT")
    finally:
        connection.close()

    resposta.update({
        "jogador": partida["nickname"],
        "pontuacao": partida["pontuacao_total"],
        "total_perguntas": TOTAL_PERGUNTAS,
        "ajudas": ajudas_disponiveis(partida, pergunta["nivel"]),
        "pergunta": montar_pergunta(pergunta),
    })
    return jsonify(resposta)


@app.route("/ranking")
def ranking():
    """Devolve as 10 maiores pontuações, só de quem venceu o jogo"""
    connection = conectar()
    try:
        # Em caso de empate, fica na frente quem terminou o jogo primeiro
        linhas = connection.execute(
            "SELECT j.nickname, p.pontuacao_total FROM partidas p "
            "JOIN jogadores j ON j.id = p.jogador_id "
            "WHERE p.status = 'vencedor' "
            "ORDER BY p.pontuacao_total DESC, p.data_fim LIMIT 10"
        ).fetchall()
    finally:
        connection.close()

    lista = []
    for linha in linhas:
        lista.append({"nickname": linha["nickname"], "pontuacao": linha["pontuacao_total"]})

    return jsonify({"ranking": lista})


def main():
    global NOME_SERVIDOR

    parser = argparse.ArgumentParser()
    parser.add_argument("--porta", type=int, required=True)
    parser.add_argument("--nome", default=None)
    args = parser.parse_args()

    NOME_SERVIDOR = args.nome or f"servidor-{args.porta}"
    app.run(host="127.0.0.1", port=args.porta, threaded=True)


if __name__ == "__main__":
    main()
