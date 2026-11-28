"""
serial_handler.py — Comunicação com o Arduino pela porta serial.

Protocolo (texto, uma mensagem por linha terminada em '\\n'):
    Arduino -> PC:  "DIST:23.4"          distância medida pelo HC-SR04, a cada ~200 ms
    PC -> Arduino:  "LED:r,g,b"          cor do LED RGB (0 a 255 cada)
                    "BUZZ:d1,d2,d3..."   sequência em ms: ligado, desligado, ligado...

A leitura e a escrita rodam em threads separadas para a interface nunca travar.
A interface recebe tudo pela fila `eventos`, que ela consulta periodicamente:
    ("dist", valor)   nova distância recebida
    ("tx", comando)   comando efetivamente enviado ao Arduino
    ("rx", texto)     outra linha recebida (mensagens de debug do Arduino, etc.)
    ("erro", texto)   conexão perdida (cabo desconectado, por exemplo)

Também há um modo "Simulador", que imita um Arduino para testar o software
sem o hardware conectado.
"""

import queue
import random
import threading
import time

import serial
import serial.tools.list_ports

PORTA_SIMULADOR = "Simulador"

# Ao abrir a porta serial, o Arduino reinicia (sinal DTR) e leva ~2 s para voltar.
# Comandos enviados nesse intervalo se perderiam, então a escrita espera até o
# Arduino mandar a primeira leitura ou até esse tempo passar.
TEMPO_REINICIO_ARDUINO = 2.0


# Palavras que aparecem na descrição das portas USB usadas por Arduinos
# (originais e clones com chip CH340/CP210x/FTDI)
PALAVRAS_ARDUINO = ("arduino", "ch340", "ch341", "wch", "cp210", "ftdi", "usb")


def _parece_arduino(porta):
    texto = f"{porta.description} {porta.manufacturer or ''}".lower()
    return any(palavra in texto for palavra in PALAVRAS_ARDUINO)


def listar_portas():
    """Retorna as portas seriais disponíveis (ex: ['COM3', 'COM1']).

    As que parecem ser um Arduino (USB) vêm primeiro. Assim a porta COM1, que
    muitos PCs têm na placa-mãe e que NÃO é o Arduino, não é escolhida por engano.
    """
    portas = sorted(serial.tools.list_ports.comports(),
                    key=lambda p: (not _parece_arduino(p), p.device))
    return [porta.device for porta in portas]


def interpretar_linha(texto):
    """Extrai a distância de uma linha 'DIST:23.4'. Retorna float ou None."""
    if not texto.startswith("DIST:"):
        return None
    try:
        return float(texto[5:])
    except ValueError:
        return None


class SimuladorSerial:
    """Imita um Arduino com sensor ultrassônico.

    Tem a mesma "cara" de um objeto serial.Serial (readline, write, close), então o
    resto do programa não precisa saber se está falando com o hardware real.
    A distância é controlada pelo slider que aparece na aba Status.
    """

    def __init__(self):
        self.distancia_alvo = 10.0
        self._ultimo_envio = time.monotonic()
        self.is_open = True

    def readline(self):
        # Espera completar ~200 ms desde a última leitura, como o Arduino real
        espera = 0.2 - (time.monotonic() - self._ultimo_envio)
        if espera > 0:
            time.sleep(espera)
        self._ultimo_envio = time.monotonic()
        if random.random() < 0.02:
            valor = 0.0  # de vez em quando o sensor real devolve leitura inválida
        else:
            valor = max(2.0, self.distancia_alvo + random.gauss(0, 0.4))  # ruído
        return f"DIST:{valor:.1f}\n".encode("ascii")

    def write(self, dados):
        return len(dados)

    def flush(self):
        pass

    def close(self):
        self.is_open = False


