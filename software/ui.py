"""
ui.py — Janela principal do Aprumo.

Junta todas as peças: conexão serial, lógica de estados, banco de dados e as três
abas da interface (Status, Configurações e Histórico).

Fluxo de uma leitura:
    Arduino --"DIST:23.4"--> GerenciadorSerial (thread) --fila--> AppAprumo
    AppAprumo -> MonitorPostura.processar() -> mudou de estado?
        sim -> grava no SQLite + envia "LED:r,g,b" e "BUZZ:..." ao Arduino
    AppAprumo -> AbaStatus (atualiza número, gráfico, cronômetro)
"""

import os
import queue
import sys
import time
from datetime import datetime
from tkinter import messagebox

import customtkinter as ctk
import serial

import config as modulo_config
import tema
from aba_configuracoes import AbaConfiguracoes
from assistente_calibracao import AssistenteCalibracao
from aba_historico import AbaHistorico
from aba_status import AbaStatus
from db import BancoHistorico
from estados import AUSENTE, MonitorPostura, info_estado, leitura_valida
from serial_handler import PORTA_SIMULADOR, GerenciadorSerial, listar_portas
from utils import hex_para_rgb

INTERVALO_FILA_MS = 50        # de quanto em quanto tempo a fila serial é lida
INTERVALO_TELA_MS = 250       # atualização de cronômetros e gráfico
INTERVALO_SALVAR_MS = 15000   # salvamento periódico da duração do estado atual
BAUDS = ["9600", "19200", "38400", "57600", "115200"]
LED_AUSENTE = (20, 20, 20)    # branco bem fraco enquanto a pessoa está fora

ABA_STATUS = "Status"
ABA_CONFIG = "Configurações"
ABA_HISTORICO = "Histórico"


