# T26_DBC_Aquisition_Boards
# 📦 CAN DBC and Kvaser Database Editor

## Table of Contents

- [📘 What is a DBC file?](#-what-is-a-dbc-file)
- [✅ Advantages of using DBC](#-advantages-of-using-dbc)
- [🛠️ How to use the Kvaser Database Editor](#-how-to-use-the-kvaser-database-editor)
- [⚙️ Automatic Compilation to C Code](#-automatic-compilation-to-c-code)
- [📟 Usage example on Teensy 4.1 (C/C++)](#-usage-example-on-teensy-41-cc)

---

## 📘 What is a DBC file?

A **DBC** (DataBase CAN) file is a standardized format used to describe the structure of messages on a **CAN (Controller Area Network)** bus. Instead of manually interpreting the received bytes, the DBC file translates those messages into **readable signals**, such as speed, temperature, sensor states, among others.

### ✅ Advantages of using DBC:

- **Ease of interpretation:** Converts raw messages (in hexadecimal) into values with understandable names and units.
- **Consistency:** Allows multiple systems to interpret CAN data in the same way.
- **Automation:** Software such as Kvaser Database Editor, Vector CANalyzer and Python-CAN can use the DBC to decode messages automatically.
- **Scalability:** Simplifies work on CAN networks with many messages and signals.

---

## 🛠️ How to use the **Kvaser Database Editor**

The [**Kvaser Database Editor**](https://kvaser.com/single-download/?download_id=47183) is a free tool from Kvaser for creating and editing DBC files.

### 📥 Installation

1. Visit the official website: https://kvaser.com/single-download/?download_id=47183
2. Download and install the program (Windows).

Tutorial: https://resources.kvaser.com/PreProductionAssets/Product_Resources/UG_98033_kvaser_database_editor_userguide_2_0_0.pdf

### 📄 Create a new DBC

1. **Open the Kvaser Database Editor**.
2. Select `File > New` to create a new database.
3. Enter a name for the **transmitter node**, for example, `ECU_Principal`.

### ✍️ Add Messages and Signals

1. **Create a new message:**
   - Right-click on “Messages” > `Add message`.
   - Define:
     - **Name:** Message name (e.g. `Velocidade_Viatura`)
     - **ID:** CAN identifier (e.g. `0x101`)
     - **DLC:** Length in bytes (e.g. `8`)
     - **Transmitter:** Select the corresponding node

2. **Add signals:**
   - Inside the message, right-click > `Add signal`.
   - Define:
     - **Name:** Signal name (e.g. `velocidade`)
     - **Start bit:** Start bit (e.g. `0`)
     - **Length:** Length in bits (e.g. `16`)
     - **Byte order:** Intel (Little Endian) or Motorola (Big Endian)
     - **Value type:** Signed/Unsigned
     - **Factor and Offset:** Conversion to physical value (e.g. factor = 0.1 → 100 = 10.0 km/h)
     - **Unit:** Unit (e.g. `km/h`)

3. Save the file: `File > Save as` → choose a name, for example `can_database.dbc`.

---

## ⚙️ Automatic Compilation to C Code

This repository includes a GitHub Actions workflow that automatically generates C code from the DBC files found, using `cantools` with the `generate_c_source` command.

- Whenever a DBC file is changed and pushed to the repository, the corresponding C code is regenerated automatically.
- The generated files are placed in the `generated/` folder.
- This C code can be used directly in firmware projects, allowing the CAN definitions to be integrated safely and efficiently.

Example compilation command:
   python3 -m cantools generate_c_source Autonomous.dbc --output autonomous_c_output

### 🔐 DBC Version Check (SHA-256)

The workflow that generates the C code also automatically runs the `embed_dbc_sha256.py` script, which computes the **SHA-256** hash of each `.dbc` file and inserts the result as a macro in the corresponding generated header:

```c
#define DATA_T26_DBC_SHA256 0x3ee5339f1dc658c6ULL
```

To fit in a single **classic CAN message (maximum 8 bytes)**, the hash is truncated to the **first 8 bytes (64 bits)** of the SHA-256. Truncating to 64 bits is more than enough to detect version mismatches:

- Probability of two different versions colliding ≈ 2⁻⁶⁴;
- There would only be a 50% chance of a collision after ~4.3 billion DBC versions;
- The first 64 bits of a cryptographic hash keep the full avalanche effect — changing 1 byte of the DBC changes the value.

Each ECU can send this constant in a CAN message (e.g. `memcpy(frame.buf, &DATA_T26_DBC_SHA256, 8)`) and the other ECUs compare it with their own to verify that they all use the same DBC version.

> ⚠️ **Sending/checking this constant is recommended on every unit.** Without it there is no way to know whether an ECU is running an outdated version of the DBC. An ECU with an old version interprets messages with the wrong bit orders, factors, offsets or signal positions, which can result in incorrect sensor readings, wrong actuation of systems (motor, brakes, DC/DC) and safety failures that are hard to diagnose — symptoms without any visible error at runtime. With the constant compared, a version mismatch is detected on the first message received and the system can alert about/reject the offending ECU.

#### 📤 Sending example (STM32 HAL, CAN 2.0)

Each ECU periodically (e.g. every 1 s) sends its constant in an 8-byte frame:

```c
#include "stm32f4xx_hal.h"
#include "data_t26/data_t26.h"   /* defines DATA_T26_DBC_SHA256 */

#define DBC_VERSION_MSG_ID 0x055 /* ID dedicated to the version heartbeat only */

CAN_TxHeaderTypeDef tx_header = {
    .StdId = DBC_VERSION_MSG_ID,
    .IDE = CAN_ID_STD,
    .RTR = CAN_RTR_DATA,
    .DLC = 8,                    /* 64 bits -> one full CAN 2.0 frame */
    .TransmitGlobalTime = DISABLE,
};
uint8_t tx_data[8];
uint32_t tx_mailbox;

memcpy(tx_data, &DATA_T26_DBC_SHA256, 8); /* little-endian / Intel */

HAL_CAN_AddTxMessage(&hcan1, &tx_header, tx_data, &tx_mailbox);
```

#### 📥 Checking example (STM32 HAL, CAN 2.0)

```c
if (rx_header->IDE == CAN_ID_STD && rx_header->StdId == DBC_VERSION_MSG_ID) {
    uint64_t received;
    memcpy(&received, rx_data, 8);
    if (received != DATA_T26_DBC_SHA256) {
        /* ECU with outdated DBC -> stop/alert */
    }
}
```

> ⚠️ All ECUs must use the **same byte order** (Intel/little-endian as above) when copying the constant into the frame.

> Note: if the network uses **CAN FD** (frames up to 64 bytes), the **full** SHA-256 (32 bytes) can be sent in a single message.


## 🔁 CAN bootloader messages

The `Bootloader_*` messages are used to flash firmware over CAN and exist **identically** in `data_t26.dbc`, `autonomous_t26.dbc` and `powertrain_t26.dbc`. Updates are almost always done over the DATA CAN; the other DBCs only reserve the IDs.

| ID | Message | Sender |
|---|---|---|
| `0x09` | `Bootloader_Bus_Control` (`Silence` 1 = go silent, 0 = resume; for all boards) | HOST |
| `0x0A` | `Bootloader_Command` (`Board_ID` + `Command`: Enter_Flash_Mode, Ping, Begin, End, Abort, Boot) | HOST |
| `0x0B` | `Bootloader_Firmware_Data` (`Board_ID`, `Offset`, 4 bytes) | HOST |
| `0x0C` | `Bootloader_Response` (`Board_ID` + `Response`: Ready, Ack, Error, Version) | Programable_Board |

IDs `0x0D`–`0x13` are reserved, and no other message may use `0x09`–`0x13`.

`Board_ID` (value table `Bootloader_Board_IDs`): 0 None, 1–8 Acquisition_Board1–8, 9 VCU, 10 PDM, 11 BMS, 12 ICD, 13 Data_Station. For a new board, add the value to the table.

**When changing a bootloader message, change it in all three DBCs.** CI runs `python check_bootloader_dbc.py` before generating the C code and fails if the three differ or if another message uses a reserved ID.

## Excel Export
The GitHub Actions workflow also exports to xls, with one sheet per DBC file and one table per ID, as shown in the figure below.
![image](https://github.com/user-attachments/assets/90f69d98-68a3-44f2-98c8-4df361548ea3)


---

## 📟 Usage example on Teensy 4.1 (C/C++)

Here is a basic example for Teensy 4.1 using the [FlexCAN_T4](https://github.com/collin80/FlexCAN_T4) library to receive, decode and send CAN messages with the C code generated from the DBC:

```c
#include <Arduino.h>
#include <FlexCAN_T4.h>  // CAN library for Teensy 4.x

// Include the file automatically generated by cantools
#include "generated/autonomous_dv_driving_dynamics_1.h"

FlexCAN_T4<CAN1, RX_SIZE_256, TX_SIZE_16> CAN;

void setup() {
  Serial.begin(115200);
  CAN.begin();
  CAN.setBaudRate(500000);

  // Enable filter to accept all messages (example)
  CAN.setMBFilterAll();

  Serial.println("CAN Teensy 4.1 example started");
}

void loop() {
  CAN_message_t rx_msg;

  // Check whether a CAN message has arrived
  if (CAN.read(rx_msg)) {
    Serial.print("CAN message received with ID: 0x");
    Serial.println(rx_msg.id, HEX);

    // Assume this message corresponds to the autonomous_dv_driving_dynamics_1 type
    struct autonomous_dv_driving_dynamics_1_t decoded_data;

    // Decode the received data
    int ret = autonomous_dv_driving_dynamics_1_unpack(&decoded_data, rx_msg.buf, rx_msg.len);
    if (ret == 0) {
      Serial.print("Speed actual: ");
      Serial.println(decoded_data.speed_actual);
      Serial.print("Speed target: ");
      Serial.println(decoded_data.speed_target);
      Serial.print("Steering angle actual: ");
      Serial.println(decoded_data.steering_angle_actual);
      // Other signals can be read the same way
    } else {
      Serial.println("Error decoding message");
    }

    // Example: prepare a message to send (changing speed_target)
    struct autonomous_dv_driving_dynamics_1_t tx_data = decoded_data;
    tx_data.speed_target = 150;  // Change value for sending

    uint8_t tx_buf[8];
    autonomous_dv_driving_dynamics_1_pack(tx_buf, &tx_data, sizeof(tx_buf));

    // Prepare CAN message for sending
    CAN_message_t tx_msg;
    tx_msg.id = rx_msg.id;  // Use the same ID or another according to the protocol
    tx_msg.len = 8;
    memcpy(tx_msg.buf, tx_buf, 8);

    // Send the CAN message
    CAN.write(tx_msg);
    Serial.println("CAN message sent with modified speed_target.");
  }
}

