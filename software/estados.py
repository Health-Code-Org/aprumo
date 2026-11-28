"""
estados.py — Lógica dos estados de postura (o "cérebro" do Aprumo).

O Arduino só mede a distância; quem decide se a postura está boa ou ruim é este
módulo. São três estados:

    Postura OK  (verde)    a distância está dentro do limite bom
    Atenção     (âmbar)    a distância passou do limite de atenção
    Correção    (vermelho) a distância passou do limite de correção

Cada estado tem um LIMITE (cm) e um TEMPO (min). O estado só é ativado depois que
a condição dele se mantém, sem interrupção, pelo tempo configurado. Isso evita que
um movimento rápido (pegar algo na mesa, por exemplo) dispare um alerta.

Exemplo com direção "aumenta" (sensor no encosto da cadeira):
    OK:       distância <= 12 cm por 0,1 min
    Atenção:  distância >  15 cm por 0,5 min
    Correção: distância >  20 cm por 1,0 min
Entre 12 e 15 cm nada muda (zona de tolerância), o que evita o estado ficar
"piscando" quando a pessoa está bem no limite.

Se mais de um estado estiver com a condição cumprida, vale a prioridade:
Correção > Atenção > OK.

Existe ainda um quarto estado, AUSENTE, que não depende de limites de postura:
quando a pessoa levanta, o sensor passa a medir algo bem mais longe (a parede, a
mesa) ou fica sem eco. Se isso durar o tempo configurado, o estado vira Ausente,
os alertas param e esse tempo não conta como postura ruim. Quando a pessoa volta
(presença por 3 s), o estado recomeça em Postura OK, como ao conectar.
"""

import statistics
import time
from collections import deque

from tema import AMBAR, CINZA_CLARO, VERDE_APRUMO, VERMELHO

OK = "ok"
ATENCAO = "atencao"
CORRECAO = "correcao"
AUSENTE = "ausente"

# Nome e cor de cada estado de postura (usados na interface, no LED e no histórico)
ESTADOS = {
    OK:       {"nome": "Postura OK", "cor": VERDE_APRUMO},
    ATENCAO:  {"nome": "Atenção",    "cor": AMBAR},
    CORRECAO: {"nome": "Correção",   "cor": VERMELHO},
}
# O estado Ausente fica fora de ESTADOS porque não tem limite nem tempo próprios
# na tabela de configuração, e não entra nas somas de "tempo monitorado".
INFO_AUSENTE = {"nome": "Ausente", "cor": CINZA_CLARO}

PRIORIDADE = (CORRECAO, ATENCAO, OK)

# Faixa de medição confiável do HC-SR04. Fora dela a leitura é descartada
# (o sensor devolve 0 quando não recebe o eco).
DISTANCIA_MINIMA = 2.0
DISTANCIA_MAXIMA = 400.0

AUSENCIA_PADRAO = {"ativa": True, "tempo_min": 0.2, "margem_cm": 25.0}
TEMPO_RETORNO_S = 3.0      # presença contínua por esse tempo = a pessoa voltou
# Abaixo de ~2 cm o HC-SR04 também fica sem eco. Se a última distância boa era
# menor que isto, a pessoa está encostada no sensor, não ausente.
DISTANCIA_ENCOSTADO = 6.0

_CONTINUAR = object()  # sinal interno: seguir para a lógica normal de postura


def leitura_valida(distancia):
    return DISTANCIA_MINIMA <= distancia <= DISTANCIA_MAXIMA


def info_estado(estado):
    """Nome e cor de qualquer estado, inclusive Ausente."""
    if estado == AUSENTE:
        return INFO_AUSENTE
    return ESTADOS.get(estado, {"nome": str(estado), "cor": CINZA_CLARO})


