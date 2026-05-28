int sensor = 9;
int temp;
int hum;
float senTerm;

DHT dht(sensor, DHT11);

void setup() {
  Serial.begin(9600);
  dht.begin();
}

void loop() {
  temp = dht.readTemperature();
  hum = dht.readHumidity();
  senTerm = dht.computeHeatIndex(temp, hum, false);

  Serial.print("Temperatura: ");
  Serial.print(temp);
  Serial.print("°C ");
  Serial.print(" Humedad: ");
  Serial.print(hum);
  Serial.print("%");
  Serial.print(" Sensación térmica: ");
  Serial.print(senTerm);
  Serial.println("°C ");
  delay(500);
}