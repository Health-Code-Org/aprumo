"""Bateria completa de testes do Aprumo (lógica + interface com o Simulador).

Rode a partir da pasta do projeto:
    .venv\\Scripts\\python.exe testes\\teste_completo.py

Leva ~1,5 min. Uma janela do Aprumo abre e se mexe sozinha (usa o Simulador);
não clique nela durante o teste. Os seus config.json e aprumo.db não são tocados.
No fim aparece a lista de testes e "49/49 testes OK".
"""
import os, sys, tempfile, time, traceback, json, random, queue, threading
from datetime import datetime, timedelta
from unittest import mock

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # pasta do projeto
sys.path.insert(0, PROJ)
TMP = tempfile.mkdtemp()  # banco e config de teste ficam aqui (não mexe nos seus dados)
OUT = TMP  # capturas de tela também
resultados = []

def teste(nome):
    def deco(f):
        try:
            f(); resultados.append(("OK", nome, ""))
        except Exception:
            resultados.append(("FALHOU", nome, traceback.format_exc()))
        return f
    return deco

# =============================================================== lógica
import estados
from estados import MonitorPostura, OK, ATENCAO, CORRECAO
CFG = {"ok": {"limite_cm": 12, "tempo_min": 0.1}, "atencao": {"limite_cm": 15, "tempo_min": 0.5},
       "correcao": {"limite_cm": 20, "tempo_min": 1.0}}

@teste("estados: transições OK→Atenção→Correção→OK nos tempos certos")
def _():
    m = MonitorPostura(CFG, "aumenta"); m.reiniciar(0)
    t = [0.0]; mud = []
    def ali(d, ate):
        while t[0] < ate:
            r = m.processar(d, t[0])
            if r: mud.append((round(t[0], 1), r))
            t[0] += 0.2
    ali(10, 10); ali(25, 100); ali(13, 120); ali(10, 140)
    assert [e for _, e in mud] == [ATENCAO, CORRECAO, OK], mud
    assert 39 < mud[0][0] < 41.5 and 69 < mud[1][0] < 71.5, mud
    ali(0.0, 150); assert m.estado == OK

@teste("estados: zona de tolerância não muda o estado")
def _():
    m = MonitorPostura(CFG, "aumenta"); m.reiniciar(0)
    for i in range(500): assert m.processar(13.5, i * 0.2) is None
    assert m.estado == OK

@teste("estados: Correção volta para Atenção (não pula direto para OK)")
def _():
    m = MonitorPostura({e: dict(v, tempo_min=0) for e, v in CFG.items()}, "aumenta"); m.reiniciar(0)
    for i in range(6): m.processar(25, i)
    assert m.estado == CORRECAO
    for i in range(6, 12): m.processar(17, i)
    assert m.estado == ATENCAO

@teste("estados: direção 'diminui'")
def _():
    m2 = MonitorPostura({"ok": {"limite_cm": 60, "tempo_min": 0}, "atencao": {"limite_cm": 50, "tempo_min": 0},
                         "correcao": {"limite_cm": 40, "tempo_min": 0}}, "diminui"); m2.reiniciar(0)
    for i in range(5): m2.processar(45, i)
    assert m2.estado == ATENCAO
    for i in range(5, 10): m2.processar(30, i)
    assert m2.estado == CORRECAO

@teste("estados: filtro de mediana ignora pico isolado")
def _():
    m = MonitorPostura({e: dict(v, tempo_min=0) for e, v in CFG.items()}, "aumenta"); m.reiniciar(0)
    for i, d in enumerate([10, 10, 10, 90, 10, 10]): m.processar(d, i)
    assert m.estado == OK

@teste("estados: validação de limites")
def _():
    assert estados.validar_limites(CFG, "aumenta") is None
    assert estados.validar_limites(CFG, "diminui") is not None
    ruim = json.loads(json.dumps(CFG)); ruim["ok"]["limite_cm"] = 1
    assert estados.validar_limites(ruim, "aumenta") is not None
    ruim = json.loads(json.dumps(CFG)); ruim["atencao"]["tempo_min"] = -1
    assert estados.validar_limites(ruim, "aumenta") is not None