class GerenciadorSerial:
    """Abre/fecha a conexão e cuida das threads de leitura e escrita."""

    def __init__(self):
        self.eventos = queue.Queue()  # lida pela interface
        self.nome_porta = None
        self._porta = None
        self._saida = None    # fila de comandos a enviar (uma por conexão)
        self._parar = None    # sinaliza para as threads encerrarem
        self._threads = []

    # ------------------------------------------------------------------ estado
    @property
    def conectado(self):
        return self._porta is not None

    @property
    def simulador(self):
        """Retorna o objeto simulador se estiver em modo simulado, senão None."""
        return self._porta if isinstance(self._porta, SimuladorSerial) else None

    # ------------------------------------------------------------- conexão
    def conectar(self, porta, baud=9600):
        """Abre a porta. Lança serial.SerialException se não conseguir."""
        self.desconectar()
        pronto = threading.Event()
        if porta == PORTA_SIMULADOR:
            dispositivo = SimuladorSerial()
            pronto.set()  # o simulador não precisa esperar reinício
        else:
            dispositivo = serial.Serial(porta, baudrate=baud, timeout=0.3, write_timeout=1)

        # Objetos novos a cada conexão, para threads antigas nunca interferirem
        self._porta = dispositivo
        self._saida = queue.Queue()
        self._parar = threading.Event()
        self.nome_porta = porta
        self._threads = [
            threading.Thread(target=self._ler, args=(dispositivo, self._parar, pronto),
                             daemon=True, name="aprumo-leitura"),
            threading.Thread(target=self._escrever,
                             args=(dispositivo, self._parar, self._saida, pronto),
                             daemon=True, name="aprumo-escrita"),
        ]
        for thread in self._threads:
            thread.start()

    def desconectar(self):
        """Encerra as threads e fecha a porta (pode ser chamada mesmo sem conexão)."""
        if self._porta is None:
            return
        self._parar.set()
        self._saida.put(None)  # acorda a thread de escrita
        for thread in self._threads:
            thread.join(timeout=1.0)
        try:
            self._porta.close()
        except (serial.SerialException, OSError):
            pass
        self._porta = None
        self._threads = []
        self.nome_porta = None

    # --------------------------------------------------------------- envio
    def enviar(self, comando):
        """Coloca um comando na fila de envio. Retorna False se não houver conexão."""
        if not self.conectado:
            return False
        self._saida.put(comando)
        return True

    def enviar_led(self, r, g, b):
        return self.enviar(f"LED:{int(r)},{int(g)},{int(b)}")

    def enviar_buzzer(self, intervalos):
        """Envia uma sequência de ms (ligado, desligado, ligado...) para o buzzer."""
        if not intervalos:
            return False
        return self.enviar("BUZZ:" + ",".join(str(int(round(v))) for v in intervalos))

    # -------------------------------------------------------------- threads
    def _ler(self, porta, parar, pronto):
        """Thread de leitura: lê linhas e coloca as distâncias na fila de eventos."""
        pendente = b""  # pedaço de linha que chegou sem o '\n' (timeout no meio dela)
        while not parar.is_set():
            try:
                pedaco = porta.readline()
            except (serial.SerialException, OSError, TypeError, AttributeError) as erro:
                if not parar.is_set():
                    self.eventos.put(("erro", f"Conexão perdida: {erro}"))
                return
            if not pedaco:
                continue  # timeout sem dados
            # Se o tempo acabar no meio de uma linha, o readline devolve só o começo
            # (ex: "DIST:2" de "DIST:23.4"). Guardamos e esperamos o resto.
            pendente += pedaco
            if not pendente.endswith(b"\n"):
                if len(pendente) > 256:
                    pendente = b""  # lixo sem fim de linha: descarta
                continue
            linha, pendente = pendente, b""
            texto = linha.decode("ascii", errors="ignore").strip()
            if not texto:
                continue
            valor = interpretar_linha(texto)
            if valor is not None:
                pronto.set()  # o Arduino já está respondendo
                self.eventos.put(("dist", valor))
            else:
                self.eventos.put(("rx", texto))

    def _escrever(self, porta, parar, saida, pronto):
        """Thread de escrita: envia os comandos da fila, um por linha."""
        pronto.wait(TEMPO_REINICIO_ARDUINO)
        while not parar.is_set():
            comando = saida.get()
            if comando is None or parar.is_set():
                return
            try:
                porta.write((comando + "\n").encode("ascii"))
                porta.flush()
            except (serial.SerialException, OSError) as erro:
                if not parar.is_set():
                    self.eventos.put(("erro", f"Falha ao enviar comando: {erro}"))
                return
            self.eventos.put(("tx", comando))
