"""
gravador_ritmo.py — Gravador de ritmo por toque para o buzzer.

Como funciona:
    - O usuário pressiona e solta o botão grande (ou a barra de espaço) no ritmo
      desejado. Segurar = buzzer ligado; soltar = silêncio.
    - O programa anota o instante de cada "pressionar" e "soltar". Os intervalos
      entre esses instantes (em ms) formam exatamente o formato do comando
      "BUZZ:ligado,desligado,ligado,..." que o Arduino entende.
    - A gravação termina sozinha depois de 1,5 s sem toques (ou após 10 toques).
    - Dá para testar no Arduino (e ouvir no PC, no Windows) antes de salvar.

Exemplo: três toques rápidos podem virar [140, 95, 150, 102, 138]
         -> bipe 140 ms, pausa 95 ms, bipe 150 ms, pausa 102 ms, bipe 138 ms
"""

import threading
import time
import tkinter as tk

import customtkinter as ctk

import tema

try:  # winsound só existe no Windows; serve para ouvir o padrão no próprio PC
    import winsound
except ImportError:
    winsound = None

MAX_TOQUES = 10            # cada toque gera um "ligado"; máximo de 19 valores
MIN_MS = 30                # valores menores são arredondados para cima
MAX_MS = 3000              # nenhum trecho passa de 3 s
SILENCIO_FIM_MS = 1500     # tempo sem toques que encerra a gravação
NOMES_ESTADO = {"Atenção": "atencao", "Correção": "correcao"}


def limitar(valor):
    """Mantém um intervalo dentro da faixa aceita pelo Arduino."""
    return int(max(MIN_MS, min(MAX_MS, round(valor))))


def desenhar_padrao(canvas, valores, mensagem_vazia=""):
    """Desenha um padrão como linha do tempo: barras verdes = buzzer ligado."""
    canvas.delete("all")
    largura = canvas.winfo_width()
    altura = canvas.winfo_height()
    if largura < 10:
        return
    if not valores:
        canvas.create_text(largura / 2, altura / 2, text=mensagem_vazia,
                           fill=tema.TEXTO_SUAVE, font=(tema.FAMILIA_FONTE or "TkDefaultFont", 10))
        return
    margem = 8
    total = max(sum(valores), 1)
    escala = (largura - 2 * margem) / total
    meio = altura / 2
    canvas.create_line(margem, meio, largura - margem, meio, fill=tema.BORDA, width=2)
    x = margem
    for i, valor in enumerate(valores):
        largura_trecho = valor * escala
        if i % 2 == 0:  # posições pares = buzzer ligado
            canvas.create_rectangle(x, 8, x + max(largura_trecho - 2, 2), altura - 8,
                                    fill=tema.VERDE_APRUMO, outline="")
        x += largura_trecho


