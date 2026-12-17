# Smanos K1 for Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

Unofficial Home Assistant custom integration for **Smanos K1** (and compatible **K2**) SmartHome DIY alarm hubs.

> **Disclaimer:** This is an independent, community-developed integration for interoperability with hardware you own. It is not affiliated with, endorsed by, or supported by Smanos or Chuango.

---

## Features

- **Native Alarm Control Panel:** View live alarm state (`disarmed`, `armed_home`, `armed_away`, `triggered`) and arm/disarm directly from Home Assistant (with an optional read-only toggle).
- **Automatic Accessory Discovery:** Automatically creates Home Assistant devices and entities for all paired RF accessories:
  - **Door / Window Sensors (`SD`):** `binary_sensor` (`door`) + Battery %, Signal %, Tamper
  - **PIR Motion Sensors (`SI`):** `binary_sensor` (`motion`) + Battery %, Signal %, Tamper
  - **Water (`SW`) & Smoke (`SS`) Sensors:** `binary_sensor` + Battery %, Signal %, Tamper
  - **Sirens (`CS`) & Keypads (`KP`):** `binary_sensor` (`connectivity`) + Battery %, Signal %, Tamper
- **Hub Diagnostics:** `Last Event` sensor (real-time push events + raw attributes) and `Refresh Devices` button.
- **Two Connection Modes:**
  1. **Smanos Cloud (Default):** Authenticates with your `smanos Home` account and connects over MQTT TLS (`:8883`). Keeps the official `smanos Home` phone app working alongside Home Assistant.
  2. **Local MQTT (Optional / Future-Proof):** Connects directly to a local MQTT broker if you have redirected your K1 hub locally via DNS—zero cloud dependency.

---

## Installation

### Via HACS (Recommended)
1. Open **HACS** in Home Assistant.
2. Click the three-dot menu (**⋮**) → **Custom repositories**.
3. Add `https://github.com/gdettman/ha-smanos-k1` with category **Integration**.
4. Search for **Smanos K1**, click **Download**, and restart Home Assistant.

### Manual Installation
1. Copy `custom_components/smanos_k1` into your Home Assistant `config/custom_components/smanos_k1` directory.
2. Restart Home Assistant.

---

## Configuration

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **Smanos K1**.
3. Choose **Smanos Cloud** (recommended) or **Local MQTT Broker**:
   - **Tip (Cloud mode):** Some Smanos accounts only allow one active session per email. Sharing your K1 hub to a **dedicated secondary Smanos account** for Home Assistant keeps your phone app signed in.
4. Use the integration's **Configure** button at any time to toggle **Allow arming/disarming from Home Assistant** (read-only mode) or adjust the periodic device refresh interval (default `300s`).

---

## License

MIT — see [LICENSE](LICENSE).