@teste("estados: proxima_transicao informa a barra de progresso")
def _():
    m = MonitorPostura(CFG, "aumenta"); m.reiniciar(0)
    for i in range(10): m.processar(25, i)
    est, dec, nec = m.proxima_transicao(9)
    assert est == ATENCAO and nec == 30 and 8 <= dec <= 9

# --------------------------------------------------------------- ausência
from estados import AUSENTE

def rodar(m, d, de, ate, passo=0.2):
    """Alimenta o monitor com a distância d (número ou função do tempo) de 'de' até 'ate'."""
    mud = []; t = de
    while t < ate:
        r = m.processar(d(t) if callable(d) else d, t)
        if r: mud.append((round(t, 1), r))
        t += passo
    return mud

@teste("ausência: levantar (sensor mede a parede) vira Ausente, sem alarme")
def _():
    m = MonitorPostura(CFG, "aumenta"); m.reiniciar(0)
    rodar(m, 10, 0, 10)
    mud = rodar(m, 25, 10, 35)          # curvado 25 s: Atenção (30 s) ainda não
    assert mud == [], mud
    mud = rodar(m, 80, 35, 60)          # levantou: parede a 80 cm
    assert [e for _, e in mud] == [AUSENTE], mud
    assert 46 < mud[0][0] < 48, mud     # 12 s depois de levantar
    assert rodar(m, 80, 60, 400) == []  # fica Ausente sem disparar Correção
    mud = rodar(m, 10, 400, 410)        # voltou e sentou direito
    # 3 s de presença + ~0,4 s até a mediana das 5 leituras "virar"
    assert [e for _, e in mud] == [OK] and 402.8 < mud[0][0] < 404.2, mud

@teste("ausência: sem eco contínuo vira Ausente; sem eco isolado não atrapalha alerta")
def _():
    m = MonitorPostura(CFG, "aumenta"); m.reiniciar(0)
    rodar(m, 10, 0, 10)
    mud = rodar(m, lambda t: 0.0 if int(t * 5) % 5 == 0 else 25, 10, 50)  # 20% sem eco
    assert [e for _, e in mud] == [ATENCAO], mud
    mud = rodar(m, 0.0, 50, 70)
    assert [e for _, e in mud] == [AUSENTE] and 61.5 < mud[0][0] < 62.5, mud

@teste("ausência: encostado no sensor (< 2 cm, sem eco) não conta como ausente")
def _():
    m = MonitorPostura({"ok": {"limite_cm": 6, "tempo_min": 0}, "atencao": {"limite_cm": 9, "tempo_min": 0.5},
                        "correcao": {"limite_cm": 12, "tempo_min": 1}}, "aumenta"); m.reiniciar(0)
    rodar(m, 3, 0, 5)
    assert rodar(m, 0.0, 5, 60) == [] and m.estado == OK

@teste("ausência: direção 'diminui' (sensor no monitor) e detecção desligada")
def _():
    cfg = {"ok": {"limite_cm": 60, "tempo_min": 0}, "atencao": {"limite_cm": 50, "tempo_min": 0},
           "correcao": {"limite_cm": 40, "tempo_min": 0}}
    m = MonitorPostura(cfg, "diminui"); m.reiniciar(0)
    assert m.limite_ausencia == 85
    rodar(m, 65, 0, 5)
    assert [e for _, e in rodar(m, 200, 5, 20)] == [AUSENTE]
    m2 = MonitorPostura(CFG, "aumenta", {"ativa": False}); m2.reiniciar(0)
    assert [e for _, e in rodar(m2, 80, 0, 100)] == [ATENCAO, CORRECAO]  # comportamento antigo
    m.configurar(cfg, "diminui", {"ativa": False})
    assert m.estado == OK, "desligar com a pessoa ausente volta para OK"

@teste("ausência: barra de progresso mostra 'Ausente em…' e a volta")
def _():
    m = MonitorPostura(CFG, "aumenta"); m.reiniciar(0)
    rodar(m, 10, 0, 5); rodar(m, 80, 5, 10)
    est, dec, nec = m.proxima_transicao(10)
    assert est == AUSENTE and nec == 12 and 4.5 <= dec <= 5.1, (est, dec, nec)
    rodar(m, 80, 10, 20); rodar(m, 10, 20, 21.5)
    est, dec, nec = m.proxima_transicao(21.5)
    assert est == OK and nec == 3, (est, nec)
    assert estados.validar_ausencia({"tempo_min": 0}) and not estados.validar_ausencia({"tempo_min": 0.2})

