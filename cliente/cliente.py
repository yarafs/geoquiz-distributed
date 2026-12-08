"""
Cliente do Quiz Online (terminal)

Conversa apenas com o balanceador de carga
Execução: python -m cliente.cliente [--url http://localhost:8000]
"""
import argparse

import requests

URL_PADRAO = "http://localhost:8000"
TIMEOUT_SEG = 20

NOMES_NIVEL = {"facil": "Fácil", "medio": "Médio", "dificil": "Difícil", "final": "Final"}

# Ajudas: tecla digitada pelo jogador -> (nome enviado ao servidor, nome exibido)
AJUDAS = {
    "m": ("meio_a_meio", "Meio a meio"),
    "p": ("pulo", "Pulo"),
    "l": ("passe_livre", "Passe livre"),
}

# Cabeçalho necessário apenas quando o acesso é feito por um link do ngrok
CABECALHOS = {"ngrok-skip-browser-warning": "1"}


def mostrar_tela_inicial():
    print("\n" + "=" * 40)
    print("            QUIZ ONLINE")
    print("=" * 40)
    print("\n1 - Novo jogo")
    print("2 - Top 10 pontuações")
    print("0 - Sair")


def mostrar_pergunta(jogo):
    pergunta = jogo["pergunta"]
    nivel = NOMES_NIVEL[pergunta["nivel"]]

    # Barra de status, mostrando tudo que o jogador precisa saber em uma linha só
    status = (f" {jogo['jogador']}  |  {jogo['pontuacao']} pts  |  "
              f"Pergunta {pergunta['ordem']}/{jogo['total_perguntas']}  |  {nivel} ")

    # O tamanho do "-" acompanha o tamanho do nickname do jogador, para ficar mais bonito
    print("\n\n\n" + "-" * len(status))
    print(status)
    print("-" * len(status))
    print(f"\n {pergunta['ordem']:02d}) {pergunta['enunciado']}\n")  # :02d deixa o número com 2 dígitos (01, 02...)
    for letra, texto in pergunta["alternativas"].items():
        print(f"   {letra.upper()}) {texto}")

    # Lista só as ajudas que o jogador ainda pode usar (o servidor informa quais)
    disponiveis = [f"[{tecla.upper()}] {nome}" for tecla, (chave, nome) in AJUDAS.items()
                   if jogo["ajudas"][chave]]
    print("\n Ajudas disponíveis: " + ("   ".join(disponiveis) if disponiveis else "nenhuma"))


def mensagem_de_erro(resposta):
    """Pega a mensagem de erro enviada pelo servidor, se houver"""
    try:
        return resposta.json()["erro"]
    except (ValueError, KeyError):
        return f"Erro {resposta.status_code} ao falar com o servidor."


def novo_jogo(url):
    """Pede o nickname, cria o jogo e devolve os dados da partida (ou None se falhar)"""
    while True:
        nickname = input("\nDigite seu nickname: ").strip()

        try:
            resposta = requests.post(
                f"{url}/jogos",
                json={"nickname": nickname},
                headers=CABECALHOS,
                timeout=TIMEOUT_SEG,
            )
        except requests.RequestException:
            print("Não foi possível conectar ao balanceador. Tente novamente mais tarde.")
            return None

        if resposta.status_code == 201:
            return resposta.json()

        print(mensagem_de_erro(resposta))

        # 400 (nickname inválido) e 409 (já usado): o jogador pode tentar outro
        if resposta.status_code not in (400, 409):
            return None


def pedir_ajuda(url, partida_id, ordem, ajuda):
    """Pede uma ajuda ao servidor. Devolve o novo estado do jogo, ou None se a ajuda não foi aplicada"""
    try:
        resposta = requests.post(
            f"{url}/jogos/{partida_id}/ajuda",
            json={"ordem": ordem, "ajuda": ajuda},
            headers=CABECALHOS,
            timeout=TIMEOUT_SEG,
        )
    except requests.RequestException:
        print("Não foi possível conectar ao balanceador. Tente novamente.")
        return None

    if resposta.status_code != 200:
        print("\n" + mensagem_de_erro(resposta))
        return None

    return resposta.json()


def mostrar_resultado_ajuda(resultado, pergunta_anterior):
    """Mensagem que antecede a tela seguinte, de acordo com a ajuda utilizada"""
    if resultado["ajuda"] == "meio_a_meio":
        print("\nMEIO A MEIO! Duas alternativas incorretas foram eliminadas.")
    elif resultado["ajuda"] == "pulo":
        print("\nPULO! A pergunta foi trocada por outra do mesmo nível.")
    else:
        correta = resultado["correta"]
        print(f"\nPASSE LIVRE! Você acertou automaticamente (a correta era {correta.upper()}) "
              f"{pergunta_anterior['alternativas'][correta]}")
        print(f"+{resultado['pontos_obtidos']} pontos (sem bônus de tempo)")


