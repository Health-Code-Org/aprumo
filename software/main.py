"""
main.py — Ponto de entrada do Aprumo (monitor de postura com Arduino).

Execute com:
    python main.py

Estrutura do projeto:
    main.py               inicia o programa (e registra erros em aprumo_erros.log)
    ui.py                 janela principal (junta tudo)
    aba_status.py         aba Status (tempo real)
    aba_configuracoes.py  aba Configurações (limites e alertas)
    gravador_ritmo.py     gravador de ritmo por toque (usado na aba Configurações)
    aba_historico.py      aba Histórico (tabela + gráfico)
    estados.py            lógica dos estados de postura
    calibracao.py         cálculo da calibração inteligente
    assistente_calibracao.py  janela da calibração passo a passo
    serial_handler.py     comunicação serial com o Arduino (+ simulador)
    db.py                 histórico em SQLite
    config.py             configurações salvas em config.json
    tema.py               paleta de cores Aprumo
    utils.py              funções auxiliares
"""

import os
import traceback
from datetime import datetime
from tkinter import messagebox

from config import PASTA_PROJETO

CAMINHO_LOG = os.path.join(PASTA_PROJETO, "aprumo_erros.log")


def registrar_erro(texto):
    """Anota um erro no aprumo_erros.log. No .exe não existe terminal para mostrar
    os erros, então esse arquivo é a forma de descobrir o que aconteceu."""
    try:
        with open(CAMINHO_LOG, "a", encoding="utf-8") as arquivo:
            arquivo.write(f"\n===== {datetime.now():%Y-%m-%d %H:%M:%S} =====\n{texto}")
    except OSError:
        pass
    print(texto)


def main():
    try:
        from ui import AppAprumo
        app = AppAprumo()
    except Exception:  # noqa: BLE001 — qualquer erro ao abrir precisa ser mostrado
        detalhe = traceback.format_exc()
        registrar_erro(detalhe)
        messagebox.showerror("Aprumo", "O Aprumo não conseguiu abrir.\n\n"
                                       f"Detalhes salvos em:\n{CAMINHO_LOG}\n\n"
                                       f"{detalhe.strip().splitlines()[-1]}")
        return

    # Erros dentro de botões e laços da interface: registra e segue funcionando
    def ao_erro_interface(tipo, valor, tb):
        registrar_erro("".join(traceback.format_exception(tipo, valor, tb)))

    app.report_callback_exception = ao_erro_interface
    app.mainloop()


if __name__ == "__main__":
    main()