def validar_limites(cfg_estados, direcao):
    """Confere se os limites fazem sentido. Retorna uma mensagem de erro ou None."""
    for estado, info in ESTADOS.items():
        limite = cfg_estados[estado]["limite_cm"]
        tempo = cfg_estados[estado]["tempo_min"]
        if not DISTANCIA_MINIMA <= limite <= DISTANCIA_MAXIMA:
            return f"O limite de \"{info['nome']}\" deve estar entre 2 e 400 cm."
        if tempo < 0 or tempo > 120:
            return f"O tempo de \"{info['nome']}\" deve estar entre 0 e 120 minutos."

    ok = cfg_estados[OK]["limite_cm"]
    atencao = cfg_estados[ATENCAO]["limite_cm"]
    correcao = cfg_estados[CORRECAO]["limite_cm"]
    if direcao == "aumenta" and not ok <= atencao <= correcao:
        return "Com a distância aumentando ao piorar, use: OK ≤ Atenção ≤ Correção."
    if direcao == "diminui" and not ok >= atencao >= correcao:
        return "Com a distância diminuindo ao piorar, use: OK ≥ Atenção ≥ Correção."
    return None


def validar_ausencia(cfg_ausencia):
    """Confere o tempo da detecção de ausência. Retorna uma mensagem de erro ou None.
    O mínimo de 0,05 min (3 s) evita que leituras sem eco isoladas virem Ausente."""
    if not 0.05 <= cfg_ausencia["tempo_min"] <= 120:
        return "O tempo de \"Ausente\" deve estar entre 0,05 e 120 minutos."
    return None


