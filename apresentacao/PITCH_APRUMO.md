<p align="center">
  <img src="../materiais-originais/joao-identidade-visual/aprumo.png" alt="Logo Aprumo" width="260">
</p>

<h1 align="center">Pitch — Aprumo</h1>

<p align="center"><em>Versão completa (3 a 5 minutos) · Checkpoint 2</em></p>

---

## Versão de 30 segundos

> Você sabe quanto tempo passou curvado na frente do computador hoje? Quase
> ninguém sabe, e é por isso que 34 milhões de brasileiros convivem com dor
> crônica na coluna. O **Aprumo** é um monitor de postura com Arduino que percebe
> quando você sai da postura certa e avisa na hora, com luz e som. Ele não toca
> em horário fixo: só alerta quando o erro realmente acontece. Um software
> registra o seu dia, para você enxergar e corrigir um hábito que antes era
> invisível.

---

## 1. Abertura

Quantas horas você passou sentado hoje? E em quantas delas você estava com a
coluna reta?

A maioria de nós não sabe responder, e esse é exatamente o problema.

## 2. O problema

A má postura diante do computador é silenciosa: **a dor só aparece quando o dano
já está instalado.** Ninguém percebe o momento em que começa a se curvar. A
pessoa só percebe semanas depois, quando o pescoço e as costas reclamam.

E isso não é um problema de poucos:

- Segundo a **PNS 2019 (IBGE)**, **21,6% dos adultos brasileiros**, cerca de
  **34,3 milhões de pessoas**, relatam problema crônico de coluna.
- Em **2017**, ao menos **22.029 trabalhadores** ficaram afastados por mais de 15
  dias por **LER/DORT**. Isso é 11,19% dos benefícios concedidos por adoecimento
  no trabalho naquele ano (dados preliminares do INSS).

## 3. Para quem

Estudantes, profissionais de escritório e de tecnologia e pessoas em home office.
São pessoas que passam boa parte do dia sentadas na mesa de estudo ou de
trabalho, em casa, na universidade ou no escritório.

## 4. A solução

**O Aprumo é um monitor de postura com Arduino e sensor de distância. Ele detecta
quando a pessoa sai da postura correta e continua assim, e avisa na hora, com luz
e som, para que ela se corrija antes que a dor apareça.**

## 5. Como funciona

1. Um sensor ultrassônico **HC-SR04**, preso em cima da tela, mede a distância
   até o usuário cinco vezes por segundo.
2. O **Arduino** envia essas medidas pelo cabo USB para o **software de
   gerenciamento** no computador.
3. O software decide em qual estado a postura está e devolve ao Arduino a cor do
   LED e o som do buzzer:

| Estado | Cor | O que acontece |
|---|---|---|
| **Postura OK** | 🟢 Verde | Tudo certo, sem som |
| **Atenção** | 🟠 Âmbar | Postura saindo do lugar há 30 s: bipe duplo |
| **Correção** | 🔴 Vermelho | Postura errada há 1 min: alarme de 3 bipes |

Mexer-se por um instante não dispara nada: o alerta só vem quando a postura ruim
**continua**. Os tempos e as distâncias são configuráveis.

## 6. Diferenciais

Lembretes comuns de pausa tocam em horários fixos, mesmo com a postura boa, e
acabam ignorados. **O Aprumo alerta apenas quando detecta a postura inadequada,
no momento exato do erro**, o que torna o aviso relevante e mais eficaz.

- **Prevenção, não tratamento:** corrige o hábito antes que a dor se instale.
- **Não depende de força de vontade:** o sistema monitora por você.
- **Calibrado para cada pessoa:** em menos de um minuto, o usuário mostra a
  postura correta e a curvada. O software calcula sozinho os limites ideais para
  aquele corpo, aquela cadeira e aquela mesa.
- **Sem alarme falso:**
  - os tempos mínimos ignoram os movimentos rápidos;
  - um filtro descarta as leituras ruins do sensor;
  - quando a pessoa levanta da cadeira, o Aprumo percebe que ela saiu e pausa
    os alertas sozinho.
- **Do jeito de cada um:** o usuário cria o próprio som de alerta tocando o ritmo
  num botão da tela.
- **Histórico de dados:** mostra quanto tempo a pessoa passou em cada postura,
  por hora e por dia. Assim ela enxerga os próprios padrões e acompanha a
  evolução.

## 7. Viabilidade

- **Hardware simples e acessível:** Arduino, sensor HC-SR04, LED RGB, buzzer,
  protoboard e jumpers. São componentes baratos e fáceis de encontrar.
- **Software pronto e gratuito:** feito em Python, com executável para Windows
  que roda sem instalar nada. Também tem um modo simulador, para demonstrar sem o
  Arduino.
- **Testado:** 49 testes automáticos cobrem a lógica, a comunicação, o banco de
  dados, a interface e a calibração.

## 8. Demonstração

No [vídeo de demonstração](./demonstracao-aprumo.mp4), o protótipo
funciona de ponta a ponta:

- a calibração;
- os alertas de Atenção e Correção no LED e no buzzer;
- o software intermediando tudo em tempo real.

## 9. Próximos passos

O projeto é **evolutivo**:

- display **OLED** no próprio dispositivo;
- sensor **MPU-6050** para medir também a inclinação do tronco;
- **caixa de proteção** para organizar os componentes;
- **botão físico** para calibrar sem abrir o software.

## 10. Fechamento

> **O Aprumo transforma um hábito invisível em algo que a pessoa pode perceber,
> acompanhar e melhorar, prevenindo problemas de postura antes que eles
> comecem.**

**Equipe Aprumo:** Sabrina · Dyovanna · João · Leandro · Nicolas

---

## Roteiro de fala (sugestão para 4 minutos)

| Tempo | Parte | Quem fala | O que dizer |
|---|---|---|---|
| 0:00–0:20 | Abertura | [definir] | A pergunta "quantas horas você passou curvado hoje?" |
| 0:20–1:00 | Problema e público | [definir] | Dor silenciosa e os dados do IBGE e do INSS |
| 1:00–1:30 | Solução | [definir] | O Aprumo em uma frase |
| 1:30–2:15 | Como funciona | [definir] | Do sensor ao software e de volta ao alerta; os 3 estados |
| 2:15–3:00 | Diferenciais | [definir] | Alerta no momento do erro, calibração, sem alarme falso, histórico |
| 3:00–3:30 | Demonstração | [definir] | Trecho do vídeo ou demonstração ao vivo |
| 3:30–4:00 | Viabilidade, próximos passos e fechamento | [definir] | Baixo custo, evolução e a frase final |

📎 Pitch inicial (Checkpoint 1): [`materiais-originais/leandro-pitch-inicial/`](../materiais-originais/leandro-pitch-inicial/)
