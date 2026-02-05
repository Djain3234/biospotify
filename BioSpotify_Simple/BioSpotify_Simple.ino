/*
 * BioSpotify Arduino - Plant Signal Reader
 * Simple version for testing basic connections
 */

const int SIGNAL_PIN = A0;
const int LED_PIN = 13;

int baseline = 512;
int previousSignal = 512;

void setup() {
  Serial.begin(115200);
  pinMode(SIGNAL_PIN, INPUT);
  pinMode(LED_PIN, OUTPUT);
  
  // Blink to show ready
  for(int i=0; i<3; i++) {
    digitalWrite(LED_PIN, HIGH);
    delay(100);
    digitalWrite(LED_PIN, LOW);
    delay(100);
  }
  
  // Calibrate baseline
  Serial.println("SYSTEM:CALIBRATING");
  long sum = 0;
  for(int i=0; i<200; i++) {
    sum += analogRead(SIGNAL_PIN);
    delay(20);
  }
  baseline = sum / 200;
  
  Serial.print("SYSTEM:READY,BASELINE:");
  Serial.println(baseline);
  digitalWrite(LED_PIN, HIGH);
}

void loop() {
  // Read signal
  int rawSignal = analogRead(SIGNAL_PIN);
  
  // Simple smoothing
  int signal = (rawSignal + previousSignal) / 2;
  previousSignal = signal;
  
  // Detect touch (deviation from baseline)
  int deviation = abs(signal - baseline);
  int touchIntensity = 0;
  int speed = abs(signal - previousSignal);
  
  // MUCH MORE SENSITIVE - detects tiny changes from plant touch
  if(deviation > 5) {
    // Map even small changes to touch levels
    if(deviation > 100) {
      touchIntensity = 10;
    } else if(deviation > 50) {
      touchIntensity = map(deviation, 50, 100, 7, 10);
    } else if(deviation > 20) {
      touchIntensity = map(deviation, 20, 50, 4, 7);
    } else {
      touchIntensity = map(deviation, 5, 20, 1, 4);
    }
    touchIntensity = constrain(touchIntensity, 1, 10);
    
    // Blink LED on touch
    if(touchIntensity > 3) {
      digitalWrite(LED_PIN, LOW);
      delay(10);
      digitalWrite(LED_PIN, HIGH);
    }
  }
  
  // Slowly recalibrate baseline only when very stable
  if(deviation < 8 && touchIntensity == 0) {
    baseline = (baseline * 0.995) + (signal * 0.005);
  }
  
  // Send data
  Serial.print("PLANT:");
  Serial.print(signal);
  Serial.print(",TOUCH:");
  Serial.print(touchIntensity);
  Serial.print(",SPEED:");
  Serial.print(speed);
  Serial.print(",RAW:");
  Serial.print(rawSignal);
  Serial.print(",TIME:");
  Serial.println(millis());
  
  delay(50);  // 20 Hz update rate
}