def mostrar_fim_de_jogo(resultado):
    print("\n\n\n" + "=" * 40)
    print("              FIM DE JOGO")
    print("=" * 40)
    print(f"\nJogador: {resultado['jogador']}")
    print(f"Pontuação final: {resultado['pontuacao']}\n\n")


def mostrar_vencedor(resultado):
    print("\n\n\n" + "=" * 40)
    print("        PARABÉNS, VOCÊ VENCEU!")
    print("=" * 40)
    print(f"\n{resultado['jogador']}, você acertou todas as perguntas!")
    print(f"Pontuação final: {resultado['pontuacao']}\n\n")


def mostrar_ranking(url):
    """Busca o ranking no servidor e mostra as 10 maiores pontuações"""
    try:
        resposta = requests.get(f"{url}/ranking", headers=CABECALHOS, timeout=TIMEOUT_SEG)
    except requests.RequestException:
        print("\nNão foi possível conectar ao balanceador. Tente novamente mais tarde.")
        return

    if resposta.status_code != 200:
        print("\n" + mensagem_de_erro(resposta))
        return

    ranking = resposta.json()["ranking"]

    print("\n\n\n" + "=" * 40)
    print("          MAIORES PONTUAÇÕES")
    print("=" * 40 + "\n")

    if not ranking:
        print("Ninguém venceu o quiz ainda. Seja o primeiro :)")
    else:
        for posicao, jogador in enumerate(ranking, start=1):
            # :>2 alinha a posição, :<20 reserva espaço pro nickname (máximo de 20 caracteres)
            print(f" {posicao:>2}. {jogador['nickname']:<20} {jogador['pontuacao']:>6} pts")

    print("\n")


def jogar(url, jogo):
    """Mostra as perguntas e envia as respostas até o jogo acabar"""
    partida_id = jogo["partida_id"]  # só vem na resposta do POST /jogos, então guarda aqui

    while True:
        mostrar_pergunta(jogo)
        pergunta = jogo["pergunta"]

        alternativa = input("\n> Sua resposta (A-D) ou ajuda (M, P, L): ").strip().lower()

        # Ajuda: o servidor aplica e devolve a tela seguinte (mesmo formato de uma pergunta)
        if alternativa in AJUDAS:
            chave, nome = AJUDAS[alternativa]
            if not jogo["ajudas"][chave]:
                print(f"\nA ajuda \"{nome}\" não está disponível.")
                continue

            resultado = pedir_ajuda(url, partida_id, pergunta["ordem"], chave)
            if resultado:
                mostrar_resultado_ajuda(resultado, pergunta)
                jogo = resultado
            continue

        # Só aceita alternativas que ainda estão na tela (as eliminadas pelo meio a meio não aparecem)
        if alternativa not in pergunta["alternativas"]:
            print("\nOpção inválida.")
            continue

        try:
            resposta = requests.post(
                f"{url}/jogos/{partida_id}/resposta",
                json={"ordem": pergunta["ordem"], "alternativa": alternativa},
                headers=CABECALHOS,
                timeout=TIMEOUT_SEG,
            )
        except requests.RequestException:
            print("Não foi possível conectar ao balanceador. O jogo foi interrompido.")
            return

        if resposta.status_code != 200:
            print(mensagem_de_erro(resposta))
            return

        resultado = resposta.json()
        correta = resultado["correta"]

        if resultado["acertou"]:
            base = resultado["pontos_obtidos"] - resultado["bonus"]
            print(f"\nRESPOSTA CORRETA! +{resultado['pontos_obtidos']} pontos"
                  f" ({base} + {resultado['bonus']} de bônus, respondeu em {resultado['tempo_seg']}s)")
        else:
            print(f"\nRESPOSTA ERRADA! A correta era {correta.upper()}) {pergunta['alternativas'][correta]}")

        if resultado["status"] == "finalizado":
            mostrar_fim_de_jogo(resultado)
            return
        if resultado["status"] == "vencedor":
            mostrar_vencedor(resultado)
            return

        # O jogo continua: a resposta já traz a próxima pergunta, no mesmo formato do POST /jogos
        jogo = resultado


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=URL_PADRAO, help="endereço do balanceador")
    args = parser.parse_args()
    url = args.url.rstrip("/")

    while True:
        mostrar_tela_inicial()
        opcao = input("> Escolha uma opção: ").strip()

        if opcao == "1":
            jogo = novo_jogo(url)
            if jogo:
                jogar(url, jogo)

        elif opcao == "2":
            mostrar_ranking(url)

        elif opcao == "0":
            print("\nAté logo!\n")
            break

        else:
            print("Opção inválida.")


if __name__ == "__main__":
    main()