# --------------------------------------------------------------- calibração
from calibracao import calcular_limites, resumir_medicao, ErroCalibracao, ruido_robusto
random.seed(1)
def amostras(m, s=0.3, n=40, invalidas=0):
    return [m + random.gauss(0, s) for _ in range(n)] + [0.0] * invalidas

@teste("calibração: sensor no encosto (aumenta)")
def _():
    r = calcular_limites(resumir_medicao(amostras(11, invalidas=2)), resumir_medicao(amostras(19.5)))
    L = r["limites"]
    assert r["direcao"] == "aumenta" and r["detectada"] and L["ok"] < L["atencao"] < L["correcao"], r

@teste("calibração: sensor no monitor (diminui)")
def _():
    r = calcular_limites(resumir_medicao(amostras(60)), resumir_medicao(amostras(48)))
    L = r["limites"]
    assert r["direcao"] == "diminui" and L["ok"] > L["atencao"] > L["correcao"], r
    cfg = {e: {"limite_cm": v, "tempo_min": 0.1} for e, v in L.items()}
    assert estados.validar_limites(cfg, "diminui") is None

@teste("calibração: pular postura curvada usa margem padrão")
def _():
    r = calcular_limites(resumir_medicao(amostras(11)), None, "aumenta")
    assert not r["detectada"] and r["avisos"]

@teste("calibração: limites nunca abaixo do ruído")
def _():
    r = calcular_limites(resumir_medicao(amostras(30, s=1.2)), resumir_medicao(amostras(40, s=1.2)))
    assert r["limites"]["ok"] - 30 >= 2.5 * r["ruido"] - 0.5, r

@teste("calibração: perto do limite do sensor (2 cm) é recusada com mensagem")
def _():
    try:
        calcular_limites(resumir_medicao(amostras(4, s=0.1)), resumir_medicao(amostras(2.5, s=0.1)))
        raise AssertionError("deveria recusar")
    except ErroCalibracao:
        pass

@teste("calibração: medições ruins são recusadas")
def _():
    for f in (lambda: resumir_medicao(amostras(11, s=3)),
              lambda: resumir_medicao(amostras(11, n=10, invalidas=20)),
              lambda: resumir_medicao([]),
              lambda: calcular_limites(resumir_medicao(amostras(11)), resumir_medicao(amostras(11.6)))):
        try:
            f(); raise AssertionError("deveria recusar")
        except ErroCalibracao:
            pass
    assert ruido_robusto([10, 10.1, 9.9, 10, 10.2, 9.8, 80]) < 0.5
    try:  # 60% parado + 40% em outra posição: MAD = 0, mas tem que recusar
        resumir_medicao([8.0] * 24 + [20.0] * 16); raise AssertionError("deveria recusar")
    except ErroCalibracao:
        pass
    # 1 ou 2 leituras absurdas no meio de uma medição boa continuam aceitas
    assert resumir_medicao(amostras(11, n=38) + [60.0, 3.0])["mediana"] < 11.5

# --------------------------------------------------------------- serial
import serial_handler as sh

@teste("serial: interpretar_linha")
def _():
    assert sh.interpretar_linha("DIST:23.4") == 23.4
    assert sh.interpretar_linha("DIST:x") is None and sh.interpretar_linha("OI") is None
    assert sh.interpretar_linha("DIST:0.0") == 0.0

@teste("serial: linha que chega cortada é remontada (não vira 2 cm)")
def _():
    class PortaFalsa:
        def __init__(self): self.pedacos = [b"DIST:2", b"3.4\r\n", b"", b"OLA\n", b"DIST:10.0\n"]
        def readline(self):
            if self.pedacos: return self.pedacos.pop(0)
            time.sleep(0.05); return b""
    g = sh.GerenciadorSerial(); parar = threading.Event()
    th = threading.Thread(target=g._ler, args=(PortaFalsa(), parar, threading.Event()), daemon=True)
    th.start(); time.sleep(0.3); parar.set(); th.join(1)
    ev = []
    while not g.eventos.empty(): ev.append(g.eventos.get())
    assert ev == [("dist", 23.4), ("rx", "OLA"), ("dist", 10.0)], ev