def caminho_recurso(relativo):
    """Caminho de um arquivo que vai junto com o programa (ex: o ícone).
    No .exe do PyInstaller esses arquivos ficam na pasta temporária sys._MEIPASS."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relativo)


class AppAprumo(ctk.CTk):
    def __init__(self):
        tema.aplicar_tema()
        super().__init__()
        self.title("Aprumo — Monitor de Postura")
        self._ajustar_tamanho_a_tela(1200, 780, 1060, 700)

        # ---- Componentes de lógica (sem interface)
        self.configuracao = modulo_config.carregar()
        self.serial = GerenciadorSerial()
        self.db = BancoHistorico()
        self.monitor = MonitorPostura(self.configuracao["estados"], self.configuracao["direcao"],
                                      self.configuracao["ausencia"])

        # ---- Estado da sessão de monitoramento
        self.monitorando = False      # True depois da primeira leitura válida
        self.periodo_id = None        # linha do SQLite do estado atual
        self.periodo_inicio = None
        self.ultima_leitura = None    # time.time() da última leitura válida
        self.total_leituras = 0
        self._agendamentos = {}       # ids do "after" para cancelar ao fechar
        self.assistente = None        # janela de calibração aberta (ou None)
        self._sugeriu_calibracao = False

        # ---- Interface
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._criar_cabecalho()

        self.abas = ctk.CTkTabview(
            self, fg_color=tema.FUNDO, anchor="nw", command=self._ao_trocar_aba,
            segmented_button_font=tema.fonte(14, "bold"))
        self.abas.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 12))
        for nome in (ABA_STATUS, ABA_CONFIG, ABA_HISTORICO):
            aba = self.abas.add(nome)
            aba.grid_columnconfigure(0, weight=1)
            aba.grid_rowconfigure(0, weight=1)

        self.aba_status = AbaStatus(self.abas.tab(ABA_STATUS), self)
        self.aba_status.grid(row=0, column=0, sticky="nsew")
        self.aba_config = AbaConfiguracoes(self.abas.tab(ABA_CONFIG), self)
        self.aba_config.grid(row=0, column=0, sticky="nsew")
        self.aba_historico = AbaHistorico(self.abas.tab(ABA_HISTORICO), self)
        self.aba_historico.grid(row=0, column=0, sticky="nsew")

        self._atualizar_portas()
        self._atualizar_indicador_conexao()

        # ---- Laços periódicos
        self._agendar("fila", INTERVALO_FILA_MS, self._processar_fila)
        self._agendar("tela", INTERVALO_TELA_MS, self._atualizar_tela)
        self._agendar("salvar", INTERVALO_SALVAR_MS, self._salvar_periodicamente)
        self.protocol("WM_DELETE_WINDOW", self.ao_fechar)

        # Ícone da janela. O customtkinter troca o ícone ~200 ms após abrir,
        # então aplicamos o nosso logo depois disso.
        icone = caminho_recurso(os.path.join("assets", "aprumo.ico"))
        if sys.platform.startswith("win") and os.path.exists(icone):
            self.after(300, lambda: self.iconbitmap(icone))

    def _ajustar_tamanho_a_tela(self, largura, altura, largura_min, altura_min):
        """Usa o tamanho ideal, mas nunca maior que a tela (notebooks com tela
        pequena ou com zoom do Windows em 125%/150%). O customtkinter multiplica
        os tamanhos pelo zoom, então a tela é medida na mesma unidade."""
        escala = self._get_window_scaling()
        tela_l = self.winfo_screenwidth() / escala
        tela_a = self.winfo_screenheight() / escala
        largura = int(min(largura, tela_l - 40))
        altura = int(min(altura, tela_a - 90))  # desconta a barra de tarefas
        self.altura_janela = altura  # a aba Status usa para decidir o modo compacto
        self.minsize(min(largura_min, largura), min(altura_min, altura))
        self.geometry(f"{largura}x{altura}+{max(int((tela_l - largura) / 2), 0)}+20")

    # =================================================================
    # Cabeçalho: logo + controles de conexão
    # =================================================================
    def _criar_cabecalho(self):
        cab = ctk.CTkFrame(self, fg_color="transparent")
        cab.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 6))
        cab.grid_columnconfigure(1, weight=1)

        logo = ctk.CTkFrame(cab, fg_color="transparent")
        logo.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(logo, text="●", text_color=tema.VERDE_APRUMO,
                     font=tema.fonte(26, "bold")).pack(side="left", padx=(0, 6))
        ctk.CTkLabel(logo, text="aprumo", font=tema.fonte(26, "bold")).pack(side="left")
        ctk.CTkLabel(logo, text="  monitor de postura", text_color=tema.TEXTO_SUAVE,
                     font=tema.fonte(13)).pack(side="left", pady=(8, 0))

        self.btn_calibrar = ctk.CTkButton(cab, text="Calibrar postura", width=150, height=36,
                                          font=tema.fonte(13, "bold"), fg_color=tema.VERDE_APRUMO,
                                          hover_color=tema.VERDE_HOVER, text_color=tema.FUNDO,
                                          command=self.abrir_calibracao)
        self.btn_calibrar.grid(row=0, column=1, sticky="e", padx=12)

        conexao = ctk.CTkFrame(cab, corner_radius=12)
        conexao.grid(row=0, column=2, sticky="e")

        self.lbl_conexao = ctk.CTkLabel(conexao, text="", font=tema.fonte(13, "bold"))
        self.lbl_conexao.pack(side="left", padx=(14, 12), pady=8)

        ctk.CTkLabel(conexao, text="Porta", text_color=tema.TEXTO_SUAVE).pack(side="left")
        self.menu_porta = ctk.CTkOptionMenu(conexao, values=[PORTA_SIMULADOR], width=130,
                                            dynamic_resizing=False)
        self.menu_porta.pack(side="left", padx=(6, 4))
        ctk.CTkButton(conexao, text="⟳", width=32, fg_color=tema.SUPERFICIE_ALTA,
                      hover_color=tema.BORDA, command=self._atualizar_portas
                      ).pack(side="left", padx=(0, 10))

        ctk.CTkLabel(conexao, text="Baud", text_color=tema.TEXTO_SUAVE).pack(side="left")
        self.menu_baud = ctk.CTkOptionMenu(conexao, values=BAUDS, width=92)
        self.menu_baud.set(str(self.configuracao["serial"].get("baud", 9600)))
        self.menu_baud.pack(side="left", padx=(6, 10))

        self.btn_conectar = ctk.CTkButton(conexao, text="Conectar", width=120,
                                          font=tema.fonte(13, "bold"),
                                          command=self._alternar_conexao)
        self.btn_conectar.pack(side="left", padx=(0, 10), pady=8)

    def _atualizar_portas(self):
        """Atualiza a lista de portas seriais (botão ⟳)."""
        if self.serial.conectado:
            return  # não troca a porta exibida no meio de uma conexão
        portas = listar_portas()
        self.menu_porta.configure(values=[PORTA_SIMULADOR] + portas)
        salva = self.configuracao["serial"].get("porta")
        if salva in portas or salva == PORTA_SIMULADOR:
            self.menu_porta.set(salva)
        elif portas:
            self.menu_porta.set(portas[0])
        else:
            self.menu_porta.set(PORTA_SIMULADOR)

    def _atualizar_indicador_conexao(self):
        if self.serial.conectado:
            self.lbl_conexao.configure(text=f"● Conectado · {self.serial.nome_porta}",
                                       text_color=tema.VERDE_APRUMO)
            self.btn_conectar.configure(text="Desconectar", fg_color=tema.SUPERFICIE_ALTA,
                                        hover_color=tema.BORDA)
            self.menu_porta.configure(state="disabled")
            self.menu_baud.configure(state="disabled")
        else:
            self.lbl_conexao.configure(text="● Desconectado", text_color=tema.TEXTO_SUAVE)
            self.btn_conectar.configure(text="Conectar", fg_color=tema.AZUL_VIBRANTE,
                                        hover_color=tema.AZUL_HOVER)
            self.menu_porta.configure(state="normal")
            self.menu_baud.configure(state="normal")

    # =================================================================
    # Conexão
    # =================================================================
    def _alternar_conexao(self):
        if self.serial.conectado:
            self.desconectar()
        else:
            self.conectar()

    def conectar(self):
        porta = self.menu_porta.get()
        baud = int(self.menu_baud.get())
        try:
            self.serial.conectar(porta, baud)
        except (serial.SerialException, ValueError, OSError) as erro:
            dica = ""
            texto = str(erro).lower()
            if "acesso negado" in texto or "access is denied" in texto or "permission" in texto:
                dica = ("\n\nA porta está sendo usada por outro programa. Feche o Monitor "
                        "Serial / Plotter da IDE do Arduino (ou outra janela do Aprumo) "
                        "e tente de novo.")
            elif "não pode encontrar" in texto or "cannot find" in texto or "filenotfound" in texto:
                dica = "\n\nA porta sumiu. Confira o cabo USB e clique em ⟳ para atualizar a lista."
            messagebox.showerror("Aprumo", f"Não foi possível abrir a porta {porta}.\n\n{erro}{dica}")
            return
        self.configuracao["serial"] = {"porta": porta, "baud": baud}
        modulo_config.salvar(self.configuracao)

        # O monitoramento começa de fato na primeira leitura válida
        self.monitor.reiniciar()
        self.monitorando = False
        self.ultima_leitura = None
        self.total_leituras = 0
        self._atualizar_indicador_conexao()
        self.aba_status.ao_conectar()
        self.aba_status.registrar_log(f"Conectado a {porta} ({baud} baud)")

    def desconectar(self, motivo=None):
        self._encerrar_periodo()
        self.serial.desconectar()
        if self.assistente:
            self.assistente.conexao_perdida()
        self.monitorando = False
        self._atualizar_indicador_conexao()
        self.aba_status.ao_desconectar()
        self.aba_status.registrar_log(motivo or "Desconectado")
        if motivo:
            messagebox.showwarning("Aprumo", motivo)

    # =================================================================
    # Processamento dos eventos vindos da serial
    # =================================================================
    def _processar_fila(self):
        # O "finally" garante que o laço continua mesmo se der algum erro aqui
        # dentro; sem isso, um erro faria o app parar de ler o Arduino.
        try:
            for _ in range(200):  # limita para não travar a interface
                evento = self.serial.eventos.get_nowait()
                tipo = evento[0]
                if tipo == "dist":
                    self._nova_distancia(evento[1])
                elif tipo == "tx":
                    self.aba_status.registrar_log(f"→ {evento[1]}")
                    if evento[1].startswith("LED:"):
                        self.aba_status.atualizar_led_virtual(evento[1][4:])
                elif tipo == "rx":
                    self.aba_status.registrar_log(f"← {evento[1]}")
                elif tipo == "erro" and self.serial.conectado:
                    self.desconectar(evento[1])
        except queue.Empty:
            pass
        finally:
            self._agendar("fila", INTERVALO_FILA_MS, self._processar_fila)

    def _nova_distancia(self, valor):
        if not self.serial.conectado:
            return
        if self.assistente:
            # Calibrando: a janela de calibração recebe tudo (até as leituras
            # inválidas, para avaliar a qualidade do sinal)
            self.assistente.receber_leitura(valor)
        if not leitura_valida(valor):
            # Leituras sem eco seguidas também indicam que a pessoa saiu
            if self.monitorando and not self.assistente:
                agora = time.time()
                novo_estado = self.monitor.processar(valor, agora)
                if novo_estado:
                    self._mudar_estado(novo_estado, agora)
            return
        agora = time.time()
        self.ultima_leitura = agora
        self.total_leituras += 1

        if self.assistente:
            # Monitoramento pausado: só mostra a distância, sem mudar de estado
            self.aba_status.nova_leitura(valor, agora)
            return

        novo_estado = self.monitor.processar(valor, agora)

        if not self.monitorando:
            # Primeira leitura válida: começa a contar o estado inicial
            self.monitorando = True
            self.monitor.inicio_estado = agora
            self._iniciar_periodo(self.monitor.estado, agora)
            self.enviar_comandos_estado(self.monitor.estado, com_buzzer=False)
            self.aba_status.atualizar_estado()
            if not self.configuracao.get("calibracao") and not self._sugeriu_calibracao:
                self._sugeriu_calibracao = True
                self.after(1200, self._sugerir_calibracao)
        elif novo_estado:
            self._mudar_estado(novo_estado, agora)

        self.aba_status.nova_leitura(self.monitor.distancia, agora)

    def _mudar_estado(self, novo_estado, agora):
        """Chamado quando o MonitorPostura decide que o estado mudou."""
        self._encerrar_periodo(agora)
        self._iniciar_periodo(novo_estado, agora)
        self.enviar_comandos_estado(novo_estado)
        self.aba_status.atualizar_estado()
        if novo_estado == AUSENTE:
            self.aba_status.registrar_log("Estado: Ausente — ninguém na frente do sensor, alertas pausados")
        else:
            self.aba_status.registrar_log(f"Estado: {info_estado(novo_estado)['nome']}")

    # =================================================================
    # Comandos para o Arduino
    # =================================================================
    def padrao_do_estado(self, estado):
        """Retorna a lista de ms do padrão de buzzer associado ao estado (ou None)."""
        nome = self.configuracao["buzzer"].get(estado)
        return self.configuracao["padroes"].get(nome) if nome else None

    def enviar_comandos_estado(self, estado, com_buzzer=True):
        """Envia a cor do estado para o LED e, se houver, o padrão do buzzer."""
        if estado == AUSENTE:
            self.serial.enviar_led(*LED_AUSENTE)  # LED fraquinho: "em espera"
            return
        r, g, b = hex_para_rgb(info_estado(estado)["cor"])
        self.serial.enviar_led(r, g, b)
        if com_buzzer:
            padrao = self.padrao_do_estado(estado)
            if padrao:
                self.serial.enviar_buzzer(padrao)

    def testar_alerta(self, estado):
        """Envia LED + buzzer de um estado como teste e depois restaura a cor atual."""
        if not self.serial.conectado:
            return False
        self.enviar_comandos_estado(estado)
        if self.monitorando:
            self.after(2500, lambda: self.serial.conectado and self.monitorando and
                       self.enviar_comandos_estado(self.monitor.estado, com_buzzer=False))
        return True

    def testar_padrao(self, intervalos):
        """Envia um padrão de buzzer qualquer (usado pelo gravador de ritmo)."""
        if not self.serial.conectado:
            return False
        return self.serial.enviar_buzzer(intervalos)

    def restaurar_led(self):
        """Volta o LED para a cor do estado atual (ou apaga, se ainda não há estado)."""
        if not self.serial.conectado:
            return
        if self.monitorando:
            self.enviar_comandos_estado(self.monitor.estado, com_buzzer=False)
        else:
            self.serial.enviar_led(0, 0, 0)

    # =================================================================
    # Calibração inteligente
    # =================================================================
    def abrir_calibracao(self):
        if self.assistente:
            self.assistente.lift()
            return
        if not self.serial.conectado:
            messagebox.showinfo("Aprumo", "Conecte o Arduino (ou o Simulador) antes de calibrar.\n\n"
                                          "A calibração usa as leituras do sensor em tempo real.")
            return
        self.assistente = AssistenteCalibracao(self)
        self.aba_status.atualizar_estado()
        self.aba_status.registrar_log("Calibração iniciada — monitoramento pausado")

    def _sugerir_calibracao(self):
        """Na primeira conexão sem calibração, oferece calibrar."""
        if not self.serial.conectado or self.assistente:
            return
        if messagebox.askyesno(
                "Aprumo", "Você ainda não calibrou o Aprumo para a sua postura.\n\n"
                          "Quer fazer a calibração agora? Leva menos de 1 minuto e os limites "
                          "de alerta ficam sob medida para você."):
            self.abrir_calibracao()

    def aplicar_calibracao(self, resultado):
        """Grava os limites calculados pela calibração (os tempos não mudam)."""
        for estado, limite in resultado["limites"].items():
            self.configuracao["estados"][estado]["limite_cm"] = limite
        self.configuracao["direcao"] = resultado["direcao"]
        self.configuracao["calibracao"] = {
            "data": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "base_cm": round(resultado["base"], 1),
            "curvada_cm": (round(resultado["curvada"], 1)
                           if resultado["curvada"] is not None else None),
            "ruido_cm": round(resultado["ruido"], 2),
            "direcao": resultado["direcao"],
        }
        self.aplicar_configuracao()
        self.aba_config.carregar_valores()
        lim = resultado["limites"]
        self.aba_status.registrar_log(
            f"Calibração aplicada: postura correta {resultado['base']:.1f} cm · "
            f"OK {lim['ok']:g} / Atenção {lim['atencao']:g} / Correção {lim['correcao']:g} cm")

    def encerrar_calibracao(self):
        """Chamada pela janela de calibração ao fechar (aplicando ou não)."""
        self.assistente = None
        # As leituras da calibração (inclusive a postura curvada) não contam
        self.monitor.limpar_temporizadores()
        self.restaurar_led()
        self.aba_status.atualizar_estado()
        simulador = self.serial.simulador
        if simulador:  # o slider da calibração pode ter mexido na distância simulada
            self.aba_status.slider_simulador.set(simulador.distancia_alvo)
            self.aba_status._mover_simulador(simulador.distancia_alvo)
        self.aba_status.registrar_log("Calibração encerrada — monitoramento retomado")

    # =================================================================
    # Histórico (SQLite)
    # =================================================================
    def _iniciar_periodo(self, estado, agora):
        self.periodo_id = self.db.iniciar_periodo(estado, agora)
        self.periodo_inicio = agora

    def _encerrar_periodo(self, agora=None):
        if self.periodo_id is None:
            return
        agora = agora or time.time()
        self.db.atualizar_duracao(self.periodo_id, agora - self.periodo_inicio)
        self.periodo_id = None
        self.periodo_inicio = None

    def salvar_periodo_atual(self):
        """Grava a duração parcial do estado atual (sem encerrá-lo)."""
        if self.periodo_id is not None:
            self.db.atualizar_duracao(self.periodo_id, time.time() - self.periodo_inicio)

    def _salvar_periodicamente(self):
        try:
            self.salvar_periodo_atual()
        finally:
            self._agendar("salvar", INTERVALO_SALVAR_MS, self._salvar_periodicamente)

    # =================================================================
    # Configurações
    # =================================================================
    def aplicar_configuracao(self):
        """Salva o config.json e repassa os novos limites para a lógica e a tela."""
        antes = self.monitor.estado
        self.monitor.configurar(self.configuracao["estados"], self.configuracao["direcao"],
                                self.configuracao["ausencia"])
        modulo_config.salvar(self.configuracao)
        self.aba_status.atualizar_limites()
        if self.monitorando and self.monitor.estado != antes:
            # Ex: a detecção de ausência foi desligada enquanto estava em Ausente
            self._mudar_estado(self.monitor.estado, self.monitor.inicio_estado)

    # =================================================================
    # Utilidades da janela
    # =================================================================
    def _atualizar_tela(self):
        try:
            self.aba_status.atualizar_periodico(time.time())
        finally:
            self._agendar("tela", INTERVALO_TELA_MS, self._atualizar_tela)

    def _ao_trocar_aba(self):
        if self.abas.get() == ABA_HISTORICO:
            self.aba_historico.atualizar()

    def _agendar(self, nome, atraso_ms, funcao):
        self._agendamentos[nome] = self.after(atraso_ms, funcao)

    def ao_fechar(self):
        """Fecha tudo com segurança: grava o período atual e libera a porta."""
        if self.assistente:
            self.assistente.cancelar()
        for id_after in self._agendamentos.values():
            try:
                self.after_cancel(id_after)
            except ValueError:
                pass
        self._encerrar_periodo()
        self.serial.desconectar()
        modulo_config.salvar(self.configuracao)
        self.db.fechar()
        self.quit()
        self.destroy()
