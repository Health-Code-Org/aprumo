"""
aba_status.py — Aba "Status": acompanhamento em tempo real.

Mostra o estado atual (com a cor do estado), a distância medida, quanto falta para
a próxima mudança de estado, um gráfico dos últimos 60 segundos e o registro da
comunicação serial.
"""

import time
from collections import deque

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import tema
from estados import AUSENTE, ESTADOS, info_estado
from utils import formatar_cronometro

JANELA_GRAFICO_S = 60      # segundos exibidos no gráfico
TEMPO_SEM_SINAL_S = 3      # sem leitura válida por esse tempo = "sem sinal"
MAX_LINHAS_LOG = 300
ALTURA_COMPACTA = 740      # janelas mais baixas que isso usam o layout compacto

# Tamanhos dos elementos: normal x compacto (telas pequenas ou zoom do Windows)
TAMANHOS = {
    False: {"selo": 112, "fonte_estado": 30, "fonte_dist": 60, "log": 110, "espaco": 18},
    True:  {"selo": 80,  "fonte_estado": 24, "fonte_dist": 42, "log": 56,  "espaco": 8},
}


def _titulo(master, texto):
    """Rótulo pequeno em caixa alta usado como título das seções."""
    return ctk.CTkLabel(master, text=texto.upper(), text_color=tema.TEXTO_SUAVE,
                        font=tema.fonte(11, "bold"), anchor="w")