@teste("serial: cabo desconectado gera evento de erro")
def _():
    import serial
    class PortaQuebrada:
        def readline(self): raise serial.SerialException("dispositivo removido")
    g = sh.GerenciadorSerial(); parar = threading.Event()
    g._ler(PortaQuebrada(), parar, threading.Event())
    assert g.eventos.get_nowait()[0] == "erro"

@teste("serial: Arduino aparece antes da COM1 na lista de portas")
def _():
    class P:
        def __init__(s, d, desc, man=None): s.device, s.description, s.manufacturer = d, desc, man
    falsas = [P("COM1", "Porta de comunicação (COM1)", "(Tipos de porta padrão)"),
              P("COM7", "USB-SERIAL CH340 (COM7)", "wch.cn"), P("COM3", "Arduino Uno (COM3)", "Arduino LLC")]
    with mock.patch.object(sh.serial.tools.list_ports, "comports", return_value=falsas):
        assert sh.listar_portas() == ["COM3", "COM7", "COM1"], sh.listar_portas()

@teste("serial: comandos LED/BUZZ chegam no formato do protocolo")
def _():
    g = sh.GerenciadorSerial(); g.conectar(sh.PORTA_SIMULADOR)
    enviados = []
    g.simulador.write = lambda dados: enviados.append(dados) or len(dados)
    g.enviar_led(16, 185, 129); g.enviar_buzzer([150, 100.4, 150]); time.sleep(0.4)
    g.desconectar()
    assert enviados == [b"LED:16,185,129\n", b"BUZZ:150,100,150\n"], enviados
    assert g.enviar_led(1, 2, 3) is False  # sem conexão

# --------------------------------------------------------------- banco
import db as dbmod

@teste("banco: período que atravessa a hora é dividido corretamente")
def _():
    banco = dbmod.BancoHistorico(os.path.join(TMP, "t.db"))
    base = datetime.now().replace(hour=10, minute=50, second=0, microsecond=0)
    i1 = banco.iniciar_periodo(OK, base.timestamp()); banco.atualizar_duracao(i1, 20 * 60)
    i2 = banco.iniciar_periodo(ATENCAO, (base + timedelta(minutes=20)).timestamp()); banco.atualizar_duracao(i2, 90)
    d = banco.tempo_por_intervalo("hoje")
    assert abs(d["segundos"][OK][10] - 600) < 1 and abs(d["segundos"][OK][11] - 600) < 1
    assert abs(d["segundos"][ATENCAO][11] - 90) < 1
    assert abs(banco.tempo_por_intervalo("7d")["segundos"][OK][-1] - 1200) < 1
    assert len(banco.tempo_por_intervalo("30d")["rotulos"]) == 30
    banco.fechar()

@teste("banco: período sem duração (fechamento à força) vira 0 ao reabrir")
def _():
    caminho = os.path.join(TMP, "t2.db")
    b = dbmod.BancoHistorico(caminho); b.iniciar_periodo(OK, time.time()); b.fechar()
    b = dbmod.BancoHistorico(caminho)
    assert b.con.execute("SELECT duracao_s FROM historico").fetchone()[0] == 0
    b.fechar()

@teste("banco: período que começou ontem e entra em hoje")
def _():
    b = dbmod.BancoHistorico(os.path.join(TMP, "t3.db"))
    meia_noite = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    i = b.iniciar_periodo(CORRECAO, (meia_noite - timedelta(minutes=10)).timestamp())
    b.atualizar_duracao(i, 30 * 60)
    d = b.tempo_por_intervalo("hoje")
    assert abs(d["segundos"][CORRECAO][0] - 1200) < 1, d["segundos"][CORRECAO][0]
    b.fechar()

# --------------------------------------------------------------- config / utils
import config

@teste("config: salva, recarrega e mescla chaves novas")
def _():
    with mock.patch.object(config, "CAMINHO_CONFIG", os.path.join(TMP, "c.json")):
        c = config.carregar(); c["estados"]["ok"]["limite_cm"] = 33
        del c["calibracao"]
        assert config.salvar(c)
        c2 = config.carregar()
        assert c2["estados"]["ok"]["limite_cm"] == 33 and "calibracao" in c2
        assert not os.path.exists(config.CAMINHO_CONFIG + ".tmp")

