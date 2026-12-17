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
