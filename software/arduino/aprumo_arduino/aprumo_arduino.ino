/*
 * aprumo_arduino.ino — Firmware de REFERÊNCIA do Aprumo.
 *
 * O Arduino não tem lógica de postura: ele só mede a distância e obedece
 * aos comandos que o software em Python envia.
 *
 * Protocolo serial (9600 baud, uma mensagem por linha):
 *   Envia:   "DIST:23.4"         distância em cm a cada ~200 ms (0.0 = sem eco)
 *   Recebe:  "LED:r,g,b"         cor do LED RGB (0 a 255)
 *            "BUZZ:d1,d2,d3..."  sequência em ms: ligado, desligado, ligado...
 *
 * Ajuste os pinos abaixo conforme a montagem do grupo.
 */

const byte PINO_TRIG = 7;
const byte PINO_ECHO = 4;
// Pinos PWM para o LED RGB. Evite 3 e 11 no Uno: tone() (buzzer passivo)
// usa o Timer2 e desligaria o PWM desses pinos.
const byte PINO_R = 5;
const byte PINO_G = 6;
const byte PINO_B = 9;
const byte PINO_BUZZER = 8;

const bool LED_ANODO_COMUM = false;  // true se o LED RGB for de ânodo comum
const bool BUZZER_PASSIVO = false;   // true para buzzer passivo (usa tone())

const unsigned long INTERVALO_LEITURA_MS = 200;
const byte MAX_PASSOS = 24;

// Sequência do buzzer em andamento
unsigned int sequencia[MAX_PASSOS];
byte totalPassos = 0;
byte passoAtual = 0;
bool tocando = false;
unsigned long inicioPasso = 0;

// Linha recebida pela serial
char buffer[128];
byte tamanhoBuffer = 0;

unsigned long ultimaLeitura = 0;

void setup() {
  Serial.begin(9600);
  pinMode(PINO_TRIG, OUTPUT);
  pinMode(PINO_ECHO, INPUT);
  pinMode(PINO_R, OUTPUT);
  pinMode(PINO_G, OUTPUT);
  pinMode(PINO_B, OUTPUT);
  pinMode(PINO_BUZZER, OUTPUT);
  definirCor(0, 0, 0);
  buzzer(false);
}

void loop() {
  lerSerial();
  atualizarBuzzer();
  if (millis() - ultimaLeitura >= INTERVALO_LEITURA_MS) {
    ultimaLeitura = millis();
    medirDistancia();
  }
}

// ---------------------------------------------------------------- sensor
void medirDistancia() {
  digitalWrite(PINO_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PINO_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PINO_TRIG, LOW);
  // Timeout de 30 ms (~5 m). Sem eco, pulseIn devolve 0 -> "DIST:0.0"
  unsigned long duracao = pulseIn(PINO_ECHO, HIGH, 30000UL);
  float cm = duracao * 0.0343 / 2.0;
  Serial.print("DIST:");
  Serial.println(cm, 1);
}

// ---------------------------------------------------------------- serial
void lerSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      buffer[tamanhoBuffer] = '\0';
      processarComando(buffer);
      tamanhoBuffer = 0;
    } else if (c != '\r' && tamanhoBuffer < sizeof(buffer) - 1) {
      buffer[tamanhoBuffer++] = c;
    }
  }
}

void processarComando(char *cmd) {
  if (strncmp(cmd, "LED:", 4) == 0) {
    int r, g, b;
    if (sscanf(cmd + 4, "%d,%d,%d", &r, &g, &b) == 3) {
      definirCor(r, g, b);
    }
  } else if (strncmp(cmd, "BUZZ:", 5) == 0) {
    totalPassos = 0;
    char *parte = strtok(cmd + 5, ",");
    while (parte != NULL && totalPassos < MAX_PASSOS) {
      sequencia[totalPassos++] = atoi(parte);
      parte = strtok(NULL, ",");
    }
    passoAtual = 0;
    tocando = totalPassos > 0;
    inicioPasso = millis();
    buzzer(tocando);  // o primeiro passo é sempre "ligado"
  }
}

// ---------------------------------------------------------------- saídas
void definirCor(int r, int g, int b) {
  r = constrain(r, 0, 255);
  g = constrain(g, 0, 255);
  b = constrain(b, 0, 255);
  if (LED_ANODO_COMUM) {
    r = 255 - r;
    g = 255 - g;
    b = 255 - b;
  }
  analogWrite(PINO_R, r);
  analogWrite(PINO_G, g);
  analogWrite(PINO_B, b);
}

void buzzer(bool ligado) {
  if (BUZZER_PASSIVO) {
    if (ligado) tone(PINO_BUZZER, 2000);
    else noTone(PINO_BUZZER);
  } else {
    digitalWrite(PINO_BUZZER, ligado ? HIGH : LOW);
  }
}

// Avança a sequência do buzzer sem usar delay() (não trava a leitura do sensor)
void atualizarBuzzer() {
  if (!tocando) return;
  if (millis() - inicioPasso >= sequencia[passoAtual]) {
    passoAtual++;
    inicioPasso = millis();
    if (passoAtual >= totalPassos) {
      tocando = false;
      buzzer(false);
    } else {
      buzzer(passoAtual % 2 == 0);  // pares = ligado, ímpares = desligado
    }
  }
}
