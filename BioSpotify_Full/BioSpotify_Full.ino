// BioSpotify - Plant Music Sensor
// Using AD8232 ECG module with 2 electrodes

void setup() {
  Serial.begin(115200);
  pinMode(A0, INPUT);  // ECG signal input
}

void loop() {
  int signal = analogRead(A0);
  Serial.println(signal);
  delay(50);  // 20 readings per second
}