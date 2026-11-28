# Roteiro de teste — Aprumo com o Arduino real

Siga na ordem. Cada passo diz o que deve acontecer. Se algo der diferente, veja a
coluna "Se der errado".

**Já verificado automaticamente:** 49 testes passaram com o Simulador, e o `.exe`
abre e fecha normalmente. **O que falta é o hardware real:** sensor, LED, buzzer e
porta COM. Para repetir os testes automáticos:

```bash
.venv\Scripts\python.exe testes\teste_completo.py
```

---

## 1. Arduino sozinho (IDE do Arduino)

| # | Faça | Deve acontecer | Se der errado |
|---|------|----------------|---------------|
| 1.1 | Confira os pinos no topo do `.ino`: TRIG 7, ECHO 4, LED R/G/B 5/6/9, buzzer 8 | Iguais à montagem | Mude as constantes `PINO_...` |
| 1.2 | Envie o `.ino` para a placa | "Carregado" sem erro | Escolha a placa e a porta certas em Ferramentas |
| 1.3 | Abra o Monitor Serial a 9600 baud | Linhas `DIST:xx.x` a cada ~0,2 s | Baud diferente de 9600, ou TRIG/ECHO trocados |
| 1.4 | Aproxime e afaste a mão do sensor | O número acompanha o movimento | `DIST:0.0` direto = sem eco: confira VCC 5 V, GND e a fiação do ECHO |
| 1.5 | No Monitor, mude o final de linha (menu ao lado do baud) para **"Nova linha"**. Depois envie `LED:255,0,0`, `LED:0,255,0` e `LED:0,0,255` | O LED fica vermelho, verde e azul | Nada acontece: o final de linha está em "Sem final de linha". Cores invertidas ou LED aceso no `0,0,0`: troque `LED_ANODO_COMUM` para `true` |
| 1.6 | Envie `BUZZ:150,100,150` | Dois bipes curtos | Um clique só ou nenhum som: buzzer passivo, troque `BUZZER_PASSIVO` para `true` |
| 1.7 | **Feche o Monitor Serial** | — | Se ficar aberto, o Aprumo não consegue usar a porta |

## 2. Conexão no Aprumo

| # | Faça | Deve acontecer | Se der errado |
|---|------|----------------|---------------|
| 2.1 | Abra o `dist\Aprumo.exe` ou rode `python main.py` | A janela abre | Veja o `aprumo_erros.log` |
| 2.2 | Clique em ⟳. A porta do Arduino deve aparecer **antes** da COM1 | Ex.: COM3 selecionada | A COM1 é a porta da placa-mãe, não é o Arduino |
| 2.3 | Clique em Conectar | "● Conectado · COMx". Após ~2 s, a distância aparece | "Acesso negado" = o Monitor Serial ainda está aberto |
| 2.4 | Olhe o log no rodapé da aba Status | `→ LED:16,185,129`, e o LED físico fica verde | O LED não acende, mas o log mostra o comando: volte ao passo 1.5 |
| 2.5 | Aparece a pergunta "Quer calibrar agora?" (só na 1ª vez) | — | Responda Sim e siga para a parte 3 |

## 3. Calibração (botão verde "Calibrar postura")

| # | Faça | Deve acontecer | Se der errado |
|---|------|----------------|---------------|
| 3.1 | Sente na posição de uso e veja o número ao vivo | "● Estável" em verde | "Instável": prenda melhor o sensor, sem balançar |
| 3.2 | Começar → sente reto → Medir | Contagem 3-2-1, LED **azul** por 8 s, bipe no fim | Pedido para repetir: fique parado durante a medição |
| 3.3 | Curve-se como de costume → Medir | LED azul, bipe, depois a tela de resultado | "Quase a mesma distância": o sensor não vê o movimento, reposicione |
| 3.4 | Na régua, mexa-se e veja a bolinha branca andar | Reto = verde; curvado = vermelho | Direção errada: confira onde está o sensor |
| 3.5 | Aplicar calibração | O LED volta à cor do estado. Os limites mudam em Configurações | — |

## 4. Alertas no dia a dia

Com os tempos padrão, Atenção aparece após 30 s curvado e Correção após 1 min.
Para testar rápido, mude o Tempo para `0,1` (6 s) em Configurações e clique em
Salvar limites.

| # | Faça | Deve acontecer |
|---|------|----------------|
| 4.1 | Fique curvado | A barra "Próxima mudança" enche, depois Atenção: LED âmbar e bipe duplo |
| 4.2 | Continue curvado | Correção: LED vermelho e alarme de 3 bipes |
| 4.3 | Volte à postura correta | Após ~6 s, Postura OK com LED verde, sem som |
| 4.4 | Configurações → Testar (em cada estado) | LED e buzzer do estado. Após 2,5 s, o LED volta à cor atual |
| 4.5 | Grave um ritmo no "TOQUE AQUI" → Testar no Arduino → Salvar | O buzzer toca o ritmo e o padrão aparece na lista |
| 4.6 | Aba Histórico | As mudanças aparecem na tabela e no gráfico |
| 4.7 | Levante da cadeira e afaste-se | "→ Ausente em…" na barra. Após 12 s: selo cinza **Ausente**, LED branco fraco, sem bipe. Olhe no log qual distância o sensor mede com a cadeira vazia |
| 4.8 | Fique longe por mais de 1 min | Continua Ausente, sem Atenção nem Correção |
| 4.9 | Sente de novo direito | Após ~3 s, Postura OK com LED verde |

**Se o 4.7 não virar Ausente:** com a cadeira vazia, o sensor mede menos que o
limite (Configurações → linha Ausente, ex.: 45 cm). Isso acontece, por exemplo,
quando a mesa fica perto. Diminua `ausencia.margem_cm` no `config.json`, com o
app fechado. Deixe a margem maior que o quanto você se curva.

## 5. Situações de erro (para não ser pego de surpresa)

| # | Faça | Deve acontecer |
|---|------|----------------|
| 5.1 | Puxe o cabo USB com o app conectado | Aviso "Conexão perdida" e o app desconecta sem travar |
| 5.2 | Recoloque o cabo → ⟳ → Conectar | Volta a funcionar |
| 5.3 | Feche o app e abra de novo | Os limites e o histórico continuam lá |

---

## Comportamentos conhecidos (não são bugs)

- **Ao voltar do Ausente, o estado é sempre Postura OK:** se você sentar
  curvado, o alerta vem depois do tempo normal de Atenção, não na hora.
- **Arduino reinicia ao conectar:** isso é normal. O app espera até 2 s antes de
  enviar o primeiro comando.
- **Correção → OK:** a volta passa por Atenção quando a distância cai na faixa
  de Atenção. Se cair direto na faixa de OK, vai direto para OK após 6 s.
