/*
  VibraCheck — firmware ESP32 + MPU6050
  =====================================
  Membaca getaran mesin lewat akselerometer MPU6050, mengirim ke komputer
  lewat USB serial dalam format CSV, dipakai oleh VibraCheck (Python).

  --- SKEMA KABEL ---
  MPU6050        ESP32
    VCC    ->    3.3V   (JANGAN 5V, MPU6050 umumnya 3.3V)
    GND    ->    GND
    SCL    ->    GPIO 22
    SDA    ->    GPIO 21
    AD0    ->    GND    (alamat I2C = 0x68)

  --- KESELAMATAN PEMASANGAN ---
  1. Jangan pasang sensor di mesin yang masih berputar tanpa izin guru.
  2. Gunakan baut pengikat / magnet dengan isolasi listrik. Jangan menyolder
     langsung ke rangka mesin.
  3. Tarik kabel menjauh dari poros berputar. Gunakan selang/lakban untuk
     merekatkan sensor supaya tidak terlepas.

  --- FORMAT KELUARAN ---
  csv per baris:  ax,ay,az           (satuan g, sumbu yang dipakai = Z)
  akhir rekaman :  #WINDOW

  --- SEBELUM PAKAI ---
  Ubah BAUDRATE dan FS di bawah agar sama dengan saat menjalankan Python:
  python -m vibracheck watch --fs 1000
*/

#include <Wire.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>

// ===================== PENGATURAN =====================
#define BAUDRATE      115200
#define SAMPLE_HZ     1000        // harus sama dengan --fs di Python
#define I2C_SDA       21
#define I2C_SCL       22
#define WINDOW_MS     1000        // 1 rekaman = 1 detik, atau IRIS WINDOW
#define USESERIAL     true
// =====================================================

Adafruit_MPU6050 mpu;

unsigned long lastMicros = 0;
unsigned long windowStart = 0;
const unsigned long PERIOD_US = 1000000UL / SAMPLE_HZ;

void setup() {
  Serial.begin(BAUDRATE);
  while (!Serial && USESERIAL) { delay(10); }

  Wire.begin(I2C_SDA, I2C_SCL);
  if (!mpu.begin(0x68)) {
    Serial.println("#ERROR: MPU6050 tidak terdeteksi. Cek kabel SDA/SCL/VCC.");
    while (true) { delay(1000); }
  }

  // MPU6050: pilih rentang terbesar supaya tidak "klip" saat getaran kuat
  mpu.setAccelerometerRange(MPU6050_RANGE_16_G);
  mpu.setGyroRange(MPU6050_RANGE_500_DEG);
  mpu.setFilterBandwidth(MPU6050_BAND_260_HZ);

  Serial.println("#VibraCheck siap — kirim data CSV");
  windowStart = millis();
}

void loop() {
  unsigned long now = micros();
  if (now - lastMicros < PERIOD_US) return;   // jaga sample rate tetap
  lastMicros = now;

  sensors_event_t a, g, temp;
  mpu.getEvent(&a, &g, &temp);

  // urutkan: x, y, z  (dalam satuan g)
  Serial.print(a.acceleration.x / 9.80665, 4); Serial.print(",");
  Serial.print(a.acceleration.y / 9.80665, 4); Serial.print(",");
  Serial.println(a.acceleration.z / 9.80665, 4);

  if (millis() - windowStart >= WINDOW_MS) {
    Serial.println("#WINDOW");                 // penanda akhir 1 rekaman
    windowStart = millis();
  }
}