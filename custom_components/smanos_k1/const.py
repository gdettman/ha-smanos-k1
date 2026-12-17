"""Constants for the Smanos K1 integration."""

DOMAIN = "smanos_k1"

PLATFORMS = [
    "alarm_control_panel",
    "binary_sensor",
    "sensor",
    "button",
]

CONF_MODE = "mode"
CONF_EMAIL = "email"
CONF_PASSWORD = "password"
CONF_DEVICE_ID = "device_id"
CONF_ALLOW_CONTROL = "allow_control"
CONF_POLL_INTERVAL = "poll_interval"
CONF_LOCAL_HOST = "local_host"
CONF_LOCAL_PORT = "local_port"
CONF_LOCAL_TLS = "local_tls"
CONF_LOCAL_USERNAME = "local_username"
CONF_LOCAL_PASSWORD = "local_password"

MODE_CLOUD = "cloud"
MODE_LOCAL = "local"

DEFAULT_POLL_INTERVAL = 300
DEFAULT_ALLOW_CONTROL = True
DEFAULT_LOCAL_PORT = 8883
DEFAULT_LOCAL_TLS = True

BOOTSTRAP_HOST = "https://dc11.iotdreamcatcher.net"
DCID_CUSTOMER = "00s/01"
AM_PACKAGE = "com.dreamcatcher.smanos"
APP_TYPE = "dc"
APP_NAME = "smanos_home"
APP_VERSION = "3.3.2"

SCENE_HOME = "1"
SCENE_DISARM = "2"
SCENE_AWAY = "3"
SCENE_SOS = "4"

FUNC_DOOR = "SD"
FUNC_MOTION = "SI"
FUNC_SIREN = "CS"
FUNC_KEYPAD = "KP"
FUNC_WATER = "SW"
FUNC_SMOKE = "SS"

ITEM_EVENT_NAMES: dict[int, str] = {
    **{i: "Alarm" for i in range(0, 11)},
    11: "SOS Alarm",
    12: "Disarmed",
    13: "Armed Away",
    14: "Armed Home",
    15: "Tamper",
    16: "Low Battery",
    17: "Duress Alarm",
    18: "Offline",
    19: "Line Cut Alarm",
    20: "Power Disconnected",
    21: "Power Connected",
    22: "Beyond Limit",
    23: "Above Limit",
    24: "Below Limit",
    25: "Deviation",
    26: "Abnormal",
    27: "Schedule",
    28: "Alarm",
    29: "Guarding",
    30: "Opened",
    31: "Closed",
    32: "On",
    33: "Off",
    34: "Reminder",
    **{i: "Alarm" for i in range(35, 40)},
    40: "Smoke Detected",
    41: "Test Alarm",
    42: "Fault",
    43: "End of Life",
    44: "Interference Detected",
}