@teste("config: arquivo corrompido não derruba o app")
def _():
    caminho = os.path.join(TMP, "ruim.json")
    for conteudo in ("{isso não é json", "[1, 2, 3]", '{"estados": [1]}'):
        with open(caminho, "w", encoding="utf-8") as f: f.write(conteudo)
        with mock.patch.object(config, "CAMINHO_CONFIG", caminho):
            c = config.carregar()
            assert isinstance(c["estados"], dict) and "ok" in c["estados"], conteudo
    with open(caminho, "w", encoding="utf-8") as f:
        f.write('{"ausencia": {"ativa": 0, "tempo_min": "x", "margem_cm": -5}}')
    with mock.patch.object(config, "CAMINHO_CONFIG", caminho):
        a = config.carregar()["ausencia"]
        assert a == {"ativa": False, "tempo_min": 0.2, "margem_cm": 25.0}, a

@teste("config: pasta sem permissão de escrita cai para %APPDATA%\\Aprumo")
def _():
    with mock.patch.object(config, "_pasta_gravavel", return_value=False), \
         mock.patch.dict(os.environ, {"APPDATA": TMP}):
        assert config._escolher_pasta_dados() == os.path.join(TMP, "Aprumo")

@teste("config: falha ao salvar não gera exceção")
def _():
    with mock.patch.object(config, "CAMINHO_CONFIG", os.path.join(TMP, "nao_existe", "x", "c.json")):
        assert config.salvar({"a": 1}) is False

from utils import hex_para_rgb, formatar_duracao, formatar_cronometro, ler_numero
@teste("utils: conversões")
def _():
    assert hex_para_rgb("#10B981") == (16, 185, 129)
    assert formatar_duracao(3725) == "1h 02min" and formatar_duracao(65) == "1min 05s" and formatar_duracao(None) == "—"
    assert formatar_cronometro(3725) == "1:02:05" and formatar_cronometro(-3) == "00:00"
    assert ler_numero("0,5") == 0.5 and ler_numero("abc") is None and ler_numero(" 12 ") == 12

# =============================================================== interface
config.CAMINHO_CONFIG = os.path.join(TMP, "config.json")
import ui, main as modulo_main
ui.BancoHistorico = lambda: dbmod.BancoHistorico(os.path.join(TMP, "ui.db"))
import assistente_calibracao as ac
ac.DURACAO_S = {"correta": 3, "curvada": 3}
ac.CONTAGEM_S = 1
from PIL import ImageGrab

erros_tk = []
app = ui.AppAprumo()
app.report_callback_exception = lambda *a: erros_tk.append("".join(traceback.format_exception(*a)))
app.attributes("-topmost", True)  # a captura de tela pega só o app

def captura(janela, nome):
    app.update()
    x, y = janela.winfo_rootx(), janela.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + janela.winfo_width(), y + janela.winfo_height())).save(os.path.join(OUT, nome))

def esperar(seg):
    fim = time.time() + seg
    while time.time() < fim:
        app.update(); time.sleep(0.02)

esperar(1)
mb = mock.patch.multiple(ui.messagebox, askyesno=mock.DEFAULT, showerror=mock.DEFAULT,
                         showwarning=mock.DEFAULT, showinfo=mock.DEFAULT)
caixas = mb.start()
caixas["askyesno"].return_value = False   # recusa a sugestão de calibrar por enquanto

@teste("UI: conectar sem porta aberta mostra dica do Monitor Serial")
def _():
    import serial
    with mock.patch.object(ui.GerenciadorSerial, "conectar",
                           side_effect=serial.SerialException("could not open port 'COM9': PermissionError(13, 'Acesso negado.')")):
        app.menu_porta.set("COM9"); app.conectar()
    msg = caixas["showerror"].call_args[0][1]
    assert "Monitor" in msg and not app.serial.conectado, msg

