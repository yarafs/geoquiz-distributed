"""
Balanceador de carga do Quiz Online (Round-Robin)

Recebe as requisições dos clientes, escolhe um dos 3 servidores em ordem circular, repassa a requisição,
devolve a resposta ao cliente e registra uma linha de log por requisição:

IP/porta cliente; tipo requisicao; horario; servidor atribuido

Execução: python -m balanceador.balanceador
"""
import threading
from datetime import datetime

import requests
from flask import Flask, Response, jsonify, request

from config import ARQUIVO_LOG, BALANCEADOR_HOST, BALANCEADOR_PORTA, SERVIDORES

app = Flask(__name__)
app.json.ensure_ascii = False

TIMEOUT_SEG = 15

# Cabeçalhos que o Flask e o requests recalculam e que não devem ser repassados
IGNORAR_REQUISICAO = {"host", "content-length", "connection", "accept-encoding"}
IGNORAR_RESPOSTA = {"content-encoding", "content-length", "transfer-encoding", "connection"}

# Próximo servidor do Round-Robin
indice_rr = 0
lock_rr = threading.Lock() # o Flask atende várias requisições ao mesmo tempo
lock_log = threading.Lock()


def ordem_de_tentativa():
    """Retorna os servidores começando pelo da vez. Só o primeiro é o "escolhido", os demais são usados apenas se ele estiver fora do ar"""
    global indice_rr

    with lock_rr:
        inicio = indice_rr
        indice_rr = (indice_rr + 1) % len(SERVIDORES)

    return [SERVIDORES[(inicio + i) % len(SERVIDORES)] for i in range(len(SERVIDORES))]


def identificar_cliente():
    """Retorna o IP e a porta do cliente. O IP real do cliente vem no cabeçalho X-Forwarded-For e a porta de origem não é informada (fica "-")"""
    xff = request.headers.get("X-Forwarded-For")
    if xff:
        return xff.split(",")[0].strip() + ":-"
    return f"{request.remote_addr}:{request.environ.get('REMOTE_PORT', '-')}"


def registrar_log(cliente, tipo, servidor):
    horario = datetime.now().astimezone().isoformat(timespec="seconds")
    linha = f"{cliente}; {tipo}; {horario}; {servidor}\n"

    with lock_log:
        ARQUIVO_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(ARQUIVO_LOG, "a", encoding="utf-8") as arquivo:
            arquivo.write(linha)

@app.route("/", defaults={"caminho": ""}, methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
@app.route("/<path:caminho>", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
def encaminhar(caminho):
    tipo = f"{request.method} /{caminho}" # ex: "POST /jogos"
    cliente = identificar_cliente()
    corpo = request.get_data()
    cabecalhos = {k: v for k, v in request.headers if k.lower() not in IGNORAR_REQUISICAO}
    query = "?" + request.query_string.decode() if request.query_string else ""

    for servidor in ordem_de_tentativa():
        try:
            resposta = requests.request(
                request.method,
                f"{servidor['url']}/{caminho}{query}",
                data=corpo,
                headers=cabecalhos,
                timeout=TIMEOUT_SEG,
            )
        except requests.ConnectionError:
            # Servidor fora do ar, ou seja, a requisição nem chegou nele, então é seguro tentar o próximo
            continue
        except requests.Timeout:
            # A requisição pode já ter sido processada, então não reenvia (ex: criado o jogador)
            registrar_log(cliente, tipo, f"{servidor['nome']} (timeout)")
            return jsonify({"erro": "Tempo esgotado ao aguardar o servidor."}), 504

        registrar_log(cliente, tipo, servidor["nome"])
        saida = [(k, v) for k, v in resposta.headers.items() if k.lower() not in IGNORAR_RESPOSTA]
        return Response(resposta.content, status=resposta.status_code, headers=saida)

    registrar_log(cliente, tipo, "NENHUM (todos indisponíveis)")
    return jsonify({"erro": "Nenhum servidor disponível no momento"}), 503


if __name__ == "__main__":
    print(f"Balanceador em http://{BALANCEADOR_HOST}:{BALANCEADOR_PORTA}")
    app.run(host=BALANCEADOR_HOST, port=BALANCEADOR_PORTA, threaded=True)
