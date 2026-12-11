"""Sobe banco + 3 servidores + balanceador na mesma máquina e abre o jogo no navegador. Ctrl+C encerra tudo

Uso: python iniciar_servicos.py [--sem-navegador]
"""
import subprocess
import sys
import time
import webbrowser

from banco.criar_banco import inicializar_banco
from config import BALANCEADOR_PORTA, SERVIDOR_PORTA_BASE, SERVIDORES


def main():
    inicializar_banco()
    procs = []
    try:
        for i, s in enumerate(SERVIDORES):
            procs.append(subprocess.Popen([sys.executable, "-m", "servidor.servidor",
                                           "--porta", str(SERVIDOR_PORTA_BASE + i), "--nome", s["nome"]]))
        time.sleep(1.5)
        procs.append(subprocess.Popen([sys.executable, "-m", "balanceador.balanceador"]))
        print(f"\nSistema no ar. Balanceador em http://localhost:{BALANCEADOR_PORTA}"
              f"\nPara acesso externo: ngrok http {BALANCEADOR_PORTA}\nCtrl+C para encerrar.\n")
        
        # Abre o jogo no navegador padrão. Espera 1s antes, para o balanceador terminar de subir
        if "--sem-navegador" not in sys.argv:
            time.sleep(1)
            webbrowser.open(f"http://localhost:{BALANCEADOR_PORTA}")

        avisados = set()
        while procs[-1].poll() is None:  # só encerra se o balanceador cair
            for p in procs[:-1]:
                if p.poll() is not None and p.pid not in avisados:
                    avisados.add(p.pid)  # servidor caiu: o balanceador passa a usar os demais
                    print(f"[aviso] um servidor encerrou (pid {p.pid}); o balanceador seguirá com os demais.")
            time.sleep(1)
        print("O balanceador encerrou; finalizando.")
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            p.wait()


if __name__ == "__main__":
    main()
