"""
calibracao.py — Cálculos da calibração inteligente (sem interface).

A ideia: em vez de o usuário chutar números em centímetros, o Aprumo mede duas
posturas da própria pessoa e calcula os limites sozinho.

    1. Postura correta  -> distância "ideal" (mediana) e o ruído do sensor
    2. Postura curvada  -> como a distância muda quando a pessoa relaxa

Com essas duas medidas o programa descobre:
    - a DIREÇÃO (ao curvar, a distância aumenta ou diminui?);
    - a AMPLITUDE (quantos cm separam a postura boa da curvada);
    - limites proporcionais a essa amplitude, nunca menores que o ruído do sensor.

Regra dos limites (desvio a partir da postura correta, no sentido da piora):
    OK        até 25% da amplitude  (mínimo: 2,5x o ruído ou 1 cm)
    Atenção   a partir de 50%
    Correção  a partir de 85% (quase a postura curvada que a pessoa mostrou)

Se o usuário pular a postura curvada, usa uma amplitude padrão de 8 cm na
direção já configurada.
"""

import statistics

from estados import (ATENCAO, CORRECAO, DISTANCIA_MAXIMA, DISTANCIA_MINIMA, OK, leitura_valida,
                     validar_limites)

# Frações da amplitude (postura correta -> curvada) para cada limite
FRACAO_OK = 0.25
FRACAO_ATENCAO = 0.50
FRACAO_CORRECAO = 0.85

AMPLITUDE_PADRAO_CM = 8.0     # usada quando o usuário pula a postura curvada
AMPLITUDE_MINIMA_CM = 2.0     # abaixo disso, o sensor não está "vendo" a diferença
ESPACO_MINIMO_CM = 0.5        # distância mínima entre dois limites
RUIDO_MAXIMO_CM = 1.5         # acima disso a pessoa se mexeu durante a medição
PROPORCAO_MINIMA_VALIDAS = 0.6
PROPORCAO_MINIMA_PARADO = 0.75  # fração das leituras que deve ficar perto da mediana


class ErroCalibracao(Exception):
    """Medição que não serve para calibrar (a mensagem é mostrada ao usuário)."""


def ruido_robusto(valores):
    """Desvio padrão estimado pela mediana dos desvios absolutos (MAD).

    Diferente do desvio padrão comum, não é estragado por uma ou duas leituras
    absurdas do sensor (eco perdido, mão passando na frente etc.)."""
    if len(valores) < 2:
        return 0.0
    mediana = statistics.median(valores)
    mad = statistics.median(abs(v - mediana) for v in valores)
    return 1.4826 * mad


def resumir_medicao(leituras, nome="medição"):
    """Resume as leituras brutas de uma etapa da calibração.

    Retorna dict com mediana, ruído, total e válidas. Lança ErroCalibracao se a
    medição não for confiável (poucas leituras válidas ou pessoa se mexendo)."""
    validas = [v for v in leituras if leitura_valida(v)]
    if not leituras:
        raise ErroCalibracao("Nenhuma leitura chegou do sensor. Confira a conexão.")
    if len(validas) < 5 or len(validas) / len(leituras) < PROPORCAO_MINIMA_VALIDAS:
        raise ErroCalibracao(
            f"Na {nome}, o sensor perdeu muitas leituras ({len(validas)} de {len(leituras)} "
            "válidas). Aponte o sensor direto para as costas/rosto e evite tecidos muito "
            "fofos ou superfícies inclinadas.")
    ruido = ruido_robusto(validas)
    mediana = statistics.median(validas)
    # O MAD ignora uma "minoria" de leituras diferentes; por isso conferimos também
    # se a grande maioria ficou perto da mediana (pessoa parada de verdade).
    tolerancia = max(2.0, 3 * ruido)
    perto = sum(abs(v - mediana) <= tolerancia for v in validas) / len(validas)
    if ruido > RUIDO_MAXIMO_CM or perto < PROPORCAO_MINIMA_PARADO:
        raise ErroCalibracao(
            f"Na {nome}, a distância variou demais (só {perto:.0%} das leituras ficaram "
            f"perto de {mediana:.1f} cm). Fique parado durante a contagem e tente de novo.")
    return {"mediana": mediana, "ruido": ruido,
            "total": len(leituras), "validas": len(validas)}


