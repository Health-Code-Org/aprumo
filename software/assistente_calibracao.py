"""
assistente_calibracao.py — Janela da calibração inteligente, passo a passo.

Passos:
    0. Introdução     confere se o sensor está mandando leituras estáveis
    1. Postura correta  contagem 3-2-1 e medição de 8 s
    2. Postura curvada  contagem 3-2-1 e medição de 6 s (pode ser pulada)
    3. Resultado      mostra a direção detectada, os limites calculados numa régua
                      colorida e um marcador AO VIVO para o usuário testar antes
                      de aplicar

Enquanto a janela está aberta, o monitoramento fica pausado (para o usuário poder
se curvar de propósito sem disparar alertas). Durante cada medição o LED do Arduino
fica azul e, ao terminar, o buzzer dá um bipe curto — assim dá para fazer a
calibração sem olhar para a tela.

Os cálculos ficam em calibracao.py; aqui é só a interface.
"""

import statistics
import time
import tkinter as tk
from collections import deque

import customtkinter as ctk

import tema
from calibracao import ErroCalibracao, calcular_limites, resumir_medicao, ruido_robusto
from estados import ATENCAO, CORRECAO, ESTADOS, OK, leitura_valida
from utils import hex_para_rgb

CONTAGEM_S = 3
DURACAO_S = {"correta": 8, "curvada": 6}
INTERVALO_TICK_MS = 100
SEM_LEITURA_S = 1.5        # sem leitura há mais que isso = "sem sinal"
BIPE_FIM = [120]

PASSOS = ("Postura correta", "Postura curvada", "Resultado")

INSTRUCOES = {
    "correta": (
        "Sente-se com a postura correta",
        "Coluna apoiada e reta, ombros relaxados para trás, tela na altura dos olhos. "
        "Fique como você QUER ficar trabalhando. Quando estiver pronto, clique em "
        "\"Medir\" e fique parado até o bipe."),
    "curvada": (
        "Agora, curve-se como de costume",
        "Relaxe e fique na postura curvada que você costuma ter quando se distrai "
        "(ombros para frente, costas arredondadas). Não precisa exagerar. Clique em "
        "\"Medir\" e fique parado até o bipe."),
}


def _fonte_canvas(tamanho, peso="normal"):
    return (tema.FAMILIA_FONTE or "TkDefaultFont", tamanho, peso)


