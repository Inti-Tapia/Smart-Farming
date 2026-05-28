#include <DHT.h>
#include <DHT_U.h>
#include <LiquidCrystal.h>

LiquidCrystal lcd(2, 3, 4, 5, 6, 7);

int bombaAgua = 8;
int boton = 10;
int sensor = 9;
int temp;
int hum;
int estadoBoton;

DHT dht(sensor, DHT11);

void setup(){
  Serial.begin(9600); // 1. INICIA LA COMUNICACIÓN SERIAL
  
  lcd.begin(16, 2);
  pinMode(bombaAgua, OUTPUT);
  digitalWrite(bombaAgua, HIGH);
  pinMode(boton, INPUT);

  dht.begin();
  lcd.print("Iniciando...");
  delay(1000);
  lcd.clear();
}

void loop(){
  temp = dht.readTemperature();
  hum = dht.readHumidity();
  estadoBoton = digitalRead(boton);

  if (isnan(temp) || isnan(hum)) {
    lcd.setCursor(0, 0);
    lcd.print("*****ERROR******");
    lcd.setCursor(0, 1);
    lcd.print("***NO SENSOR***");
    delay(1000);
    return;
  }

  if ((temp >= 25 && hum <= 20) || (estadoBoton == HIGH)) {
    digitalWrite(bombaAgua, LOW); 
    lcd.clear();
    lcd.setCursor(0, 0);
    lcd.print("*****REGANDO****");
    lcd.setCursor(0, 1);
    
    if (estadoBoton == HIGH) {
      lcd.print("   MODO MANUAL   ");
      delay(1000);
    } else {
      lcd.print(" MODO AUTOMATICO");
      delay(5000);
    }
    lcd.clear();
  } 
  else {
    digitalWrite(bombaAgua, HIGH);

    lcd.setCursor(0, 0); 
    lcd.print("Temp: ");
    lcd.print(temp);
    lcd.print((char)223); 
    lcd.print("C");

    lcd.setCursor(0, 1);
    lcd.print("Humedad: ");
    lcd.print(hum);
    lcd.print("%");

    // 2. ENVÍA LOS DATOS A PYTHON (Formato: temperatura,humedad)
    Serial.print(temp);
    Serial.print(",");
    Serial.println(hum);

    delay(2000); 
  }
}