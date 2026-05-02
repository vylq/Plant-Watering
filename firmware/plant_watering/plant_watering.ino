#include <LiquidCrystal.h>

LiquidCrystal lcd(12, 11, 3, 4, 5, 6);

const uint8_t PIN_BUTTON = 2;
const uint8_t PIN_RELAY  = 7;
const uint8_t PIN_LED_OK = 8;
const uint8_t PIN_LED_PUMP = 9;
const uint8_t PIN_MOISTURE = A0;

const uint8_t MOISTURE_LOW  = 30;
const uint8_t MOISTURE_HIGH = 60;
const unsigned long REPORT_INTERVAL_MS = 2000;

bool pumpOn = false;
bool manualMode = false;
unsigned long lastReport = 0;
uint8_t lastButton = HIGH;

uint8_t readMoisturePercent() {
  int raw = analogRead(PIN_MOISTURE);
  long pct = map(raw, 0, 1023, 0, 100);
  if (pct < 0) pct = 0;
  if (pct > 100) pct = 100;
  return (uint8_t)pct;
}

void setPump(bool on) {
  if (pumpOn == on) return;
  pumpOn = on;
  digitalWrite(PIN_RELAY, on ? HIGH : LOW);
  digitalWrite(PIN_LED_PUMP, on ? HIGH : LOW);
  digitalWrite(PIN_LED_OK,   on ? LOW  : HIGH);
}

void updateLcd(uint8_t moisture) {
  lcd.setCursor(0, 0);
  lcd.print("Moist: ");
  if (moisture < 10) lcd.print(' ');
  if (moisture < 100) lcd.print(' ');
  lcd.print(moisture);
  lcd.print("%   ");

  lcd.setCursor(0, 1);
  if (manualMode)      lcd.print("Pump: MANUAL    ");
  else if (pumpOn)     lcd.print("Pump: AUTO ON   ");
  else                 lcd.print("Pump: OFF       ");
}

void sendJson(uint8_t moisture) {
  Serial.print(F("{\"moisture\":"));
  Serial.print(moisture);
  Serial.print(F(",\"pump\":"));
  Serial.print(pumpOn ? F("true") : F("false"));
  Serial.print(F(",\"manual\":"));
  Serial.print(manualMode ? F("true") : F("false"));
  Serial.print(F(",\"ms\":"));
  Serial.print(millis());
  Serial.println('}');
}

void handleSerialCommand() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == 'P') { manualMode = true;  setPump(true);  }
    else if (c == 'S') { manualMode = false; setPump(false); }
  }
}

void setup() {
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_RELAY, OUTPUT);
  pinMode(PIN_LED_OK, OUTPUT);
  pinMode(PIN_LED_PUMP, OUTPUT);

  digitalWrite(PIN_RELAY, LOW);
  digitalWrite(PIN_LED_OK, HIGH);
  digitalWrite(PIN_LED_PUMP, LOW);

  lcd.begin(16, 2);
  lcd.print("Plant Watering");
  lcd.setCursor(0, 1);
  lcd.print("Booting...");

  Serial.begin(9600);
  delay(500);
}

void loop() {
  handleSerialCommand();

  uint8_t btn = digitalRead(PIN_BUTTON);
  if (lastButton == HIGH && btn == LOW) {
    manualMode = true;
    setPump(true);
  }
  lastButton = btn;

  uint8_t moisture = readMoisturePercent();

  if (manualMode) {
    if (moisture >= MOISTURE_HIGH) {
      manualMode = false;
      setPump(false);
    }
  } else {
    if (moisture < MOISTURE_LOW)  setPump(true);
    if (moisture > MOISTURE_HIGH) setPump(false);
  }

  unsigned long now = millis();
  if (now - lastReport >= REPORT_INTERVAL_MS) {
    lastReport = now;
    updateLcd(moisture);
    sendJson(moisture);
  }
}
