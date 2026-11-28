# Aprumo — Monitor de Postura

Software de gerenciamento do Aprumo. O Arduino mede a distância com um sensor
ultrassônico HC-SR04 e envia para o PC. O programa em Python decide se a postura
está boa e manda o Arduino acender o LED RGB e tocar o buzzer.

## Como rodar

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
python main.py
```

Sem o Arduino em mãos? Escolha a porta **Simulador** e clique em **Conectar**.
Um controle deslizante aparece na aba Status para simular a distância do usuário.

**Executável:** `gerar_exe.bat` cria `dist\Aprumo.exe`, que roda sem Python. Os
arquivos `config.json` e `aprumo.db` ficam ao lado do `.exe`. Se essa pasta não
aceitar gravação, eles vão para `%APPDATA%\Aprumo`.

**Testes automáticos:** rode `.venv\Scripts\python.exe testes\teste_completo.py`.
São 49 testes, cobrindo lógica, ausência, serial, banco, configuração,
interface e calibração. Os dados reais não são tocados. Para o teste manual com o Arduino,
use o [ROTEIRO_DE_TESTE.md](ROTEIRO_DE_TESTE.md).

**Deu erro?** Os detalhes ficam em `aprumo_erros.log`, na mesma pasta do
`config.json`.

## Protocolo serial (9600 baud)

| Direção        | Mensagem              | Significado                                         |
|----------------|-----------------------|-----------------------------------------------------|
| Arduino → PC   | `DIST:23.4\n`         | distância em cm, a cada ~200 ms                     |
| PC → Arduino   | `LED:r,g,b\n`         | cor do LED RGB (0–255)                              |
| PC → Arduino   | `BUZZ:d1,d2,d3...\n`  | ms ligado, desligado, ligado... (sempre começa ligado) |

A pasta `arduino/aprumo_arduino/` tem um firmware **de referência** que segue esse
protocolo (ajustem os pinos para a montagem do grupo).

> Ao abrir a porta, o Arduino reinicia. O programa espera a primeira leitura
> (ou 2 s) antes de enviar comandos, para que nenhum se perca.

## Estrutura

| Arquivo                 | Responsabilidade                                              |
|-------------------------|---------------------------------------------------------------|
| `main.py`               | ponto de entrada                                              |
| `ui.py`                 | janela principal: cabeçalho de conexão e integração das peças |
| `aba_status.py`         | aba Status — estado, distância, gráfico ao vivo, log serial   |
| `aba_configuracoes.py`  | aba Configurações — limites, alertas, padrões salvos          |
| `gravador_ritmo.py`     | gravador de ritmo por toque                                   |
| `aba_historico.py`      | aba Histórico — resumo, gráfico de barras, tabela             |
| `estados.py`            | lógica dos estados (Postura OK / Atenção / Correção / Ausente) |
| `calibracao.py`         | cálculo da calibração inteligente (direção e limites)         |
| `assistente_calibracao.py` | janela da calibração passo a passo                         |
| `testes/teste_completo.py` | bateria de testes automáticos (usa o Simulador)            |
| `serial_handler.py`     | leitura/escrita serial em threads + Simulador                 |
| `db.py`                 | histórico em SQLite (`aprumo.db`)                             |
| `config.py`             | configurações em `config.json`                                |
| `tema.py`               | paleta de marca Aprumo                                        |

## Como funcionam os estados

Cada estado tem um **limite (cm)** e um **tempo (min)**. O estado só muda quando a
condição dele se mantém, sem interrupção, pelo tempo definido. Isso evita alertas
quando a pessoa só se mexe por um instante.

Com a direção **"Aumenta"** (sensor no encosto da cadeira):

| Estado      | Condição            | Exemplo padrão     |
|-------------|---------------------|--------------------|
| Postura OK  | distância ≤ limite  | ≤ 12 cm por 0,1 min |
| Atenção     | distância > limite  | > 15 cm por 0,5 min |
| Correção    | distância > limite  | > 20 cm por 1 min   |

Com **"Diminui"** (sensor no monitor, o rosto se aproxima ao curvar), as
comparações se invertem. Entre o limite de OK e o de Atenção fica uma **zona de
tolerância** onde o estado não muda. Se mais de uma condição for cumprida, vale a
prioridade Correção > Atenção > OK. As leituras passam por uma mediana das 5
últimas para filtrar ruído, e valores fora de 2–400 cm são descartados.

Ao entrar em um estado, o programa envia `LED:` com a cor do estado e, para
Atenção e Correção, o `BUZZ:` do padrão associado.

### Ausente (pessoa levantou)

Quando a pessoa sai da cadeira, o sensor passa a medir a parede ou a mesa, ou
fica sem eco (`DIST:0.0`). Sem tratamento, isso viraria Correção com alarme.
Por isso existe um quarto estado, **Ausente**:

- **Quando entra:** a distância passa do **maior limite + 25 cm** (com os
  padrões, 45 cm), ou o sensor fica sem eco. Isso precisa durar o tempo de
  Ausente (padrão: 0,2 min = 12 s).
- **O que acontece:** os alertas param, o LED fica branco bem fraco e a barra
  mostra "→ Ausente em…".
- **Quando sai:** a pessoa fica de volta na frente do sensor por 3 s. O estado
  recomeça em Postura OK, como ao conectar.
- **Histórico:** o tempo Ausente aparece na tabela, mas não entra em "Tempo
  monitorado" nem no gráfico.
- **O que não conta como ausência:**
  - Uma leitura sem eco isolada (comum no HC-SR04) não zera um alerta que já
    está contando.
  - Se a última distância boa era menor que 6 cm, a pessoa está encostada no
    sensor, não ausente.
- **Configurar:** a linha Ausente na tabela de Configurações liga, desliga e
  define o tempo. A margem de 25 cm fica no `config.json` (`ausencia.margem_cm`).

## Calibração inteligente

Em vez de digitar os limites, o usuário clica em **Calibrar postura** (no topo da
janela) e mostra ao sensor duas posturas. Na primeira conexão sem calibração, o
app oferece calibrar sozinho.

1. **Postura correta:** contagem 3-2-1, depois 8 s de medição. O LED fica azul
   enquanto mede, e um bipe avisa quando termina.
2. **Postura curvada:** 6 s de medição (esta etapa pode ser pulada).
3. **Resultado:** uma régua colorida mostra os limites calculados, com um
   marcador ao vivo para testar antes de aplicar.

Como o cálculo funciona (`calibracao.py`):

- **Medição:** o valor de cada postura é a **mediana** das leituras. O ruído é
  medido pelo MAD (desvio absoluto mediano), que não é afetado por leituras
  absurdas isoladas.
- **Medição recusada:** o app pede para repetir se mais de 40% das leituras
  forem inválidas, ou se a pessoa se mexer. Conta como "se mexeu" um ruído
  acima de 1,5 cm ou menos de 75% das leituras perto da mediana.
- **Direção:** é detectada automaticamente. Se a distância aumenta ao curvar,
  o sensor está no encosto; se diminui, está no monitor.
- **Limites:** são proporcionais à diferença entre as duas posturas:
  - OK até 25% dessa diferença;
  - Atenção a partir de 50%;
  - Correção a partir de 85%.

  O limite de OK nunca fica abaixo de 2,5× o ruído do sensor.
- **Posturas iguais demais:** se a diferença entre elas for menor que 2 cm, o
  sensor não está vendo o movimento e o app pede para reposicioná-lo.
- **Durante a calibração:** o monitoramento fica pausado. Os tempos de cada
  estado não são alterados.

## Gravador de ritmo

Na aba Configurações, pressione e segure o botão **TOQUE AQUI** (ou a barra de
espaço) no ritmo desejado: segurar = buzzer ligado, soltar = silêncio. Os
intervalos entre cada pressionar/soltar viram a lista do comando `BUZZ:`.
A gravação termina após 1,5 s sem toques (máximo de 10 toques, trechos entre
30 ms e 3 s). Dá para **testar no Arduino** (e, no Windows, ouvir no PC) antes
de salvar e associar o padrão a Atenção ou Correção.

## Histórico

Cada mudança de estado vira uma linha na tabela `historico` do `aprumo.db`
(`inicio`, `estado`, `duracao_s`). A duração do estado atual é salva a cada 15 s.
A aba Histórico mostra o tempo em cada estado por hora (hoje) ou por dia (7/30
dias), um resumo e a tabela das mudanças.
