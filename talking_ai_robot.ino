#include <cvzone.h>
#include <Servo.h>

Servo Lservo;
Servo Rservo;
Servo Hservo;

const int Ls_pin = 8;
const int Rs_pin = 9;
const int Hs_pin = 10;

// Correct class name: SerialData
SerialData serialData(3, 3);  
int valsRec[3];

void setup() {
  serialData.begin();

  Lservo.attach(Ls_pin);
  Rservo.attach(Rs_pin);
  Hservo.attach(Hs_pin);
}

void loop() {
  serialData.Get(valsRec);

  Lservo.write(valsRec[0]);
  Rservo.write(valsRec[1]);
  Hservo.write(valsRec[2]);
}
