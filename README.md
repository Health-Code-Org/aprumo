<p align="center">
  <img src="./materiais-originais/joao-identidade-visual/aprumo.png" alt="Logo Aprumo" width="420">
</p>

<h1 align="center">Aprumo — Ergonomia e Postura</h1>

<p align="center">
  Monitor de postura com Arduino que alerta o usuário, em tempo real, quando ele permanece em postura inadequada por tempo prolongado diante da tela, na bancada de estudo ou trabalho.
</p>

<p align="center">
  <a href="#5-demonstração-em-vídeo">▶ Vídeo</a> ·
  <a href="./apresentacao/PITCH_APRUMO.md">Pitch completo</a> ·
  <a href="./software/">Software</a> ·
  <a href="./software/arduino/aprumo_arduino/aprumo_arduino.ino">Firmware</a> ·
  <a href="https://github.com/Health-Code-Org/aprumo/releases">Baixar o Aprumo.exe</a>
</p>

---

## Sumário

- [Sobre o projeto](#sobre-o-projeto)
- [1. O problema](#1-o-problema)
- [2. A solução](#2-a-solução)
- [3. Identidade visual](#3-identidade-visual)
- [4. Pitch](#4-pitch)
- [5. Demonstração em vídeo](#5-demonstração-em-vídeo)
- [6. Software de gerenciamento](#6-software-de-gerenciamento)
- [7. Hardware e firmware](#7-hardware-e-firmware)
- [8. Equipe e divisão de tarefas](#8-equipe-e-divisão-de-tarefas)
- [9. Status dos checkpoints](#9-status-dos-checkpoints)
- [Estrutura do repositório](#estrutura-do-repositório)

---

## Sobre o projeto

Nosso projeto se chama **Aprumo**, um monitor de postura desenvolvido para ajudar a prevenir problemas de saúde causados pela má postura durante longos períodos sentados, seja estudando ou trabalhando. Muitas pessoas, principalmente estudantes e profissionais que passam horas em frente ao computador, acabam ficando curvadas e podem desenvolver dores nas costas e no pescoço.

Pensando nisso, desenvolvemos um sistema que une **software de gerenciamento** a um **Arduino equipado com sensor de distância**, capaz de identificar quando a pessoa permanece fora da postura correta por um período prolongado. Os tempos e as distâncias são configuráveis e calibrados para cada pessoa. Quando isso acontece, o sistema emite um alerta luminoso e sonoro para lembrá-la de corrigir a postura. Nosso objetivo é incentivar hábitos mais saudáveis, promover o bem-estar e ajudar na prevenção de problemas relacionados à postura.

## 1. O problema

Passar muitas horas sentado, em má postura, estudando ou programando, está associado a dores lombares e cervicais e a lesões por esforço repetitivo (LER/DORT). O problema é silencioso: a pessoa raramente percebe quando a postura piora, e a dor só aparece depois, quando o dano já está instalado.

A dimensão do problema é expressiva. Segundo a PNS 2019, do IBGE, cerca de 21,6% dos adultos brasileiros (34,3 milhões de pessoas) relataram problema crônico de coluna. No mundo do trabalho, dados preliminares do INSS indicam que, em 2017, ao menos 22.029 trabalhadores ficaram mais de 15 dias afastados por LER/DORT, o equivalente a 11,19% dos benefícios concedidos por adoecimento no trabalho naquele ano.

O projeto foca em um recorte específico: a postura durante o uso prolongado do computador em mesas de estudo e de trabalho, e a falta de um aviso em tempo real que ajude a corrigi-la antes que a dor se instale.

**Público-alvo:** estudantes, profissionais de escritório e de tecnologia, e pessoas em home office. O contexto é a mesa de estudo ou de trabalho, em casa, em universidades e em escritórios, onde se passa grande parte do dia sentado diante do computador.

**Bases de dados públicas:**

- **IBGE, [Pesquisa Nacional de Saúde (PNS)](https://www.ibge.gov.br/estatisticas/sociais/saude/9160-pesquisa-nacional-de-saude):** prevalência de problema crônico de coluna na população adulta, usada para dimensionar o problema e justificar o público.
- **Ministério da Saúde, [SINAN/DATASUS](https://datasus.saude.gov.br/informacoes-de-saude-tabnet/):** notificações de agravos relacionados ao trabalho, incluindo LER/DORT; fonte de consulta para aprofundar a análise da ocorrência de lesões ligadas à postura e ao esforço repetitivo.
- **[Observatório de Segurança e Saúde no Trabalho (SmartLab)](https://observatoriosst.mpt.mp.br):** dados sobre afastamentos e doenças do trabalho, incluindo as osteomusculares; fonte de consulta para aprofundar o impacto no mundo do trabalho.
- **Previdência Social (INSS), [dados abertos](https://dadosabertos.inss.gov.br):** benefícios concedidos por doenças do sistema osteomuscular, usados para mostrar o custo social e econômico do problema.

📎 Material original: [`materiais-originais/sabrina-descricao-problema/`](./materiais-originais/sabrina-descricao-problema/)

## 2. A solução

Para enfrentar esse problema, o Aprumo combina um sensor de distância, que monitora a posição da pessoa em relação à tela, com um software de gerenciamento que registra esses dados ao longo do tempo. Quando a pessoa permanece em postura inadequada por tempo prolongado, o sistema emite alertas de luz e som para incentivar a correção da postura antes que surjam dores. O histórico registrado ajuda a acompanhar os hábitos e a estimular pausas durante o dia.

**Na prática:** o sensor fica preso em cima da tela e mede a distância até o usuário cinco vezes por segundo. O Arduino envia essas medidas pela USB ao software, que decide se a postura está **OK**, em **Atenção** ou em **Correção** e devolve ao Arduino a cor do LED e o som do buzzer. Veja os detalhes em [6. Software de gerenciamento](#6-software-de-gerenciamento) e [7. Hardware e firmware](#7-hardware-e-firmware).

**Componentes essenciais:**
- Arduino Uno R3 ou Nano V3
- Sensor de distância: **HC-SR04** (ultrassônico), usado no protótipo; o VL53L0X (laser ToF) é uma alternativa
- LED RGB com resistores
- Buzzer de 5V
- Cabo USB
- Protoboard e jumpers

**Componentes opcionais:**
- Botão para calibração
- Display OLED para exibir informações
- Sensor MPU-6050 para identificar inclinações
- Caixa de proteção para organizar os componentes

**Por que essas escolhas:** o Arduino e os sensores foram escolhidos pelo baixo custo e pela facilidade de montagem. O sensor de distância identifica quando a pessoa sai da postura correta, enquanto o LED e o buzzer emitem alertas para corrigi-la. A protoboard e os jumpers facilitam as conexões e os testes. Já os componentes opcionais permitem aprimorar o projeto, adicionando informações visuais e uma análise mais completa da inclinação corporal.

📎 Material original: [`materiais-originais/dyovanna-proposta-solucao/`](./materiais-originais/dyovanna-proposta-solucao/)

## 3. Identidade visual

<p align="center">
  <img src="./materiais-originais/joao-identidade-visual/aprumo.png" alt="Logo Aprumo" width="280">
</p>

**Paleta de cores**

| Cor | Hex | Uso |
|---|---|---|
| Verde Menta | `#34D399` | Marca — detalhes, gradiente do logo |
| Verde Aprumo | `#10B981` | Marca — cor principal / wordmark |
| Azul Vibrante | `#2563EB` | Marca — destaques, cor secundária |
| Azul Profundo | `#0F2C59` | Marca — texto "aprumo", títulos |

**Cores de status da aplicação** (usadas no software e no LED do dispositivo, não na marca):

| Status | Hex | Significado |
|---|---|---|
| Postura OK | `#10B981` | Coluna alinhada |
| Atenção | `#F59E0B` | Início de curvatura |
| Correção | `#EF4444` | Postura incorreta |

**Tipografia oficial**

| Uso | Fonte |
|---|---|
| Logotipo | Garet Bold |
| Títulos | Inter SemiBold |
| Texto geral | Inter Regular |

📎 Material original: [`materiais-originais/joao-identidade-visual/`](./materiais-originais/joao-identidade-visual/)

## 4. Pitch

O Aprumo é um monitor de postura com Arduino e sensor de distância. Ele detecta quando a pessoa sai da postura correta e continua assim, e avisa na hora, com luz e som, para que ela corrija a postura antes que a dor apareça.

**Relevância.** A má postura diante do computador é silenciosa: a dor só aparece quando o dano já está instalado. Segundo a PNS 2019 (IBGE), 21,6% dos adultos brasileiros, cerca de 34,3 milhões de pessoas, relatam problema crônico de coluna. Em 2017, ao menos 22.029 trabalhadores ficaram afastados por mais de 15 dias por LER/DORT (dados preliminares do INSS).

**Como funciona.** Um sensor HC-SR04 em cima da tela acompanha a posição do usuário. Se a postura ruim continua por 30 s, o estado vira **Atenção** (LED âmbar e bipe duplo); se continua por 1 min, vira **Correção** (LED vermelho e alarme). Esses são os tempos padrão, ajustáveis. O software registra tudo para acompanhar os hábitos.

**Diferencial.** Lembretes comuns de pausa tocam em horários fixos, mesmo com a postura boa, e acabam ignorados. O Aprumo alerta apenas quando detecta a postura inadequada, no momento exato do erro, o que torna o aviso relevante e mais eficaz.

- **Prevenção, não tratamento:** corrige o hábito antes que a dor se instale.
- **Não depende de força de vontade:** o sistema monitora por você.
- **Calibrado para cada pessoa:** o usuário mostra a postura correta e a curvada, e o software calcula os limites.
- **Sem alarme falso:** ignora movimentos rápidos e pausa os alertas quando a pessoa levanta da cadeira.
- **Histórico de dados:** mostra os padrões de postura ao longo do tempo.
- **Baixo custo e fácil de montar:** Arduino e componentes acessíveis.
- **Evolutivo:** aceita display OLED, sensor MPU-6050 e botão físico de calibração.

> O Aprumo transforma um hábito invisível em algo que a pessoa pode perceber, acompanhar e melhorar, prevenindo problemas de postura antes que eles comecem.

📄 **Pitch completo**, com versão de 30 segundos e roteiro de fala: [`apresentacao/PITCH_APRUMO.md`](./apresentacao/PITCH_APRUMO.md)

📎 Material original: [`materiais-originais/leandro-pitch-inicial/`](./materiais-originais/leandro-pitch-inicial/)

## 5. Demonstração em vídeo

O dispositivo funcionando de ponta a ponta, com o software de gerenciamento intermediando o sensor e os alertas em tempo real.

<!-- VIDEO_AQUI: para o vídeo tocar dentro desta página, edite este README no GitHub
     e arraste o arquivo demonstracao-aprumo-player.mp4 para esta linha. -->

<p align="center">
  <a href="./apresentacao/demonstracao-aprumo.mp4">
    <img src="./apresentacao/capa-video.jpg" alt="Vídeo de demonstração do Aprumo" width="420">
  </a>
  <br>
  <a href="./apresentacao/demonstracao-aprumo.mp4"><strong>▶ Assistir ao vídeo (2 min 19 s)</strong></a>
</p>

**O que aparece no vídeo:**

**Montagem:** o sensor HC-SR04 fica preso em cima da tela do notebook, apontado para o usuário, com o Arduino, a protoboard, o LED RGB e o buzzer ao lado.

1. **Calibração:** o usuário senta na postura correta e o software mede. Em seguida, ele mostra uma postura incorreta e a calibração é aplicada.
2. **Monitoramento:** com a postura correta, o estado fica em Postura OK, com a distância e o gráfico ao vivo.
3. **Alertas:** mantendo a postura incorreta, o software passa para **Atenção** (laranja) e depois para **Correção** (vermelho). O LED e o buzzer do Arduino acompanham, e o log mostra os comandos enviados.
4. **Personalização:** na aba Configurações, o gravador de ritmo ("TOQUE AQUI") ajusta os toques do buzzer, e cada alerta recebe o seu padrão.

## 6. Software de gerenciamento

O software roda no computador, recebe as medidas do Arduino, decide o estado da postura e comanda o LED e o buzzer. Ele foi feito em Python, com as cores da identidade visual.

```
 Sensor HC-SR04 ──► Arduino ──USB──► Software no PC ──USB──► Arduino ──► LED RGB + buzzer
  (distância)      (DIST:23.4)      (decide o estado)        (LED:… / BUZZ:…)
```

**As 3 abas:**

| Aba | O que mostra |
|---|---|
| **Status** | Estado atual, distância e gráfico ao vivo, barra "Próxima mudança" e log da comunicação serial |
| **Configurações** | Limites e tempos de cada estado, sons de alerta e gravador de ritmo |
| **Histórico** | Tempo em cada estado por hora (hoje) ou por dia (7/30 dias), com gráfico e tabela |

**Funcionalidades:**

- **3 estados com tempo mínimo:** Postura OK, Atenção e Correção. O alerta só dispara se a postura ruim continuar, então mexer-se por um instante não gera alarme.
- **Calibração inteligente:** o usuário mostra a postura correta e a curvada. O software:
  - detecta sozinho onde está o sensor (no monitor ou no encosto da cadeira);
  - calcula os limites para aquela pessoa;
  - pede para repetir se ela se mexer durante a medição.
- **Detecção de ausência:** quando a pessoa levanta da cadeira, os alertas pausam sozinhos e voltam quando ela senta.
- **Filtro de ruído:** usa a mediana das últimas leituras e descarta medidas inválidas do sensor.
- **Gravador de ritmo:** o usuário cria o próprio som de alerta tocando o ritmo num botão da tela.
- **Histórico em banco local (SQLite)**, com as configurações salvas em `config.json`.
- **Simulador:** permite usar e demonstrar o software sem o Arduino.
- **Testado:** 49 testes automáticos cobrem a lógica, a comunicação serial, o banco, a configuração, a interface e a calibração.

**Como usar:**

- **Usuário final (Windows):** baixe o `Aprumo.exe` em [Releases](https://github.com/Health-Code-Org/aprumo/releases) e abra. Não precisa instalar Python.
- **Pelo código-fonte:**

  ```bash
  cd software
  python -m venv .venv
  .venv\Scripts\activate
  pip install -r requirements.txt
  python main.py
  ```

  Sem o Arduino, escolha a porta **Simulador** e clique em **Conectar**.

📄 Documentação técnica (estados, protocolo, calibração): [`software/README.md`](./software/README.md)

✅ Roteiro de teste com o Arduino real: [`software/ROTEIRO_DE_TESTE.md`](./software/ROTEIRO_DE_TESTE.md)

## 7. Hardware e firmware

**Ligações:**

| Peça | Pino do componente | Arduino |
|---|---|---|
| HC-SR04 | VCC / GND | 5V / GND |
| HC-SR04 | Trig / Echo | D7 / D4 |
| LED RGB | R / G / B (resistor de 220 Ω em cada) | D5 / D6 / D9 |
| LED RGB | Pino comum | GND (cátodo comum) ou 5V (ânodo comum) |
| Buzzer | + / − | D8 / GND |

**Firmware:** [`software/arduino/aprumo_arduino/aprumo_arduino.ino`](./software/arduino/aprumo_arduino/aprumo_arduino.ino). Abra na IDE do Arduino e envie para a placa. No topo do arquivo há duas opções de montagem:

- `LED_ANODO_COMUM`: mude para `true` se o pino comum do LED vai no 5V;
- `BUZZER_PASSIVO`: mude para `true` se o buzzer só faz um clique.

**Protocolo serial (9600 baud):**

| Direção | Mensagem | Significado |
|---|---|---|
| Arduino → PC | `DIST:23.4` | Distância em cm, a cada ~200 ms (`0.0` = sem eco) |
| PC → Arduino | `LED:r,g,b` | Cor do LED RGB (0–255) |
| PC → Arduino | `BUZZ:d1,d2,d3...` | Padrão do buzzer em ms: ligado, desligado, ligado... |

## 8. Equipe e divisão de tarefas

### Checkpoint 1

| Integrante | Entrega | Status |
|---|---|---|
| Sabrina | Descrição do problema | ✅ Concluído |
| Dyovanna | Proposta de solução tecnológica | ✅ Concluído |
| João | Identidade visual | ✅ Concluído |
| Leandro | Pitch inicial | ✅ Concluído |
| Nicolas | Junção e centralização no repositório GitHub | ✅ Concluído |

### Checkpoint 2

| Integrante | Entrega | Status |
|---|---|---|
| [preencher] | Software de gerenciamento | ✅ Concluído |
| [preencher] | Firmware do Arduino | ✅ Concluído |
| [preencher] | Montagem do protótipo | ✅ Concluído |
| [preencher] | Vídeo de demonstração | ✅ Concluído |
| [preencher] | Pitch atualizado | ✅ Concluído |
| [preencher] | Atualização do repositório GitHub | ✅ Concluído |

## 9. Status dos checkpoints

### Checkpoint 1 · 19/10 a 23/10

- [x] Descrição do problema
- [x] Proposta de solução tecnológica
- [x] Identidade visual
- [x] Pitch inicial
- [x] Repositório público, organizado, com participação de todos os integrantes

### Checkpoint 2

- [x] Software de gerenciamento funcional
- [x] Firmware do Arduino
- [x] Protótipo montado e integrado ao software
- [x] Vídeo de demonstração
- [x] Pitch atualizado e completo
- [x] Repositório atualizado e organizado

## Estrutura do repositório

```
aprumo/
├── README.md                  ← esta página
├── apresentacao/              ← material de apresentação (Checkpoint 2)
│   ├── PITCH_APRUMO.md        ← pitch completo
│   ├── demonstracao-aprumo.mp4  ← vídeo de demonstração
│   └── capa-video.jpg
├── checkpoints/               ← relatórios entregues em cada checkpoint
├── materiais-originais/       ← entregas individuais do Checkpoint 1
└── software/                  ← software de gerenciamento (Python)
    ├── README.md              ← documentação técnica
    ├── ROTEIRO_DE_TESTE.md
    ├── main.py, ui.py, ...    ← código-fonte
    ├── arduino/aprumo_arduino/aprumo_arduino.ino   ← firmware
    ├── assets/
    └── testes/
```
