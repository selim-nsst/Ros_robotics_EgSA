/*******************************************************************
  ROS serial firmware for the SunFounder GalaxyRVR / rocker-bogie rover.

  Upload this sketch when the Raspberry Pi is the robot brain.
  The original mobile-app firmware is left untouched in ../galaxy-rvr.

  Serial protocol at 115200 baud:
    Pi -> Uno:
      V,<linear_mps>,<angular_radps>,<servo_deg>\n
      P,<left_percent>,<right_percent>,<servo_deg>\n
      S\n

    Uno -> Pi at 10 Hz:
      T,<battery_v>,<ultrasonic_cm>,<left_blocked>,<right_blocked>,<mode>,<left_power>,<right_power>\n
********************************************************************/

#include <Arduino.h>
#include <SoftPWM.h>

#include "battery.h"
#include "car_control.h"
#include "ir_obstacle.h"
#include "soft_servo.h"
#include "ultrasonic.h"

#define BAUD_RATE 115200
#define SERVO_PIN 6
#define SERVO_MIN_DEG 0
#define SERVO_MAX_DEG 140
#define SERVO_CENTER_DEG 90

#define STATUS_PERIOD_MS 100
#define COMMAND_TIMEOUT_MS 500

// Tune these after measuring the rover. Conservative defaults are safe.
#define MAX_LINEAR_MPS 0.35
#define TRACK_WIDTH_M 0.22

SoftServo cameraServo;

char lineBuf[80];
uint8_t lineLen = 0;
uint32_t lastStatusMs = 0;
uint32_t lastCommandMs = 0;

int8_t leftPower = 0;
int8_t rightPower = 0;
uint8_t servoAngle = SERVO_CENTER_DEG;
uint8_t currentMode = 0; // 0 idle, 1 velocity, 2 direct power, 3 timeout stop

static int8_t clampPower(float value) {
  if (value > 100.0) return 100;
  if (value < -100.0) return -100;
  return (int8_t)value;
}

static uint8_t clampServo(float value) {
  if (value < SERVO_MIN_DEG) return SERVO_MIN_DEG;
  if (value > SERVO_MAX_DEG) return SERVO_MAX_DEG;
  return (uint8_t)value;
}

static void applyDrive(int8_t left, int8_t right, uint8_t servoDeg, uint8_t mode) {
  leftPower = left;
  rightPower = right;
  servoAngle = clampServo(servoDeg);
  currentMode = mode;
  carSetMotors(leftPower, rightPower);
  cameraServo.write(servoAngle);
}

static void stopRover(uint8_t mode) {
  applyDrive(0, 0, servoAngle, mode);
}

static void handleVelocityCommand(char *payload) {
  char *linearText = strtok(payload, ",");
  char *angularText = strtok(NULL, ",");
  char *servoText = strtok(NULL, ",");
  if (!linearText || !angularText) return;

  float linear = atof(linearText);
  float angular = atof(angularText);
  uint8_t servoDeg = servoText ? clampServo(atof(servoText)) : servoAngle;

  float leftMps = linear - angular * TRACK_WIDTH_M * 0.5;
  float rightMps = linear + angular * TRACK_WIDTH_M * 0.5;
  int8_t left = clampPower((leftMps / MAX_LINEAR_MPS) * 100.0);
  int8_t right = clampPower((rightMps / MAX_LINEAR_MPS) * 100.0);

  lastCommandMs = millis();
  applyDrive(left, right, servoDeg, 1);
}

static void handlePowerCommand(char *payload) {
  char *leftText = strtok(payload, ",");
  char *rightText = strtok(NULL, ",");
  char *servoText = strtok(NULL, ",");
  if (!leftText || !rightText) return;

  int8_t left = clampPower(atof(leftText));
  int8_t right = clampPower(atof(rightText));
  uint8_t servoDeg = servoText ? clampServo(atof(servoText)) : servoAngle;

  lastCommandMs = millis();
  applyDrive(left, right, servoDeg, 2);
}

static void handleLine(char *line) {
  if (line[0] == 'V' && line[1] == ',') {
    handleVelocityCommand(line + 2);
  } else if (line[0] == 'P' && line[1] == ',') {
    handlePowerCommand(line + 2);
  } else if (line[0] == 'S') {
    lastCommandMs = millis();
    stopRover(0);
  }
}

static void readSerialCommands() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      lineBuf[lineLen] = '\0';
      if (lineLen > 0) handleLine(lineBuf);
      lineLen = 0;
    } else if (lineLen < sizeof(lineBuf) - 1) {
      lineBuf[lineLen++] = c;
    } else {
      lineLen = 0;
    }
  }
}

static void publishTelemetry() {
  byte ir = irObstacleRead();
  bool leftBlocked = !bool(ir & 0b00000010);
  bool rightBlocked = !bool(ir & 0b00000001);

  Serial.print(F("T,"));
  Serial.print(batteryGetVoltage(), 2);
  Serial.print(F(","));
  Serial.print(ultrasonicRead(), 2);
  Serial.print(F(","));
  Serial.print(leftBlocked ? 1 : 0);
  Serial.print(F(","));
  Serial.print(rightBlocked ? 1 : 0);
  Serial.print(F(","));
  Serial.print(currentMode);
  Serial.print(F(","));
  Serial.print(leftPower);
  Serial.print(F(","));
  Serial.println(rightPower);
}

void setup() {
  Serial.begin(BAUD_RATE);
  SoftPWMBegin();
  carBegin();
  irObstacleBegin();
  batteryBegin();
  cameraServo.attach(SERVO_PIN);
  cameraServo.write(SERVO_CENTER_DEG);
  carStop();
  lastCommandMs = millis();
  Serial.println(F("READY,galaxy-rvr-ros"));
}

void loop() {
  readSerialCommands();

  if ((millis() - lastCommandMs) > COMMAND_TIMEOUT_MS && (leftPower != 0 || rightPower != 0)) {
    stopRover(3);
  }

  if ((millis() - lastStatusMs) >= STATUS_PERIOD_MS) {
    lastStatusMs = millis();
    publishTelemetry();
  }
}
