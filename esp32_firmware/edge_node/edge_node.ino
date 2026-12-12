#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <driver/i2s.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>

// 1. Wi-Fi & Host Base Station Settings (Update SSID, Password & Laptop IP)
const char* WIFI_SSID = "YOUR_2.4GHZ_WIFI_NAME";
const char* WIFI_PASS = "YOUR_WIFI_PASSWORD";
const char* SERVER_URL = "http://192.168.1.100:8000/api/checkin";

// 2. Exact GPIO Pin Definitions from Architecture Schematic
#define I2S_MIC_SCK  32
#define I2S_MIC_WS   25
#define I2S_MIC_SD   33

#define I2S_SPK_BCLK 27
#define I2S_SPK_LRC  26
#define I2S_SPK_DIN  13

#define BTN_CHECKIN  14
#define SAMPLE_RATE  16000
#define RECORD_SECS  10
#define TOTAL_SAMPLES (SAMPLE_RATE * RECORD_SECS)

Adafruit_MPU6050 mpu;
int16_t* audioBuffer;

void setupI2SMic() {
  i2s_config_t cfg = {
    .mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX),
    .sample_rate = SAMPLE_RATE,
    .bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT,
    .channel_format = I2S_CHANNEL_FMT_ONLY_LEFT,
    .communication_format = I2S_COMM_FORMAT_STAND_I2S,
    .intr_alloc_flags = ESP_INTR_FLAG_LEVEL1,
    .dma_buf_count = 8,
    .dma_buf_len = 256,
    .use_apll = false
  };
  i2s_pin_config_t pins = {
    .bck_io_num = I2S_MIC_SCK,
    .ws_io_num = I2S_MIC_WS,
    .data_out_num = I2S_PIN_NO_CHANGE,
    .data_in_num = I2S_MIC_SD
  };
  i2s_driver_install(I2S_NUM_0, &cfg, 0, NULL);
  i2s_set_pin(I2S_NUM_0, &pins);
}

void writeWavHeader(uint8_t* header, uint32_t dataSize) {
  uint32_t fileSize = dataSize + 36;
  uint32_t byteRate = SAMPLE_RATE * 2;
  memcpy(header, "RIFF", 4);
  memcpy(header + 4, &fileSize, 4);
  memcpy(header + 8, "WAVEfmt ", 8);
  uint32_t fmtSize = 16; uint16_t audioFmt = 1, numCh = 1, blockAlign = 2, bits = 16;
  uint32_t sr = SAMPLE_RATE;
  memcpy(header + 16, &fmtSize, 4);
  memcpy(header + 20, &audioFmt, 2);
  memcpy(header + 22, &numCh, 2);
  memcpy(header + 24, &sr, 4);
  memcpy(header + 28, &byteRate, 4);
  memcpy(header + 32, &blockAlign, 2);
  memcpy(header + 34, &bits, 2);
  memcpy(header + 36, "data", 4);
  memcpy(header + 40, &dataSize, 4);
}

void setup() {
  Serial.begin(115200);
  pinMode(BTN_CHECKIN, INPUT_PULLUP);
  Wire.begin(21, 22);
  mpu.begin();

  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) { delay(500); Serial.print("."); }
  Serial.println("\nWiFi Connected! Ready for 10s check-in.");

  setupI2SMic();
  audioBuffer = (int16_t*)ps_malloc(TOTAL_SAMPLES * sizeof(int16_t));
  if (!audioBuffer) audioBuffer = (int16_t*)malloc(TOTAL_SAMPLES * sizeof(int16_t));
}

void loop() {
  if (digitalRead(BTN_CHECKIN) == LOW) {
    Serial.println("Recording 10s speech + IMU jaw strain...");
    size_t bytesRead = 0;
    String imuJson = "[";

    for (int i = 0; i < TOTAL_SAMPLES; i += 160) {
      i2s_read(I2S_NUM_0, &audioBuffer[i], 160 * sizeof(int16_t), &bytesRead, portMAX_DELAY);
      sensors_event_t a, g, temp;
      mpu.getEvent(&a, &g, &temp);
      float mag_g = fabs(sqrt(a.acceleration.x*a.acceleration.x + a.acceleration.y*a.acceleration.y + a.acceleration.z*a.acceleration.z) / 9.81 - 1.0);
      imuJson += String(mag_g, 3);
      if (i + 160 < TOTAL_SAMPLES) imuJson += ",";
    }
    imuJson += "]";

    // Upload WAV + IMU JSON via Multipart HTTP POST
    uint32_t pcmBytes = TOTAL_SAMPLES * sizeof(int16_t);
    uint8_t* wavPacket = (uint8_t*)malloc(44 + pcmBytes);
    writeWavHeader(wavPacket, pcmBytes);
    memcpy(wavPacket + 44, audioBuffer, pcmBytes);

    HTTPClient http;
    http.begin(SERVER_URL);
    String boundary = "----ESP32StressBoundary";
    http.addHeader("Content-Type", "multipart/form-data; boundary=" + boundary);

    String head = "--" + boundary + "\r\nContent-Disposition: form-data; name=\"imu_envelope_json\"\r\n\r\n" + imuJson + "\r\n";
    head += "--" + boundary + "\r\nContent-Disposition: form-data; name=\"audio\"; filename=\"checkin.wav\"\r\nContent-Type: audio/wav\r\n\r\n";
    String tail = "\r\n--" + boundary + "--\r\n";

    uint32_t totalLen = head.length() + 44 + pcmBytes + tail.length();
    uint8_t* body = (uint8_t*)malloc(totalLen);
    memcpy(body, head.c_str(), head.length());
    memcpy(body + head.length(), wavPacket, 44 + pcmBytes);
    memcpy(body + head.length() + 44 + pcmBytes, tail.c_str(), tail.length());

    int code = http.POST(body, totalLen);
    Serial.printf("Upload status: %d\n", code);
    if (code == 200) Serial.println(http.getString());

    free(body); free(wavPacket);
    http.end();
    delay(2000);
  }
}