@teste("UI: Simulador conecta, monitora e sugere calibração na 1ª vez")
def _():
    app.configuracao["estados"]["atencao"]["tempo_min"] = 0.05
    app.configuracao["estados"]["correcao"]["tempo_min"] = 0.1
    app.aplicar_configuracao(); app.aba_config.carregar_valores()
    app.menu_porta.set("Simulador"); app.conectar()
    app.serial.simulador.distancia_alvo = 10
    esperar(2.5)
    assert app.monitorando and app.monitor.estado == OK
    assert caixas["askyesno"].called, "deveria sugerir calibração"

@teste("UI: Atenção e Correção disparam LED + buzzer certos")
def _():
    app.aba_status.slider_simulador.set(25); app.aba_status._mover_simulador(25)
    esperar(4.5); assert app.monitor.estado == ATENCAO, app.monitor.estado
    esperar(3.5); assert app.monitor.estado == CORRECAO, app.monitor.estado
    captura(app, "t_status_correcao.png")
    log = app.aba_status.log.get("1.0", "end")
    assert "LED:245,158,11" in log and "BUZZ:150,100,150" in log and "LED:239,68,68" in log and "BUZZ:400,150,400,150,400" in log, log[-600:]
    app.aba_status.slider_simulador.set(10); app.aba_status._mover_simulador(10)
    esperar(7); assert app.monitor.estado == OK

@teste("UI: levantar da cadeira vira Ausente (LED fraco, sem alarme) e volta")
def _():
    app.configuracao["ausencia"]["tempo_min"] = 0.05   # 3 s, para o teste ser rápido
    app.aplicar_configuracao()
    linhas_antes = len(app.aba_status.log.get("1.0", "end").splitlines())
    app.aba_status.slider_simulador.set(70); app.aba_status._mover_simulador(70)
    esperar(4.5)
    assert app.monitor.estado == AUSENTE, app.monitor.estado
    assert app.aba_status.lbl_estado.cget("text") == "Ausente"
    assert "alertas pausados" in app.aba_status.lbl_sinal.cget("text")
    captura(app, "t_status_ausente.png")
    esperar(3)  # continua longe: não pode virar Atenção/Correção
    novas = "\n".join(app.aba_status.log.get("1.0", "end").splitlines()[linhas_antes - 1:])
    assert "LED:20,20,20" in novas and "BUZZ" not in novas and "Atenção" not in novas, novas
    app.aba_status.slider_simulador.set(10); app.aba_status._mover_simulador(10)
    esperar(4.5)
    assert app.monitor.estado == OK, app.monitor.estado
    depois = app.aba_status.log.get("1.0", "end").split("LED:20,20,20")[-1]
    assert "LED:16,185,129" in depois and "BUZZ" not in depois, depois
    estados_db = [e for (e,) in app.db.con.execute("SELECT estado FROM historico ORDER BY id DESC LIMIT 2")]
    assert estados_db == [OK, AUSENTE], estados_db
    app.configuracao["ausencia"]["tempo_min"] = 0.2
    app.aplicar_configuracao(); app.aba_config.carregar_valores()

@teste("UI: Configurações liga/desliga a detecção de ausência")
def _():
    c = app.aba_config
    assert c.lbl_limite_ausencia.cget("text") == "45 (auto)", c.lbl_limite_ausencia.cget("text")
    c.chk_ausencia.deselect(); c._atualizar_campo_ausencia(); c.salvar_limites()
    assert app.configuracao["ausencia"]["ativa"] is False and not app.monitor.ausencia_ativa
    assert c.lbl_limite_ausencia.cget("text") == "desligado"
    c.chk_ausencia.select(); c._atualizar_campo_ausencia()
    c.entrada_tempo_ausencia.delete(0, "end"); c.entrada_tempo_ausencia.insert(0, "0")
    c.salvar_limites(); assert "Ausente" in c.lbl_aviso_limites.cget("text")
    c.entrada_tempo_ausencia.delete(0, "end"); c.entrada_tempo_ausencia.insert(0, "0,2")
    c.salvar_limites()
    assert app.configuracao["ausencia"] == {"ativa": True, "tempo_min": 0.2, "margem_cm": 25.0}
    assert app.monitor.ausencia_ativa and app.monitor.tempo_ausencia_s == 12

@teste("UI: Testar alerta e voltar à cor atual")
def _():
    app.abas.set("Configurações"); esperar(0.3)
    app.aba_config._testar_alerta(CORRECAO); esperar(3)
    log = app.aba_status.log.get("1.0", "end").strip().splitlines()
    assert "LED:16,185,129" in log[-1], log[-3:]