class AbaStatus(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.pontos = deque()  # (instante, distância) para o gráfico
        self.compacto = getattr(app, "altura_janela", 780) < ALTURA_COMPACTA
        self.tam = TAMANHOS[self.compacto]

        self.grid_columnconfigure(0, weight=2, minsize=400)
        self.grid_columnconfigure(1, weight=3)
        self.grid_rowconfigure(0, weight=1)

        self._criar_cartao_estado()
        self._criar_cartao_grafico()
        self._criar_cartao_log()
        self.ao_desconectar()

    # =================================================================
    # Construção da interface
    # =================================================================
    def _criar_cartao_estado(self):
        cartao = ctk.CTkFrame(self, corner_radius=16)
        cartao.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(4, 8))
        cartao.grid_columnconfigure(0, weight=1)

        tam = self.tam
        esp = tam["espaco"]
        _titulo(cartao, "Estado atual").grid(row=0, column=0, sticky="w", padx=20, pady=(esp + 2, 6))

        # "Selo" colorido com o nome do estado
        self.selo = ctk.CTkFrame(cartao, corner_radius=14, height=tam["selo"])
        self.selo.grid(row=1, column=0, sticky="ew", padx=20)
        self.selo.grid_propagate(False)
        self.selo.grid_columnconfigure(0, weight=1)
        self.selo.grid_rowconfigure((0, 1), weight=1)
        self.lbl_estado = ctk.CTkLabel(self.selo, text="", font=tema.fonte(tam["fonte_estado"], "bold"))
        self.lbl_estado.grid(row=0, column=0, sticky="s")
        self.lbl_tempo_estado = ctk.CTkLabel(self.selo, text="", font=tema.fonte(14))
        self.lbl_tempo_estado.grid(row=1, column=0, sticky="n", pady=(0, 6 if self.compacto else 10))

        # Distância
        _titulo(cartao, "Distância medida").grid(row=2, column=0, sticky="w", padx=20, pady=(esp + 2, 0))
        linha = ctk.CTkFrame(cartao, fg_color="transparent")
        linha.grid(row=3, column=0, sticky="w", padx=20)
        self.lbl_distancia = ctk.CTkLabel(linha, text="--.-", font=tema.fonte(tam["fonte_dist"], "bold"))
        self.lbl_distancia.pack(side="left")
        ctk.CTkLabel(linha, text=" cm", text_color=tema.TEXTO_SUAVE,
                     font=tema.fonte(22)).pack(side="left", pady=(tam["fonte_dist"] // 3, 0))
        self.lbl_sinal = ctk.CTkLabel(cartao, text="", text_color=tema.TEXTO_SUAVE, anchor="w")
        self.lbl_sinal.grid(row=4, column=0, sticky="w", padx=20)

        # Próxima mudança de estado
        _titulo(cartao, "Próxima mudança").grid(row=5, column=0, sticky="w", padx=20, pady=(esp, 2))
        self.lbl_transicao = ctk.CTkLabel(cartao, text="", anchor="w", font=tema.fonte(14))
        self.lbl_transicao.grid(row=6, column=0, sticky="w", padx=20)
        self.barra = ctk.CTkProgressBar(cartao, height=10, corner_radius=5)
        self.barra.grid(row=7, column=0, sticky="ew", padx=20, pady=(6, 0))

        # LED virtual: espelha o último comando LED enviado ao Arduino
        linha_led = ctk.CTkFrame(cartao, fg_color="transparent")
        linha_led.grid(row=8, column=0, sticky="w", padx=20, pady=(esp, 12))
        self.led_virtual = ctk.CTkFrame(linha_led, width=18, height=18, corner_radius=9,
                                        border_width=1, border_color=tema.BORDA)
        self.led_virtual.pack(side="left")
        ctk.CTkLabel(linha_led, text="  LED do Arduino (último comando enviado)",
                     text_color=tema.TEXTO_SUAVE).pack(side="left")

    def _criar_cartao_grafico(self):
        cartao = ctk.CTkFrame(self, corner_radius=16)
        cartao.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=(4, 8))
        cartao.grid_columnconfigure(0, weight=1)
        cartao.grid_rowconfigure(1, weight=1)
        _titulo(cartao, f"Distância em tempo real · últimos {JANELA_GRAFICO_S} s").grid(
            row=0, column=0, sticky="w", padx=20, pady=(18, 0))

        self.figura = Figure(figsize=(6, 4), dpi=100, facecolor=tema.SUPERFICIE)
        self.eixo = self.figura.add_subplot(111)
        self.figura.subplots_adjust(left=0.09, right=0.80, top=0.95,
                                    bottom=0.17 if self.compacto else 0.12)
        tema.estilizar_eixo(self.eixo)
        self.eixo.set_xlim(-JANELA_GRAFICO_S, 0)
        self.eixo.set_xlabel("segundos atrás")
        self.eixo.set_ylabel("cm")
        self.linha_dist, = self.eixo.plot([], [], color=tema.VERDE_APRUMO, linewidth=2,
                                          solid_capstyle="round")

        # Linhas tracejadas com o limite de cada estado
        self.linhas_limite = {}
        self.textos_limite = {}
        for estado, info in ESTADOS.items():
            self.linhas_limite[estado] = self.eixo.axhline(
                0, color=info["cor"], linestyle="--", linewidth=1.2, alpha=0.9)
            # Rótulo à direita do gráfico: x em fração do eixo, y em cm
            self.textos_limite[estado] = self.eixo.text(
                1.01, 0, "", transform=self.eixo.get_yaxis_transform(), va="center",
                fontsize=9, color=tema.TEXTO_SUAVE, clip_on=False)

        self.canvas = FigureCanvasTkAgg(self.figura, master=cartao)
        widget = self.canvas.get_tk_widget()
        widget.configure(bg=tema.SUPERFICIE, highlightthickness=0)
        widget.grid(row=1, column=0, sticky="nsew", padx=12, pady=(4, 12))
        self.atualizar_limites()

        # Controle do simulador (só aparece no modo Simulador)
        self.quadro_simulador = ctk.CTkFrame(cartao, corner_radius=12)
        self.quadro_simulador.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 16))
        self.quadro_simulador.grid_columnconfigure(1, weight=1)
        self.lbl_simulador = ctk.CTkLabel(self.quadro_simulador, text="", width=230, anchor="w",
                                          font=tema.fonte(12, "bold"))
        self.lbl_simulador.grid(row=0, column=0, sticky="w", padx=14, pady=10)
        # Vai até 80 cm para dar para simular a pessoa levantando (estado Ausente)
        self.slider_simulador = ctk.CTkSlider(self.quadro_simulador, from_=3, to=80,
                                              command=self._mover_simulador)
        self.slider_simulador.grid(row=0, column=1, sticky="ew", padx=(0, 14))

    def _criar_cartao_log(self):
        cartao = ctk.CTkFrame(self, corner_radius=16)
        cartao.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 4))
        cartao.grid_columnconfigure(0, weight=1)
        _titulo(cartao, "Comunicação serial").grid(row=0, column=0, sticky="w", padx=20, pady=(12, 4))
        self.log = ctk.CTkTextbox(cartao, height=self.tam["log"], corner_radius=10, border_width=1,
                                  font=ctk.CTkFont(family="Consolas", size=12))
        self.log.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 14))
        self.log.configure(state="disabled")

    # =================================================================
    # Chamadas feitas pela janela principal
    # =================================================================
    def ao_conectar(self):
        self.pontos.clear()
        simulador = self.app.serial.simulador
        if simulador:
            self.slider_simulador.set(simulador.distancia_alvo)
            self._mover_simulador(simulador.distancia_alvo)
            self.quadro_simulador.grid()
        else:
            self.quadro_simulador.grid_remove()
        self.atualizar_estado()

    def ao_desconectar(self):
        self.quadro_simulador.grid_remove()
        self.atualizar_led_virtual("0,0,0")
        self.lbl_distancia.configure(text="--.-")
        self.atualizar_estado()

    def atualizar_estado(self):
        """Atualiza o selo colorido com o estado atual."""
        if not self.app.serial.conectado:
            nome, cor, cor_texto = "Desconectado", tema.CINZA, "#FFFFFF"
        elif self.app.assistente is not None:
            nome, cor, cor_texto = "Calibrando…", tema.AZUL_VIBRANTE, "#FFFFFF"
        elif not self.app.monitorando:
            nome, cor, cor_texto = "Aguardando sensor…", tema.CINZA, "#FFFFFF"
        else:
            info = info_estado(self.app.monitor.estado)
            # Texto escuro sobre as cores de estado para manter o contraste
            nome, cor, cor_texto = info["nome"], info["cor"], tema.FUNDO
        self.selo.configure(fg_color=cor)
        self.lbl_estado.configure(text=nome, text_color=cor_texto)
        self.lbl_tempo_estado.configure(text_color=cor_texto)
        if self.app.monitorando:
            self.linha_dist.set_color(info_estado(self.app.monitor.estado)["cor"])

    def atualizar_limites(self):
        """Reposiciona as linhas de limite do gráfico após mudar a configuração."""
        sinal_ruim = ">" if self.app.configuracao["direcao"] == "aumenta" else "<"
        sinal_ok = "≤" if sinal_ruim == ">" else "≥"
        for estado, info in ESTADOS.items():
            limite = self.app.configuracao["estados"][estado]["limite_cm"]
            self.linhas_limite[estado].set_ydata([limite, limite])
            sinal = sinal_ok if estado == "ok" else sinal_ruim
            texto = self.textos_limite[estado]
            nome_curto = "OK" if estado == "ok" else info["nome"]
            texto.set_text(f"{nome_curto} {sinal} {limite:g} cm")
            texto.set_position((1.01, limite))
        self._redesenhar_grafico(time.time())

    def nova_leitura(self, distancia, agora):
        self.pontos.append((agora, distancia))
        while self.pontos and agora - self.pontos[0][0] > JANELA_GRAFICO_S:
            self.pontos.popleft()
        self.lbl_distancia.configure(text=f"{distancia:.1f}")

    def atualizar_led_virtual(self, rgb_texto):
        try:
            r, g, b = (max(0, min(255, int(v))) for v in rgb_texto.split(","))
        except ValueError:
            return
        apagado = (r, g, b) == (0, 0, 0)
        self.led_virtual.configure(fg_color=tema.SUPERFICIE_ALTA if apagado
                                   else f"#{r:02x}{g:02x}{b:02x}")

    def registrar_log(self, texto):
        self.log.configure(state="normal")
        self.log.insert("end", f"[{time.strftime('%H:%M:%S')}] {texto}\n")
        linhas = int(self.log.index("end-1c").split(".")[0])
        if linhas > MAX_LINHAS_LOG:
            self.log.delete("1.0", f"{linhas - MAX_LINHAS_LOG}.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    def atualizar_periodico(self, agora):
        """Chamado a cada 250 ms: cronômetro, barra de progresso, sinal e gráfico."""
        app = self.app
        if app.monitorando:
            decorrido = agora - app.monitor.inicio_estado
            self.lbl_tempo_estado.configure(text=f"há {formatar_cronometro(decorrido)}")
        else:
            self.lbl_tempo_estado.configure(text="conecte o Arduino ou use o Simulador"
                                            if not app.serial.conectado else "")

        # Indicação de sinal do sensor
        if not app.serial.conectado:
            self.lbl_sinal.configure(text="Sem conexão", text_color=tema.TEXTO_SUAVE)
        elif app.monitorando and app.monitor.estado == AUSENTE and app.assistente is None:
            self.lbl_sinal.configure(text="Ninguém na frente do sensor · alertas pausados",
                                     text_color=tema.TEXTO_SUAVE)
        elif app.ultima_leitura is None or agora - app.ultima_leitura > TEMPO_SEM_SINAL_S:
            self.lbl_sinal.configure(text="⚠ Sem leituras válidas do sensor", text_color=tema.AMBAR)
        else:
            self.lbl_sinal.configure(
                text=f"{app.total_leituras} leituras · última há "
                     f"{agora - app.ultima_leitura:.1f} s", text_color=tema.TEXTO_SUAVE)

        # Barra de progresso até a próxima mudança de estado
        pendente = app.monitor.proxima_transicao(agora) if app.monitorando else None
        if pendente:
            estado, decorrido, necessario = pendente
            restante = max(0, necessario - decorrido)
            self.lbl_transicao.configure(
                text=f"→ {info_estado(estado)['nome']} em {formatar_cronometro(restante + 0.999)}")
            self.barra.configure(progress_color=info_estado(estado)["cor"])
            self.barra.set(decorrido / necessario if necessario else 1)
        else:
            self.lbl_transicao.configure(text="Nenhuma mudança pendente")
            self.barra.set(0)

        if app.serial.conectado:
            self._redesenhar_grafico(agora)

    # =================================================================
    # Internos
    # =================================================================
    def _mover_simulador(self, valor):
        self.lbl_simulador.configure(text=f"Simulador · distância: {valor:.0f} cm")
        if self.app.serial.simulador:
            self.app.serial.simulador.distancia_alvo = float(valor)

    def _redesenhar_grafico(self, agora):
        xs = [t - agora for t, _ in self.pontos]
        ys = [d for _, d in self.pontos]
        self.linha_dist.set_data(xs, ys)
        limites = [cfg["limite_cm"] for cfg in self.app.configuracao["estados"].values()]
        topo = max(ys + limites) * 1.25
        self.eixo.set_ylim(0, max(topo, 10))
        self.canvas.draw_idle()
