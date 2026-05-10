//Run this in arduino ide

#include <Wire.h>
#include "MPU6050.h"

MPU6050 mpu;

// Raw sensor values
int16_t ax, ay, az;
int16_t gx, gy, gz;

// Pins
#define BUZZER_PIN 13
#define LED_PIN 2

// ================= SETTINGS =================

// Calibration time
const int calibrationTime = 20; // seconds

// Forward tilt threshold from average posture
float tiltDifferenceThreshold = 25.0;

// ================= VARIABLES =================

float avgTilt = 0;
float tiltSum = 0;
int sampleCount = 0;

bool calibrated = false;

unsigned long lastReadTime = 0;

// LED blinking
bool ledState = false;
unsigned long previousLedBlink = 0;

// Buzzer timing
bool buzzerState = false;
unsigned long previousBuzzerToggle = 0;

void setup() {

  Serial.begin(115200);

  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(LED_PIN, OUTPUT);

  digitalWrite(BUZZER_PIN, LOW);
  digitalWrite(LED_PIN, LOW);

  Wire.begin();
  Wire.setClock(100000);

  mpu.initialize();
  mpu.setSleepEnabled(false);

  Serial.println("=================================");
  Serial.println(" DRIVER FATIGUE DETECTION SYSTEM ");
  Serial.println("=================================");

  Serial.println("Calibrating for 20 seconds...");
}

void loop() {

  // Read once every 1 second
  if (millis() - lastReadTime < 1000) {
    return;
  }

  lastReadTime = millis();

  // ================= SENSOR READ =================

  mpu.getMotion6(&ax, &ay, &az, &gx, &gy, &gz);

  float Ax = ax / 16384.0;
  float Ay = ay / 16384.0;
  float Az = az / 16384.0;

  // ================= TILT CALCULATION =================

  float tiltAngle =
    atan2(Ax, sqrt(Ay * Ay + Az * Az)) * 180 / PI;

  // ================= CALIBRATION =================

  if (!calibrated) {

    tiltSum += tiltAngle;
    sampleCount++;

    Serial.print("Calibration Sample ");
    Serial.print(sampleCount);
    Serial.print(" | Tilt: ");
    Serial.println(tiltAngle);

    if (sampleCount >= calibrationTime) {

      avgTilt = tiltSum / sampleCount;

      calibrated = true;

      Serial.println("=================================");
      Serial.println("CALIBRATION COMPLETE");

      Serial.print("Average Tilt: ");
      Serial.println(avgTilt);

      Serial.println("=================================");
    }

    return;
  }

  // ================= TILT DIFFERENCE =================

  float tiltDifference = tiltAngle - avgTilt;

  // Ignore backward tilt
  // Only detect forward leaning
  bool fatigueDetected =
    tiltDifference > tiltDifferenceThreshold;

  // ================= SERIAL OUTPUT =================

  Serial.print("Tilt:");
  Serial.print(tiltAngle);

  Serial.print(",");

  Serial.print("AvgTilt:");
  Serial.print(avgTilt);

  Serial.print(",");

  Serial.print("Diff:");
  Serial.print(tiltDifference);

  Serial.print(",");

  Serial.print("Status:");

  if (fatigueDetected) {
    Serial.println("FATIGUE");
  }
  else {
    Serial.println("NORMAL");
  }

  // ================= ALERT SYSTEM =================

  if (fatigueDetected) {

    // ===== Buzzer =====
    if (millis() - previousBuzzerToggle >= 500) {

      previousBuzzerToggle = millis();

      buzzerState = !buzzerState;

      digitalWrite(BUZZER_PIN, buzzerState);
    }

    // ===== LED Blink =====
    if (millis() - previousLedBlink >= 100) {

      previousLedBlink = millis();

      ledState = !ledState;

      digitalWrite(LED_PIN, ledState);
    }

  }
  else {

    digitalWrite(BUZZER_PIN, LOW);
    digitalWrite(LED_PIN, LOW);

    buzzerState = false;
    ledState = false;
  }
}