class GravadorRitmo(ctk.CTkFrame):
    """Cartão com o botão de toque, a visualização e os botões de testar/salvar.

    `ao_salvar(nome, intervalos, estado)` é chamada quando o usuário salva.
    """

    def __init__(self, master, app, ao_salvar):
        super().__init__(master, corner_radius=16)
        self.app = app
        self.ao_salvar = ao_salvar
        self.intervalos = []       # resultado da última gravação
        self._instantes = []       # instantes (ms) de cada pressionar/soltar
        self._pressionado = False
        self._gravando = False
        self._tocando_no_pc = False

        self.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self, text="GRAVADOR DE RITMO", text_color=tema.TEXTO_SUAVE,
                     font=tema.fonte(11, "bold"), anchor="w").grid(
            row=0, column=0, sticky="w", padx=20, pady=(18, 2))
        ctk.CTkLabel(self, text="Pressione e segure o botão (ou a barra de espaço) no ritmo "
                                "desejado: segurar = buzzer ligado, soltar = silêncio. "
                                "A gravação termina após 1,5 s sem toques.",
                     text_color=tema.TEXTO_SUAVE, justify="left", anchor="w",
                     wraplength=470).grid(row=1, column=0, sticky="w", padx=20)

        # Botão grande de toque (usa pressionar/soltar, não o clique comum)
        self.botao_toque = ctk.CTkButton(self, text="TOQUE AQUI", height=96, corner_radius=14,
                                         font=tema.fonte(20, "bold"), hover=False,
                                         fg_color=tema.SUPERFICIE_ALTA, border_width=2,
                                         border_color=tema.VERDE_APRUMO)
        self.botao_toque.grid(row=2, column=0, sticky="ew", padx=20, pady=(12, 8))
        self.botao_toque.bind("<ButtonPress-1>", self._pressionar)
        self.botao_toque.bind("<ButtonRelease-1>", self._soltar)

        # Barra de espaço também funciona (exceto quando se está digitando)
        janela = self.winfo_toplevel()
        janela.bind("<KeyPress-space>", self._tecla_pressionada, add="+")
        janela.bind("<KeyRelease-space>", self._tecla_solta, add="+")

        self.lbl_status = ctk.CTkLabel(self, text="Pronto para gravar", anchor="w",
                                       font=tema.fonte(13, "bold"))
        self.lbl_status.grid(row=3, column=0, sticky="w", padx=20)

        self.canvas = tk.Canvas(self, height=46, bg=tema.SUPERFICIE_ALTA, highlightthickness=0)
        self.canvas.grid(row=4, column=0, sticky="ew", padx=20, pady=(6, 4))
        self.canvas.bind("<Configure>", lambda _e: self._redesenhar())

        self.lbl_valores = ctk.CTkLabel(self, text="", text_color=tema.TEXTO_SUAVE, anchor="w",
                                        justify="left", wraplength=470,
                                        font=ctk.CTkFont(family="Consolas", size=12))
        self.lbl_valores.grid(row=5, column=0, sticky="w", padx=20)

        # Botões de teste
        linha_teste = ctk.CTkFrame(self, fg_color="transparent")
        linha_teste.grid(row=6, column=0, sticky="ew", padx=20, pady=(8, 4))
        ctk.CTkButton(linha_teste, text="▶ Testar no Arduino", width=160,
                      command=self._testar_arduino).pack(side="left")
        if winsound:
            ctk.CTkButton(linha_teste, text="♪ Ouvir no PC", width=120,
                          fg_color=tema.SUPERFICIE_ALTA, hover_color=tema.BORDA,
                          command=self._ouvir_no_pc).pack(side="left", padx=8)
        ctk.CTkButton(linha_teste, text="Limpar", width=80, fg_color=tema.SUPERFICIE_ALTA,
                      hover_color=tema.BORDA, command=self.limpar).pack(side="left")

        # Salvar
        linha_salvar = ctk.CTkFrame(self, fg_color="transparent")
        linha_salvar.grid(row=7, column=0, sticky="ew", padx=20, pady=(8, 4))
        linha_salvar.grid_columnconfigure(0, weight=1)
        self.entrada_nome = ctk.CTkEntry(linha_salvar, placeholder_text="Nome do padrão")
        self.entrada_nome.grid(row=0, column=0, sticky="ew")
        self.seletor_estado = ctk.CTkSegmentedButton(linha_salvar, values=list(NOMES_ESTADO))
        self.seletor_estado.set("Atenção")
        self.seletor_estado.grid(row=0, column=1, padx=8)
        ctk.CTkButton(linha_salvar, text="Salvar padrão", width=120, fg_color=tema.VERDE_APRUMO,
                      hover_color=tema.VERDE_HOVER, text_color=tema.FUNDO,
                      font=tema.fonte(13, "bold"), command=self._salvar).grid(row=0, column=2)

        self.lbl_aviso = ctk.CTkLabel(self, text="", anchor="w", text_color=tema.TEXTO_SUAVE)
        self.lbl_aviso.grid(row=8, column=0, sticky="w", padx=20, pady=(2, 14))
        self._atualizar_textos()

    # =================================================================
    # Gravação
    # =================================================================
    def _pressionar(self, _evento=None):
        if self._pressionado:
            return  # ignora a repetição automática da tecla
        agora = time.perf_counter() * 1000
        if not self._gravando:
            # Primeiro toque: começa uma gravação nova
            self._instantes = []
            self.intervalos = []
            self._gravando = True
            self.lbl_aviso.configure(text="")
            self.after(100, self._verificar_gravacao)
        self._pressionado = True
        self._instantes.append(agora)
        self.botao_toque.configure(fg_color=tema.VERDE_APRUMO, text_color=tema.FUNDO)
        self._atualizar_textos()

    def _soltar(self, _evento=None):
        if not self._pressionado:
            return
        self._pressionado = False
        self._instantes.append(time.perf_counter() * 1000)
        self.botao_toque.configure(fg_color=tema.SUPERFICIE_ALTA, text_color="#FFFFFF")
        self._calcular_intervalos()
        if len(self._instantes) // 2 >= MAX_TOQUES:
            self._finalizar()
        self._atualizar_textos()

    def _verificar_gravacao(self):
        """Laço que roda durante a gravação: atualiza o desenho e detecta o fim."""
        if not self._gravando:
            return
        agora = time.perf_counter() * 1000
        desde_ultimo = agora - self._instantes[-1]
        if self._pressionado and desde_ultimo > MAX_MS:
            self._soltar()  # segurou demais: corta em 3 s
        elif not self._pressionado and desde_ultimo > SILENCIO_FIM_MS:
            self._finalizar()
        self._redesenhar()
        if self._gravando:
            self.after(50, self._verificar_gravacao)

    def _calcular_intervalos(self):
        """Transforma os instantes em intervalos: [ligado, desligado, ligado, ...]."""
        self.intervalos = [limitar(b - a) for a, b in zip(self._instantes, self._instantes[1:])]

    def _finalizar(self):
        self._gravando = False
        self._calcular_intervalos()
        self._atualizar_textos()
        self._redesenhar()

    def limpar(self):
        self._gravando = False
        self._pressionado = False
        self._instantes = []
        self.intervalos = []
        self.lbl_aviso.configure(text="")
        self._atualizar_textos()
        self._redesenhar()

    def _tecla_pressionada(self, evento):
        if self._atalho_ativo(evento):
            self._pressionar()

    def _tecla_solta(self, evento):
        if self._atalho_ativo(evento):
            self._soltar()

    def _atalho_ativo(self, evento):
        """A barra de espaço só grava se a aba Configurações estiver aberta e o
        usuário não estiver digitando em um campo de texto."""
        if isinstance(evento.widget, (tk.Entry, tk.Text)):
            return False
        return self.winfo_ismapped()

    # =================================================================
    # Teste e salvamento
    # =================================================================
    def _testar_arduino(self):
        if not self.intervalos:
            self.avisar("Grave um ritmo primeiro.", tema.AMBAR)
        elif self.app.testar_padrao(self.intervalos):
            self.avisar("Padrão enviado ao Arduino.", tema.VERDE_APRUMO)
        else:
            self.avisar("Conecte o Arduino (ou o Simulador) para testar.", tema.AMBAR)

    def _ouvir_no_pc(self):
        """Toca o padrão no alto-falante do PC (em outra thread para não travar)."""
        if not self.intervalos:
            self.avisar("Grave um ritmo primeiro.", tema.AMBAR)
            return
        if self._tocando_no_pc:
            return

        def tocar(valores):
            self._tocando_no_pc = True
            try:
                for i, ms in enumerate(valores):
                    if i % 2 == 0:
                        winsound.Beep(1200, int(ms))
                    else:
                        time.sleep(ms / 1000)
            finally:
                self._tocando_no_pc = False

        threading.Thread(target=tocar, args=(list(self.intervalos),), daemon=True).start()

    def _salvar(self):
        nome = self.entrada_nome.get().strip()
        if self._gravando:
            self.avisar("Aguarde a gravação terminar.", tema.AMBAR)
        elif not self.intervalos:
            self.avisar("Grave um ritmo antes de salvar.", tema.AMBAR)
        elif not nome:
            self.avisar("Dê um nome ao padrão.", tema.AMBAR)
        else:
            estado = NOMES_ESTADO[self.seletor_estado.get()]
            if self.ao_salvar(nome, list(self.intervalos), estado):
                self.avisar(f"Padrão \"{nome}\" salvo e associado a "
                             f"{self.seletor_estado.get()}.", tema.VERDE_APRUMO)
                self.entrada_nome.delete(0, "end")

    # =================================================================
    # Exibição
    # =================================================================
    def avisar(self, texto, cor):
        self.lbl_aviso.configure(text=texto, text_color=cor)

    def _atualizar_textos(self):
        toques = (len(self.intervalos) + 1) // 2
        if self._gravando:
            self.lbl_status.configure(text=f"● Gravando… {len(self._instantes) // 2 + self._pressionado}"
                                           f"/{MAX_TOQUES} toques", text_color=tema.VERMELHO)
        elif self.intervalos:
            total = sum(self.intervalos) / 1000
            self.lbl_status.configure(text=f"Gravação pronta: {toques} toque(s), {total:.2f} s",
                                      text_color=tema.VERDE_APRUMO)
        else:
            self.lbl_status.configure(text="Pronto para gravar", text_color=tema.TEXTO)
        self.lbl_valores.configure(
            text=("Intervalos (ms): " + ", ".join(map(str, self.intervalos)))
            if self.intervalos else "Intervalos (ms): —")

    def _redesenhar(self):
        valores = self.intervalos
        if self._gravando and self._instantes:
            # Durante a gravação, inclui o trecho em andamento (toque ou pausa atual)
            agora = time.perf_counter() * 1000
            marcas = self._instantes + [agora]
            valores = [limitar(b - a) for a, b in zip(marcas, marcas[1:])]
            if not self._pressionado:
                valores[-1] = limitar(min(agora - self._instantes[-1], SILENCIO_FIM_MS))
        desenhar_padrao(self.canvas, valores, "O ritmo gravado aparece aqui")