@teste("UI: salvar limites inválidos é bloqueado; válidos aplicam")
def _():
    c = app.aba_config
    c.entradas_limite["ok"].delete(0, "end"); c.entradas_limite["ok"].insert(0, "abc")
    c.salvar_limites(); assert "inválido" in c.lbl_aviso_limites.cget("text")
    c.entradas_limite["ok"].delete(0, "end"); c.entradas_limite["ok"].insert(0, "30")
    c.salvar_limites(); assert "Atenção" in c.lbl_aviso_limites.cget("text")
    c.entradas_limite["ok"].delete(0, "end"); c.entradas_limite["ok"].insert(0, "12,5")
    c.salvar_limites(); assert app.configuracao["estados"]["ok"]["limite_cm"] == 12.5
    assert app.monitor.limites["ok"] == 12.5

@teste("UI: gravador de ritmo grava, testa e salva")
def _():
    g = app.aba_config.gravador
    for dur, pausa in ((0.15, 0.1), (0.15, 0.1), (0.3, 0)):
        g._pressionar(); esperar(dur); g._soltar(); esperar(pausa)
    esperar(1.8)
    assert len(g.intervalos) == 5 and not g._gravando, g.intervalos
    g._testar_arduino(); esperar(0.4)
    assert "BUZZ:" + ",".join(map(str, g.intervalos)) in app.aba_status.log.get("1.0", "end")
    g.entrada_nome.insert(0, "(sem som)"); g.seletor_estado.set("Correção"); g._salvar()
    assert "(sem som)" not in app.configuracao["padroes"]
    g.entrada_nome.delete(0, "end"); g.entrada_nome.insert(0, "Teste"); g._salvar(); esperar(0.3)
    assert app.configuracao["buzzer"]["correcao"] == "Teste" and "Teste" in app.configuracao["padroes"]
    captura(app, "t_config.png")

@teste("UI: excluir padrão em uso deixa o estado sem som")
def _():
    caixas["askyesno"].return_value = True
    app.aba_config._excluir_padrao("Teste")
    assert app.configuracao["buzzer"]["correcao"] is None
    app.aba_config._associar(CORRECAO, "Alarme")
    assert app.configuracao["buzzer"]["correcao"] == "Alarme"
    caixas["askyesno"].return_value = False

@teste("UI: histórico mostra resumo, gráfico e tabela")
def _():
    app.abas.set("Histórico"); app._ao_trocar_aba(); esperar(0.8)
    h = app.aba_historico
    assert h.cartoes["atencao"].cget("text") != "—" and len(h.tabela.get_children()) >= 4
    assert "(atual)" in str(h.tabela.item(h.tabela.get_children()[0])["values"])
    for p in ("Últimos 7 dias", "Últimos 30 dias", "Hoje (por hora)"):
        h.seletor_periodo.set(p); h.atualizar(); esperar(0.2)
    captura(app, "t_historico.png")

@teste("UI: calibração completa pausa o monitor e aplica limites")
def _():
    app.abas.set("Status")
    app.serial.simulador.distancia_alvo = 11
    app.abrir_calibracao(); a = app.assistente
    assert a is not None and app.aba_status.lbl_estado.cget("text") == "Calibrando…"
    a.attributes("-topmost", True)
    esperar(1.5); captura(a, "t_cal_intro.png")
    a.btn_principal.invoke(); esperar(0.3); a.btn_principal.invoke()
    esperar(5)
    assert a.etapa == "curvada" and "correta" in a.medicoes, (a.fase, a.etapa)
    app.serial.simulador.distancia_alvo = 21; esperar(1)
    a.btn_principal.invoke(); esperar(5)
    assert a.fase == "resultado", a.fase
    assert app.monitor.estado == OK, "monitor mudou durante a calibração"
    app.serial.simulador.distancia_alvo = 16; esperar(1.2)
    captura(a, "t_cal_resultado.png")
    res = a.resultado
    a.btn_principal.invoke(); esperar(0.5)
    assert app.assistente is None
    assert app.configuracao["estados"]["correcao"]["limite_cm"] == res["limites"]["correcao"]
    assert app.configuracao["calibracao"]["direcao"] == "aumenta"
    assert app.aba_config.entradas_limite["ok"].get() == f"{res['limites']['ok']:g}"
    assert app.aba_status.lbl_estado.cget("text") != "Calibrando…"
    with open(config.CAMINHO_CONFIG, encoding="utf-8") as f:
        assert json.load(f)["calibracao"]["base_cm"] == round(res["base"], 1)