def _arredondar(valor):
    """Arredonda para 0,5 cm (números mais fáceis de ler na tela)."""
    return round(valor * 2) / 2


def calcular_limites(correta, curvada=None, direcao_atual="aumenta"):
    """Calcula direção e limites a partir das medições resumidas.

    `correta` e `curvada` são retornos de resumir_medicao(); `curvada` pode ser
    None (usuário pulou a etapa). Retorna um dict com:
        direcao, limites {ok, atencao, correcao}, base, curvada, amplitude,
        ruido, avisos (lista de textos), detectada (True se a direção foi medida)
    """
    base = correta["mediana"]
    ruido = correta["ruido"]
    avisos = []

    if curvada is not None:
        ruido = max(ruido, curvada["ruido"])
        diferenca = curvada["mediana"] - base
        amplitude = abs(diferenca)
        minimo = max(AMPLITUDE_MINIMA_CM, 4 * ruido)
        if amplitude < minimo:
            raise ErroCalibracao(
                f"As duas posturas deram quase a mesma distância ({base:.1f} cm e "
                f"{curvada['mediana']:.1f} cm). O sensor provavelmente não está apontado "
                "para a parte do corpo que se move ao curvar. Reposicione o sensor e refaça, "
                "ou pule a etapa da postura curvada.")
        direcao = "aumenta" if diferenca > 0 else "diminui"
        detectada = True
    else:
        amplitude = AMPLITUDE_PADRAO_CM
        direcao = direcao_atual
        detectada = False
        avisos.append(f"Sem a postura curvada, usamos uma margem padrão de {AMPLITUDE_PADRAO_CM:g} cm.")

    # Desvio (em cm) de cada limite em relação à postura correta
    desvio_ok = max(FRACAO_OK * amplitude, 2.5 * ruido, 1.0)
    desvio_atencao = max(FRACAO_ATENCAO * amplitude, desvio_ok + ESPACO_MINIMO_CM)
    desvio_correcao = max(FRACAO_CORRECAO * amplitude, desvio_atencao + ESPACO_MINIMO_CM)

    sinal = 1 if direcao == "aumenta" else -1
    limites = {}
    for estado, desvio in ((OK, desvio_ok), (ATENCAO, desvio_atencao), (CORRECAO, desvio_correcao)):
        valor = _arredondar(base + sinal * desvio)
        limites[estado] = min(max(valor, DISTANCIA_MINIMA), DISTANCIA_MAXIMA)

    cfg_teste = {e: {"limite_cm": v, "tempo_min": 0} for e, v in limites.items()}
    if len(set(limites.values())) < 3 or validar_limites(cfg_teste, direcao):
        raise ErroCalibracao(
            "A postura correta ficou perto demais do limite de medição do sensor "
            f"({base:.1f} cm). Afaste um pouco o sensor e refaça.")

    if base < 5:
        avisos.append("Você ficou muito perto do sensor (menos de 5 cm); as leituras "
                      "do HC-SR04 ficam menos precisas tão perto.")
    elif base > 120:
        avisos.append("Você ficou longe do sensor (mais de 1,2 m); o eco pode bater em "
                      "outros objetos. Se possível, aproxime o sensor.")
    if ruido > 0.8:
        avisos.append(f"O sinal está um pouco instável (±{ruido:.1f} cm). A calibração vale, "
                      "mas um apoio firme para o sensor deixa tudo mais preciso.")

    return {
        "direcao": direcao,
        "limites": limites,
        "base": base,
        "curvada": curvada["mediana"] if curvada else None,
        "amplitude": amplitude,
        "ruido": ruido,
        "avisos": avisos,
        "detectada": detectada,
    }