class MonitorPostura:
    """Recebe as distâncias e decide em qual estado a postura está."""

    def __init__(self, cfg_estados, direcao, cfg_ausencia=None, janela_filtro=5):
        # Mediana das últimas leituras: remove "picos" de ruído do sensor
        self._leituras = deque(maxlen=janela_filtro)
        self.configurar(cfg_estados, direcao, cfg_ausencia)
        self.reiniciar()

    def configurar(self, cfg_estados, direcao, cfg_ausencia=None):
        """Atualiza limites e tempos (chamado quando o usuário salva as configurações)."""
        self.limites = {e: float(cfg_estados[e]["limite_cm"]) for e in ESTADOS}
        self.tempos_s = {e: float(cfg_estados[e]["tempo_min"]) * 60 for e in ESTADOS}
        self.direcao = direcao
        ausencia = dict(AUSENCIA_PADRAO, **(cfg_ausencia or {}))
        self.ausencia_ativa = bool(ausencia["ativa"])
        self.tempo_ausencia_s = float(ausencia["tempo_min"]) * 60
        self.margem_ausencia = float(ausencia["margem_cm"])
        if not self.ausencia_ativa and self.estado_atual_ausente():
            # Detecção desligada com a pessoa ausente: recomeça normalmente
            self.estado = OK
            self.inicio_estado = time.time()

    @property
    def limite_ausencia(self):
        """Distância a partir da qual consideramos que não há ninguém na frente
        do sensor. Nos dois sentidos, sair da cadeira deixa a distância MAIOR que
        qualquer postura: o maior limite dos estados mais uma margem de folga."""
        return max(self.limites.values()) + self.margem_ausencia

    def estado_atual_ausente(self):
        return getattr(self, "estado", None) == AUSENTE

    def reiniciar(self, agora=None):
        """Volta ao estado inicial (usado ao conectar)."""
        self.estado = OK
        self.inicio_estado = agora if agora is not None else time.time()
        # Momento em que a condição de cada estado começou a valer (None = não vale)
        self._desde = dict.fromkeys(ESTADOS)
        self._leituras.clear()
        self.distancia = None
        self._ausente_desde = None   # início das leituras "sem ninguém"
        self._presente_desde = None  # início da presença (para sair de Ausente)

    def limpar_temporizadores(self):
        """Esquece as leituras e os tempos acumulados, mas mantém o estado atual.
        Usado depois da calibração: as leituras feitas durante ela (inclusive a
        postura curvada de propósito) não devem contar para disparar alertas."""
        self._desde = dict.fromkeys(ESTADOS)
        self._leituras.clear()
        self._ausente_desde = None
        self._presente_desde = None

    def condicao_atendida(self, estado, distancia):
        """Diz se a distância cumpre a condição do estado (sem considerar o tempo)."""
        limite = self.limites[estado]
        piora_aumentando = self.direcao == "aumenta"
        if estado == OK:
            return distancia <= limite if piora_aumentando else distancia >= limite
        return distancia > limite if piora_aumentando else distancia < limite

    def processar(self, distancia_bruta, agora=None):
        """Processa uma nova leitura do sensor.

        Retorna o novo estado se houve mudança, ou None se continuou igual.
        """
        if agora is None:
            agora = time.time()
        valida = leitura_valida(distancia_bruta)
        if valida:
            self._leituras.append(distancia_bruta)
            self.distancia = statistics.median(self._leituras)

        if self.ausencia_ativa:
            resultado = self._acompanhar_presenca(valida, agora)
            if resultado is not _CONTINUAR:
                return resultado
        if not valida:
            return None

        # 1) Atualiza há quanto tempo a condição de cada estado está valendo
        for estado in ESTADOS:
            if self.condicao_atendida(estado, self.distancia):
                if self._desde[estado] is None:
                    self._desde[estado] = agora
            else:
                self._desde[estado] = None

        # 2) O estado de maior prioridade que já cumpriu o tempo vence
        for estado in PRIORIDADE:
            desde = self._desde[estado]
            if desde is not None and agora - desde >= self.tempos_s[estado]:
                if estado != self.estado:
                    self.estado = estado
                    self.inicio_estado = agora
                    return estado
                return None
        return None  # nenhuma condição cumprida: mantém o estado atual

    def _sinal_de_ausencia(self, valida):
        """A leitura indica que não há ninguém na frente do sensor?"""
        if valida:
            return self.distancia > self.limite_ausencia
        # Sem eco: conta como ausência, exceto se a pessoa estava colada no sensor
        return self.distancia is None or self.distancia >= DISTANCIA_ENCOSTADO

    def _acompanhar_presenca(self, valida, agora):
        """Detecta quando a pessoa sai e quando volta. Retorna o novo estado, None
        (nada a fazer com esta leitura) ou _CONTINUAR (seguir a lógica de postura)."""
        if self._sinal_de_ausencia(valida):
            self._presente_desde = None
            if self._ausente_desde is None:
                self._ausente_desde = agora
            # Os cronômetros de postura não avançam com leituras "sem ninguém".
            # Também não são zerados aqui: uma leitura sem eco isolada (comum no
            # HC-SR04) não pode atrapalhar um alerta que já está contando.
            if self.estado != AUSENTE and agora - self._ausente_desde >= self.tempo_ausencia_s:
                self._desde = dict.fromkeys(ESTADOS)
                self.estado = AUSENTE
                self.inicio_estado = agora
                return AUSENTE
            return None

        self._ausente_desde = None
        if self.estado == AUSENTE:
            if not valida:
                return None
            if self._presente_desde is None:
                self._presente_desde = agora
            if agora - self._presente_desde >= TEMPO_RETORNO_S:
                # Voltou: recomeça em Postura OK com os cronômetros zerados,
                # igual a quando o Arduino é conectado
                self._presente_desde = None
                self._desde = dict.fromkeys(ESTADOS)
                self.estado = OK
                self.inicio_estado = agora
                return OK
            return None
        return _CONTINUAR

    def proxima_transicao(self, agora=None):
        """Informa a mudança de estado que está "a caminho", para a interface mostrar
        uma barra de progresso. Retorna (estado, segundos_decorridos,
        segundos_necessarios) ou None se nada estiver pendente."""
        if agora is None:
            agora = time.time()
        if self.ausencia_ativa:
            if self.estado == AUSENTE:
                if self._presente_desde is not None:
                    return (OK, agora - self._presente_desde, TEMPO_RETORNO_S)
                return None
            # Só mostra depois de 1 s, para uma leitura sem eco isolada não piscar
            if self._ausente_desde is not None and agora - self._ausente_desde >= 1:
                return (AUSENTE, agora - self._ausente_desde, self.tempo_ausencia_s)
        melhor = None
        for estado in PRIORIDADE:
            desde = self._desde[estado]
            if estado == self.estado or desde is None:
                continue
            decorrido = agora - desde
            necessario = self.tempos_s[estado]
            if decorrido < necessario:
                restante = necessario - decorrido
                if melhor is None or restante < melhor[3]:
                    melhor = (estado, decorrido, necessario, restante)
        return melhor[:3] if melhor else None