@teste("UI: calibração — cancelar medição, pular curvada e fechar no X")
def _():
    app.serial.simulador.distancia_alvo = 11
    app.abrir_calibracao(); a = app.assistente; esperar(1.2)
    a.btn_principal.invoke(); esperar(0.3); a.btn_principal.invoke(); esperar(1.5)
    a.btn_secundario.invoke()  # cancelar medição (LED azul precisa voltar)
    assert a.fase == "preparar"
    assert "LED:37,99,235" in app.aba_status.log.get("1.0", "end")
    a.btn_principal.invoke(); esperar(5)
    a.btn_secundario.invoke()  # pular curvada
    assert a.fase == "resultado" and not a.resultado["detectada"]
    a.cancelar(); esperar(0.3)
    assert app.assistente is None
    assert app.aba_status.log.get("1.0", "end").strip().splitlines()[-1].endswith("LED:16,185,129")

@teste("UI: medição com a pessoa se mexendo pede para repetir")
def _():
    app.abrir_calibracao(); a = app.assistente; esperar(1.2)
    a.btn_principal.invoke(); esperar(0.3); a.btn_principal.invoke()
    fim = time.time() + 4.5; i = 0
    while time.time() < fim:   # 60% do tempo parado, 40% se mexendo
        app.serial.simulador.distancia_alvo = [8, 8, 8, 20, 20][i % 5]; i += 1; esperar(0.2)
    assert a.etapa == "correta" and "variou demais" in a.lbl_aviso.cget("text"), a.lbl_aviso.cget("text")
    a.cancelar(); esperar(0.2)

@teste("UI: desconectar com a calibração aberta fecha tudo sem erro")
def _():
    app.serial.simulador.distancia_alvo = 11
    app.abrir_calibracao(); esperar(0.5)
    app.desconectar(); esperar(0.3)
    assert app.assistente is None and not app.serial.conectado

@teste("UI: calibrar sem conexão mostra aviso")
def _():
    app.abrir_calibracao()
    assert app.assistente is None and caixas["showinfo"].called

@teste("UI: tamanho da janela cabe em notebook 1366x768")
def _():
    with mock.patch.object(app, "winfo_screenwidth", return_value=1366), \
         mock.patch.object(app, "winfo_screenheight", return_value=768):
        app._ajustar_tamanho_a_tela(1200, 780, 1060, 700)
    esperar(0.5)
    assert app.winfo_height() <= 768 - 80, app.winfo_height()
    app.menu_porta.set("Simulador"); app.conectar(); esperar(1.5)
    captura(app, "t_status_pequeno.png")
    app.desconectar()

@teste("main: erros são registrados em arquivo")
def _():
    with mock.patch.object(modulo_main, "CAMINHO_LOG", os.path.join(TMP, "erros.log")):
        modulo_main.registrar_erro("Traceback: teste\n")
        assert "teste" in open(modulo_main.CAMINHO_LOG, encoding="utf-8").read()

@teste("UI: laços continuam vivos após um erro interno")
def _():
    original = app.aba_status.atualizar_periodico
    app.aba_status.atualizar_periodico = mock.Mock(side_effect=RuntimeError("erro simulado"))
    esperar(0.6)
    app.aba_status.atualizar_periodico = original
    chamadas_antes = len(erros_tk)
    esperar(0.6)
    assert chamadas_antes >= 1 and len(erros_tk) == chamadas_antes
    del erros_tk[:]  # erros esperados

app.ao_fechar()
mb.stop()

print()
for status, nome, det in resultados:
    print(f"[{status:6}] {nome}")
    if det: print(det)
print(f"\n{sum(s == 'OK' for s, _, _ in resultados)}/{len(resultados)} testes OK")
print("ERROS NA INTERFACE:", erros_tk if erros_tk else "nenhum")
