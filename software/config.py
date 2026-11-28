"""
config.py — Carrega e salva as configurações do usuário em config.json.

O arquivo guarda: porta serial usada por último, direção do sensor, limites de
distância/tempo de cada estado, padrões de buzzer gravados e qual padrão toca em
cada estado.
"""

import copy
import json
import os
import sys

def _pasta_gravavel(pasta):
    """Testa se dá para criar arquivos na pasta (os.access não é confiável no Windows)."""
    teste = os.path.join(pasta, ".aprumo_teste")
    try:
        with open(teste, "w", encoding="utf-8"):
            pass
        os.remove(teste)
        return True
    except OSError:
        return False


def _escolher_pasta_dados():
    """Pasta onde ficam config.json e aprumo.db.

    Rodando como .exe (PyInstaller), __file__ aponta para uma pasta temporária que
    é apagada ao fechar; por isso usamos a pasta onde está o próprio .exe.
    Se essa pasta não aceitar gravação (ex: o .exe foi colocado em
    "Arquivos de Programas"), usamos %APPDATA%\\Aprumo.
    """
    if getattr(sys, "frozen", False):
        pasta = os.path.dirname(sys.executable)
    else:
        pasta = os.path.dirname(os.path.abspath(__file__))
    if _pasta_gravavel(pasta):
        return pasta
    reserva = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Aprumo")
    os.makedirs(reserva, exist_ok=True)
    return reserva


PASTA_PROJETO = _escolher_pasta_dados()
CAMINHO_CONFIG = os.path.join(PASTA_PROJETO, "config.json")

# Valores usados na primeira execução (ou se o config.json estiver corrompido)
CONFIG_PADRAO = {
    "serial": {"porta": "", "baud": 9600},

    # "aumenta": a postura piora quando a distância AUMENTA
    #            (ex: sensor no encosto da cadeira — ao curvar, as costas se afastam)
    # "diminui": a postura piora quando a distância DIMINUI
    #            (ex: sensor no monitor — ao curvar, o rosto se aproxima da tela)
    "direcao": "aumenta",

    # Cada estado tem um limite (cm) e um tempo (min) que a condição precisa durar.
    "estados": {
        "ok":       {"limite_cm": 12.0, "tempo_min": 0.1},
        "atencao":  {"limite_cm": 15.0, "tempo_min": 0.5},
        "correcao": {"limite_cm": 20.0, "tempo_min": 1.0},
    },

    # Biblioteca de padrões de buzzer: nome -> lista de ms (ligado, desligado, ligado...)
    "padroes": {
        "Bipe curto": [120],
        "Bipe duplo": [150, 100, 150],
        "Alarme": [400, 150, 400, 150, 400],
    },

    # Padrão associado a cada estado (None = sem som)
    "buzzer": {"atencao": "Bipe duplo", "correcao": "Alarme"},

    # Detecção de ausência: quando a pessoa sai da cadeira, o sensor passa a medir
    # algo bem mais longe (parede, mesa) ou fica sem eco. Se isso durar tempo_min,
    # o estado vira "Ausente" e os alertas param. "Longe" = maior limite dos
    # estados + margem_cm.
    "ausencia": {"ativa": True, "tempo_min": 0.2, "margem_cm": 25.0},

    # Resultado da última calibração inteligente (None = nunca calibrado).
    # Ex: {"data": "2026-11-18 14:32", "base_cm": 11.2, "curvada_cm": 19.5,
    #      "ruido_cm": 0.3, "direcao": "aumenta"}
    "calibracao": None,
}


def _mesclar(padrao, carregado):
    """Mescla o dicionário carregado sobre o padrão, para não faltar nenhuma chave
    caso o config.json seja de uma versão anterior do programa."""
    resultado = copy.deepcopy(padrao)
    for chave, valor in carregado.items():
        if isinstance(resultado.get(chave), dict):
            if not isinstance(valor, dict):
                continue  # tipo errado no arquivo (editado à mão?): mantém o padrão
            if chave == "padroes":
                resultado[chave] = valor  # a lista de padrões é sempre a do usuário
            else:
                resultado[chave] = _mesclar(resultado[chave], valor)
        else:
            resultado[chave] = valor
    return resultado


def _corrigir_ausencia(config):
    """Valores da detecção de ausência com tipo ou faixa errados voltam ao padrão."""
    ausencia = config["ausencia"]
    padrao = CONFIG_PADRAO["ausencia"]
    faixas = {"tempo_min": (0.05, 120), "margem_cm": (1, 400)}
    for chave, (minimo, maximo) in faixas.items():
        valor = ausencia.get(chave)
        if (isinstance(valor, bool) or not isinstance(valor, (int, float))
                or not minimo <= valor <= maximo):
            ausencia[chave] = padrao[chave]
    ausencia["ativa"] = bool(ausencia.get("ativa", padrao["ativa"]))
    return config


def carregar():
    """Lê o config.json. Se não existir ou estiver inválido, usa o padrão."""
    if not os.path.exists(CAMINHO_CONFIG):
        return copy.deepcopy(CONFIG_PADRAO)
    try:
        with open(CAMINHO_CONFIG, encoding="utf-8") as arquivo:
            return _corrigir_ausencia(_mesclar(CONFIG_PADRAO, json.load(arquivo)))
    except (OSError, json.JSONDecodeError, AttributeError, TypeError):
        print("[config] config.json inválido — usando configuração padrão.")
        return copy.deepcopy(CONFIG_PADRAO)


def salvar(config):
    """Grava a configuração atual no config.json (formatado, legível).

    Grava primeiro num arquivo temporário e depois troca: se o programa fechar no
    meio da gravação, o config.json antigo continua inteiro.
    Retorna True se conseguiu gravar."""
    temporario = CAMINHO_CONFIG + ".tmp"
    try:
        with open(temporario, "w", encoding="utf-8") as arquivo:
            json.dump(config, arquivo, ensure_ascii=False, indent=2)
        os.replace(temporario, CAMINHO_CONFIG)
        return True
    except OSError as erro:
        print(f"[config] não foi possível salvar o config.json: {erro}")
        return False