class AssistenteCalibracao(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Calibração de postura — Aprumo")
        # Altura limitada ao tamanho da tela (notebooks pequenos / zoom do Windows)
        escala = self._get_window_scaling()
        altura = int(min(640, self.winfo_screenheight() / escala - 90))
        self.geometry(f"660x{altura}")
        self.minsize(600, min(520, altura))
        self.transient(app)
        self.protocol("WM_DELETE_WINDOW", self.cancelar)

        self.recentes = deque(maxlen=10)   # últimas leituras válidas (tela ao vivo)
        self.ultima_leitura = None
        self.leituras = []                 # leituras brutas da medição em andamento
        self.medicoes = {}                 # "correta"/"curvada" -> resumo
        self.resultado = None

        self.fase = "intro"                # intro | preparar | contagem | medindo | resultado
        self.etapa = None                  # "correta" | "curvada"
        self.marco = 0.0                   # início da contagem/medição atual
        self._tick_id = None

        self._montar()
        self.mostrar_intro()
        self._tick()
        self.after(150, self._focar)

    # =================================================================
    # Estrutura fixa da janela
    # =================================================================
    def _montar(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        cab = ctk.CTkFrame(self, fg_color="transparent")
        cab.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 4))
        ctk.CTkLabel(cab, text="●", text_color=tema.VERDE_APRUMO,
                     font=tema.fonte(20, "bold")).pack(side="left", padx=(0, 6))
        ctk.CTkLabel(cab, text="Calibração de postura", font=tema.fonte(20, "bold")).pack(side="left")

        # Indicador de passos: três segmentos que acendem conforme o progresso
        trilha = ctk.CTkFrame(self, fg_color="transparent")
        trilha.grid(row=1, column=0, sticky="ew", padx=24, pady=(6, 10))
        self.segmentos = []
        for i, nome in enumerate(PASSOS):
            trilha.grid_columnconfigure(i, weight=1, uniform="passos")
            barra = ctk.CTkFrame(trilha, height=6, corner_radius=3, fg_color=tema.SUPERFICIE_ALTA)
            barra.grid(row=0, column=i, sticky="ew", padx=3)
            rotulo = ctk.CTkLabel(trilha, text=nome, text_color=tema.TEXTO_SUAVE,
                                  font=tema.fonte(11, "bold"))
            rotulo.grid(row=1, column=i, sticky="w", padx=3)
            self.segmentos.append((barra, rotulo))

        # Cartão central: o conteúdo muda a cada passo
        self.cartao = ctk.CTkFrame(self, corner_radius=16)
        self.cartao.grid(row=2, column=0, sticky="nsew", padx=24)
        self.cartao.grid_columnconfigure(0, weight=1)

        self.lbl_titulo = ctk.CTkLabel(self.cartao, text="", font=tema.fonte(18, "bold"),
                                       anchor="w", justify="left")
        self.lbl_titulo.grid(row=0, column=0, sticky="ew", padx=22, pady=(20, 4))
        self.lbl_texto = ctk.CTkLabel(self.cartao, text="", text_color=tema.TEXTO_SUAVE,
                                      anchor="w", justify="left", wraplength=560)
        self.lbl_texto.grid(row=1, column=0, sticky="ew", padx=22)

        # Área "ao vivo": número grande + estabilidade
        self.quadro_vivo = ctk.CTkFrame(self.cartao, fg_color="transparent")
        self.quadro_vivo.grid(row=2, column=0, sticky="ew", padx=22, pady=(14, 0))
        self.quadro_vivo.grid_columnconfigure(1, weight=1)
        self.lbl_grande = ctk.CTkLabel(self.quadro_vivo, text="--.-", font=tema.fonte(54, "bold"),
                                       width=150, anchor="e")
        self.lbl_grande.grid(row=0, column=0, rowspan=2, sticky="w")
        self.lbl_unidade = ctk.CTkLabel(self.quadro_vivo, text="cm", text_color=tema.TEXTO_SUAVE,
                                        font=tema.fonte(18), anchor="w")
        self.lbl_unidade.grid(row=0, column=1, sticky="sw", padx=(8, 0), pady=(18, 0))
        self.lbl_estabilidade = ctk.CTkLabel(self.quadro_vivo, text="", anchor="w",
                                             font=tema.fonte(13, "bold"))
        self.lbl_estabilidade.grid(row=1, column=1, sticky="nw", padx=(8, 0))

        self.barra = ctk.CTkProgressBar(self.cartao, height=10, corner_radius=5,
                                        progress_color=tema.AZUL_VIBRANTE)
        self.barra.grid(row=3, column=0, sticky="ew", padx=22, pady=(12, 0))
        self.barra.set(0)

        # Régua com o resultado (só no último passo)
        self.regua = tk.Canvas(self.cartao, height=150, bg=tema.SUPERFICIE, highlightthickness=0)
        self.regua.grid(row=4, column=0, sticky="ew", padx=22, pady=(12, 0))

        self.lbl_aviso = ctk.CTkLabel(self.cartao, text="", anchor="w", justify="left",
                                      wraplength=560)
        self.lbl_aviso.grid(row=5, column=0, sticky="ew", padx=22, pady=(10, 16))

        # Controle do simulador (para testar sem o Arduino)
        self.quadro_sim = ctk.CTkFrame(self, corner_radius=12)
        self.quadro_sim.grid(row=3, column=0, sticky="ew", padx=24, pady=(10, 0))
        self.quadro_sim.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(self.quadro_sim, text="Simulador · distância", text_color=tema.TEXTO_SUAVE
                     ).grid(row=0, column=0, padx=14, pady=8)
        self.slider_sim = ctk.CTkSlider(self.quadro_sim, from_=3, to=40, command=self._mover_sim)
        self.slider_sim.grid(row=0, column=1, sticky="ew", padx=(0, 14))
        simulador = self.app.serial.simulador
        if simulador:
            self.slider_sim.set(simulador.distancia_alvo)
        else:
            self.quadro_sim.grid_remove()

        # Rodapé com os botões
        rodape = ctk.CTkFrame(self, fg_color="transparent")
        rodape.grid(row=4, column=0, sticky="ew", padx=24, pady=(12, 20))
        rodape.grid_columnconfigure(1, weight=1)
        self.btn_secundario = ctk.CTkButton(rodape, text="", width=150, fg_color="transparent",
                                            border_width=1, border_color=tema.BORDA,
                                            hover_color=tema.SUPERFICIE_ALTA)
        self.btn_secundario.grid(row=0, column=0, sticky="w")
        self.btn_principal = ctk.CTkButton(rodape, text="", width=190, height=36,
                                           font=tema.fonte(14, "bold"))
        self.btn_principal.grid(row=0, column=2, sticky="e")

    def _focar(self):
        try:
            self.lift()
            self.focus_force()
            self.grab_set()  # bloqueia a janela principal enquanto calibra
        except tk.TclError:
            pass

    # =================================================================
    # Ajudantes de layout
    # =================================================================
    def _passo_atual(self, indice, concluidos):
        """Pinta a trilha: concluídos em verde, atual em azul, futuros apagados."""
        for i, (barra, rotulo) in enumerate(self.segmentos):
            if i < concluidos:
                cor, cor_txt = tema.VERDE_APRUMO, tema.TEXTO
            elif i == indice:
                cor, cor_txt = tema.AZUL_VIBRANTE, tema.TEXTO
            else:
                cor, cor_txt = tema.SUPERFICIE_ALTA, tema.TEXTO_SUAVE
            barra.configure(fg_color=cor)
            rotulo.configure(text_color=cor_txt)

    def _botoes(self, principal=None, secundario=None):
        """Configura os botões do rodapé: cada um é (texto, função) ou None."""
        for botao, dados in ((self.btn_principal, principal), (self.btn_secundario, secundario)):
            if dados:
                botao.configure(text=dados[0], command=dados[1], state="normal")
                botao.grid()
            else:
                botao.grid_remove()

    def _avisar(self, texto="", cor=tema.TEXTO_SUAVE):
        self.lbl_aviso.configure(text=texto, text_color=cor)

    def _mostrar_vivo(self, visivel):
        """Mostra/esconde o número ao vivo. A barra de progresso só aparece durante
        a contagem e a medição (ver _iniciar_contagem)."""
        self.barra.grid_remove()
        if visivel:
            self.quadro_vivo.grid()
        else:
            self.quadro_vivo.grid_remove()

    # =================================================================
    # Telas
    # =================================================================
    def mostrar_intro(self):
        self.fase = "intro"
        self._passo_atual(-1, 0)
        self.lbl_titulo.configure(text="Vamos ensinar ao Aprumo qual é a SUA postura")
        self.lbl_texto.configure(text=(
            "Em vez de digitar limites em centímetros, você mostra ao sensor duas posturas:\n"
            "  1. a postura correta (como você quer ficar)\n"
            "  2. a postura curvada (como você costuma ficar quando relaxa)\n\n"
            "Com isso o Aprumo descobre sozinho para que lado a distância muda e calcula "
            "os limites de Atenção e Correção sob medida. Leva menos de 1 minuto. "
            "O monitoramento fica pausado enquanto esta janela estiver aberta."))
        self._mostrar_vivo(True)
        self.barra.set(0)
        self.regua.grid_remove()
        self._avisar("")
        self._botoes(principal=("Começar", lambda: self.preparar("correta")),
                     secundario=("Cancelar", self.cancelar))

    def preparar(self, etapa):
        """Mostra as instruções de uma etapa e espera o usuário clicar em Medir."""
        self.fase = "preparar"
        self.etapa = etapa
        indice = 0 if etapa == "correta" else 1
        self._passo_atual(indice, indice)
        titulo, texto = INSTRUCOES[etapa]
        self.lbl_titulo.configure(text=f"{indice + 1}. {titulo}")
        self.lbl_texto.configure(text=texto)
        self._mostrar_vivo(True)
        self.barra.set(0)
        self.regua.grid_remove()
        if etapa == "correta":
            secundario = ("Voltar", self.mostrar_intro)
        else:
            secundario = ("Pular esta etapa", self._pular_curvada)
        self._botoes(principal=("Medir", self._iniciar_contagem), secundario=secundario)

    def _iniciar_contagem(self):
        if not self._tem_sinal():
            self._avisar("O sensor não está mandando leituras válidas. Confira se ele está "
                         "apontado para você.", tema.AMBAR)
            return
        self.fase = "contagem"
        self.marco = time.monotonic()
        self._avisar("Prepare-se… fique na posição.", tema.TEXTO_SUAVE)
        self.barra.grid()
        self._botoes(secundario=("Cancelar medição", self._cancelar_medicao))

    def _cancelar_medicao(self):
        self.app.restaurar_led()   # o LED pode estar azul (medindo)
        self.preparar(self.etapa)
        self._avisar("Medição cancelada.", tema.TEXTO_SUAVE)

    def _iniciar_medicao(self):
        self.fase = "medindo"
        self.marco = time.monotonic()
        self.leituras = []
        r, g, b = hex_para_rgb(tema.AZUL_VIBRANTE)
        self.app.serial.enviar_led(r, g, b)   # LED azul = medindo
        self._avisar("Medindo… fique parado até o bipe.", tema.AZUL_VIBRANTE)

    def _concluir_medicao(self):
        self.app.serial.enviar_buzzer(BIPE_FIM)
        self.app.restaurar_led()
        nome = "postura correta" if self.etapa == "correta" else "postura curvada"
        try:
            self.medicoes[self.etapa] = resumir_medicao(self.leituras, nome)
        except ErroCalibracao as erro:
            self.preparar(self.etapa)
            self._avisar(f"⚠ {erro}", tema.AMBAR)
            self.btn_principal.configure(text="Tentar de novo")
            return
        if self.etapa == "correta":
            base = self.medicoes["correta"]["mediana"]
            self.preparar("curvada")
            self._avisar(f"✓ Postura correta registrada: {base:.1f} cm.", tema.VERDE_APRUMO)
        else:
            self._calcular()

    def _pular_curvada(self):
        self.medicoes.pop("curvada", None)
        self._calcular()

    def _calcular(self):
        try:
            self.resultado = calcular_limites(self.medicoes["correta"], self.medicoes.get("curvada"),
                                              self.app.configuracao["direcao"])
        except ErroCalibracao as erro:
            self.preparar("curvada")
            self._avisar(f"⚠ {erro}", tema.AMBAR)
            self.btn_principal.configure(text="Medir de novo")
            return
        self.mostrar_resultado()

    def mostrar_resultado(self):
        self.fase = "resultado"
        self._passo_atual(2, 2)
        res = self.resultado
        lim = res["limites"]
        self.lbl_titulo.configure(text="3. Pronto! Estes são os seus limites")

        if res["detectada"]:
            onde = ("o sensor deve estar atrás de você (encosto)" if res["direcao"] == "aumenta"
                    else "o sensor deve estar à sua frente (monitor)")
            linha_dir = (f"Ao curvar, a distância {res['direcao'].upper()} "
                         f"({res['base']:.1f} → {res['curvada']:.1f} cm), então {onde}.")
        else:
            linha_dir = f"Direção mantida: ao piorar, a distância {res['direcao']}."
        sinal_ruim = ">" if res["direcao"] == "aumenta" else "<"
        sinal_ok = "≤" if sinal_ruim == ">" else "≥"
        self.lbl_texto.configure(text=(
            f"{linha_dir}\n"
            f"OK {sinal_ok} {lim[OK]:g} cm   ·   Atenção {sinal_ruim} {lim[ATENCAO]:g} cm   ·   "
            f"Correção {sinal_ruim} {lim[CORRECAO]:g} cm\n"
            "Os tempos de cada estado continuam os mesmos. Teste agora: mexa-se e veja o "
            "marcador branco andar na régua."))
        self._mostrar_vivo(False)
        self.regua.grid()
        avisos = res["avisos"]
        self._avisar("\n".join(f"• {a}" for a in avisos) if avisos else
                     f"✓ Sinal estável (±{res['ruido']:.1f} cm).",
                     tema.AMBAR if avisos else tema.VERDE_APRUMO)
        self._botoes(principal=("Aplicar calibração", self.aplicar),
                     secundario=("Refazer", lambda: self.preparar("correta")))
        self.after(50, self._desenhar_regua)

    # =================================================================
    # Régua do resultado
    # =================================================================
    def _desenhar_regua(self):
        """Desenha as faixas de cada estado da "melhor" (esquerda) para a "pior"
        (direita) postura, com marcadores da postura correta, da curvada e da
        leitura ao vivo."""
        canvas = self.regua
        canvas.delete("all")
        res = self.resultado
        if not res:
            return
        largura = canvas.winfo_width()
        if largura < 50:
            return
        sinal = 1 if res["direcao"] == "aumenta" else -1
        base = res["base"]
        lim = res["limites"]

        def desvio(cm):  # quanto a distância se afastou da postura correta, rumo à piora
            return (cm - base) * sinal

        fim = max(desvio(lim[CORRECAO]) * 1.3, desvio(res["curvada"]) * 1.12 if res["curvada"] else 0)
        inicio = -fim * 0.12
        margem = 16
        y0, y1 = 58, 76

        def x(d):
            d = min(max(d, inicio), fim)
            return margem + (d - inicio) / (fim - inicio) * (largura - 2 * margem)

        faixas = (
            (inicio, desvio(lim[OK]), ESTADOS[OK]["cor"]),
            (desvio(lim[OK]), desvio(lim[ATENCAO]), tema.CINZA),        # tolerância
            (desvio(lim[ATENCAO]), desvio(lim[CORRECAO]), ESTADOS[ATENCAO]["cor"]),
            (desvio(lim[CORRECAO]), fim, ESTADOS[CORRECAO]["cor"]),
        )
        for a, b, cor in faixas:
            canvas.create_rectangle(x(a) + 1, y0, x(b) - 1, y1, fill=cor, outline="")

        # Valores dos limites embaixo das divisões
        for estado in (OK, ATENCAO, CORRECAO):
            xl = x(desvio(lim[estado]))
            canvas.create_line(xl, y1 + 2, xl, y1 + 8, fill=tema.TEXTO_SUAVE)
            canvas.create_text(xl, y1 + 18, text=f"{lim[estado]:g} cm", fill=tema.TEXTO_SUAVE,
                               font=_fonte_canvas(9))
        canvas.create_text(margem, y1 + 40, text="◀ melhor postura", anchor="w",
                           fill=tema.TEXTO_SUAVE, font=_fonte_canvas(9))
        canvas.create_text(largura - margem, y1 + 40, text="pior postura ▶", anchor="e",
                           fill=tema.TEXTO_SUAVE, font=_fonte_canvas(9))

        # Marcadores das posturas medidas (acima da régua)
        def marcador(d, texto, cor):
            xm = x(d)
            canvas.create_polygon(xm - 6, y0 - 12, xm + 6, y0 - 12, xm, y0 - 3, fill=cor, outline="")
            canvas.create_text(xm, y0 - 22, text=texto, fill=tema.TEXTO, font=_fonte_canvas(9, "bold"))

        marcador(0, f"correta {base:.1f}", tema.VERDE_APRUMO)
        if res["curvada"] is not None:
            marcador(desvio(res["curvada"]), f"curvada {res['curvada']:.1f}", tema.VERMELHO)

        # Marcador ao vivo (círculo branco sobre a régua)
        atual = self._distancia_atual()
        if atual is not None:
            xm = x(desvio(atual))
            canvas.create_oval(xm - 8, (y0 + y1) / 2 - 8, xm + 8, (y0 + y1) / 2 + 8,
                               fill="#FFFFFF", outline=tema.SUPERFICIE, width=2)
            canvas.create_text(xm, y0 - 40, text=f"agora {atual:.1f} cm",
                               fill=tema.TEXTO, font=_fonte_canvas(10, "bold"))

    # =================================================================
    # Leituras e laço de atualização
    # =================================================================
    def receber_leitura(self, valor):
        """Chamada pela janela principal a cada leitura do sensor (inclusive inválidas)."""
        if self.fase == "medindo":
            self.leituras.append(valor)
        if leitura_valida(valor):
            self.recentes.append(valor)
            self.ultima_leitura = time.monotonic()

    def _tem_sinal(self):
        return (self.ultima_leitura is not None and
                time.monotonic() - self.ultima_leitura < SEM_LEITURA_S)

    def _distancia_atual(self):
        if not self._tem_sinal() or not self.recentes:
            return None
        return statistics.median(list(self.recentes)[-5:])

    def _tick(self):
        # Reagenda primeiro: mesmo que algo dê errado abaixo, o laço continua
        self._tick_id = self.after(INTERVALO_TICK_MS, self._tick)
        agora = time.monotonic()
        self._atualizar_vivo()

        if self.fase == "contagem":
            restante = CONTAGEM_S - (agora - self.marco)
            if restante <= 0:
                self._iniciar_medicao()
            else:
                self.lbl_grande.configure(text=f"{int(restante) + 1}", text_color=tema.AZUL_VIBRANTE)
                self.lbl_unidade.configure(text="")
                self.barra.set(0)
        elif self.fase == "medindo":
            duracao = DURACAO_S[self.etapa]
            progresso = (agora - self.marco) / duracao
            self.barra.set(min(progresso, 1))
            if progresso >= 1:
                self._concluir_medicao()
        elif self.fase == "resultado":
            self._desenhar_regua()

    def _atualizar_vivo(self):
        """Número grande + indicador de estabilidade (fora da contagem regressiva)."""
        if self.fase == "contagem":
            return
        atual = self._distancia_atual()
        self.lbl_unidade.configure(text="cm")
        if atual is None:
            self.lbl_grande.configure(text="--.-", text_color=tema.TEXTO_SUAVE)
            self.lbl_estabilidade.configure(text="● Aguardando leituras do sensor…",
                                            text_color=tema.AMBAR)
            return
        self.lbl_grande.configure(text=f"{atual:.1f}", text_color=tema.TEXTO)
        ruido = ruido_robusto(list(self.recentes))
        if len(self.recentes) < 5:
            texto, cor = "● Lendo…", tema.TEXTO_SUAVE
        elif ruido <= 0.6:
            texto, cor = "● Estável", tema.VERDE_APRUMO
        elif ruido <= 1.5:
            texto, cor = f"● Oscilando um pouco (±{ruido:.1f} cm)", tema.AMBAR
        else:
            texto, cor = f"● Instável (±{ruido:.1f} cm) — fique parado", tema.VERMELHO
        self.lbl_estabilidade.configure(text=texto, text_color=cor)

    def _mover_sim(self, valor):
        if self.app.serial.simulador:
            self.app.serial.simulador.distancia_alvo = float(valor)

    # =================================================================
    # Encerramento
    # =================================================================
    def aplicar(self):
        self.app.aplicar_calibracao(self.resultado)
        self._fechar()

    def cancelar(self):
        self._fechar()

    def conexao_perdida(self):
        """A janela principal avisa que a serial caiu: não dá para continuar."""
        self._fechar()

    def _fechar(self):
        if self._tick_id is not None:
            try:
                self.after_cancel(self._tick_id)
            except ValueError:
                pass
            self._tick_id = None
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.app.encerrar_calibracao()
        self.destroy()
