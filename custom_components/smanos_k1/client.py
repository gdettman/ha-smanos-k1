"""Smanos K1 / K2 protocol client (DreamCatcher REST bootstrap + MQTT TLS)."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import logging
import random
import ssl
import time
from typing import Any, Callable
import urllib.parse

import aiohttp
import paho.mqtt.client as mqtt

from .const import (
    AM_PACKAGE,
    APP_NAME,
    APP_TYPE,
    APP_VERSION,
    BOOTSTRAP_HOST,
    DCID_CUSTOMER,
    ITEM_EVENT_NAMES,
    SCENE_DISARM,
)

_LOGGER = logging.getLogger(__name__)


class SmanosAuthError(Exception):
    """Raised when Smanos authentication fails."""


class SmanosConnectionError(Exception):
    """Raised when the Smanos cloud or MQTT broker cannot be reached."""


@dataclass
class K1HubInfo:
    """Metadata for a paired Smanos K1/K2 hub."""

    device_id: str
    name: str
    cmd_ip: str
    auth: str = "admin"


@dataclass
class K1Accessory:
    """State of a paired Smanos K1 RF accessory."""

    dev_id: str
    name: str
    func_type: str
    value: str = "0"
    offline: bool = False
    battery: int | None = None
    signal: int | None = None
    tamper: bool | None = None
    uuid: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def is_triggered(self) -> bool:
        """Return True when the binary sensor (door/motion/water/smoke) is active."""
        return self.value == "1"


@dataclass
class K1State:
    """Snapshot of the K1 hub and all paired accessories."""

    online: bool = False
    current_scene: str = SCENE_DISARM
    alarm_state: str = "0"
    accessories: dict[str, K1Accessory] = field(default_factory=dict)
    last_event_summary: str | None = None
    last_event_attrs: dict[str, Any] = field(default_factory=dict)


def decode_item_event(raw_event: str) -> str:
    """Decode a numeric Smanos itemEvent code into a human-readable label."""
    if not raw_event:
        return ""
    try:
        code = int(raw_event)
    except ValueError:
        return raw_event
    return ITEM_EVENT_NAMES.get(code, f"Event {code}")


def escape_smanos_token(token: str) -> str:
    """Apply the URL/password escaping expected by DreamCatcher UAC & MQTT."""
    for ch, rep in (
        ("%", "%25"),
        (" ", "%20"),
        ("+", "%2B"),
        ("/", "%2F"),
        ("?", "%3F"),
        ("#", "%23"),
        ("&", "%26"),
    ):
        token = token.replace(ch, rep)
    return token


def parse_int_attr(dev: dict[str, Any], key: str) -> int | None:
    """Parse an integer AttrValue field from a K1 DevicesList entry."""
    obj = dev.get(key)
    if isinstance(obj, dict):
        raw_val = str(obj.get("AttrValue", "")).strip()
        try:
            return int(raw_val)
        except ValueError:
            return None
    return None


def parse_accessory(dev: dict[str, Any]) -> K1Accessory | None:
    """Convert a raw K1 DevicesList JSON object into a K1Accessory."""
    dev_id = str(dev.get("DevId", "")).strip()
    if not dev_id:
        return None
    name = str(dev.get("DevName") or f"Accessory {dev_id}").strip()
    nodes = dev.get("NodesList") or []
    node = nodes[0] if isinstance(nodes, list) and nodes else {}
    func_type = str(node.get("FuncType", "")).strip()
    value = str(node.get("Value", "0")).strip()
    uuid = str(node.get("UUID", "")).strip()
    offline = str(dev.get("OFFLine", "0")).strip() == "1"
    tamper_int = parse_int_attr(dev, "Tamper")

    return K1Accessory(
        dev_id=dev_id,
        name=name,
        func_type=func_type,
        value=value,
        offline=offline,
        battery=parse_int_attr(dev, "Battery"),
        signal=parse_int_attr(dev, "Signal"),
        tamper=(tamper_int == 1) if tamper_int is not None else None,
        uuid=uuid,
        raw=dev,
    )


def get_sub_topics(device_id: str) -> list[str]:
    """Return MQTT topics to subscribe to for a K1/K2 hub."""
    topics = [f"00s/01/x/300/{device_id}/set/#"]
    if "K001" in device_id:
        topics.append(f"00S/01/K/001/{device_id}/set/#")
    return topics


def get_pub_topic(device_id: str) -> str:
    """Return the MQTT command publish topic for a K1/K2 hub."""
    if "K001" in device_id:
        return f"00S/01/K/001/{device_id}/post/110"
    return f"00s/01/x/300/{device_id}/post/110"


def build_k1_command(
    device_id: str,
    client_id: str,
    username: str,
    subject: str,
    request: dict[str, Any],
) -> str:
    """Build a JSON command payload for the K1 hub."""
    return json.dumps(
        {
            "message": {
                "type": "broadcast",
                "to": device_id,
                "from": client_id,
                "username": username or "ha_smanos",
                "ack_mark": "0",
                "subject": subject,
                "request": request,
            }
        }
    )


async def async_cloud_login_and_list(
    session: aiohttp.ClientSession,
    email: str,
    password: str,
    bootstrap_host: str = BOOTSTRAP_HOST,
) -> tuple[str, list[K1HubInfo]]:
    """Authenticate against DreamCatcher cloud and return (am_token, hubs)."""
    dev_uuid = (
        f"11111111-1111-1111-1111-{random.randint(10_000_000, 99_999_999)}"
        "-com.smanos.smanos"
    )
    ts_ms = int(time.time() * 1000)
    reg_url = (
        f"{bootstrap_host}/uib/GET/userReg/{DCID_CUSTOMER}/{AM_PACKAGE}"
        f"/android/{dev_uuid}/192.168.1.1/{ts_ms}"
    )

    try:
        async with session.get(reg_url, ssl=False, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            if resp.status != 200:
                raise SmanosConnectionError(f"Bootstrap userReg failed with HTTP {resp.status}")
            reg_data = await resp.json(content_type=None)
    except aiohttp.ClientError as err:
        raise SmanosConnectionError(f"Cannot reach Smanos bootstrap server: {err}") from err

    uib = reg_data.get("uibReturn", reg_data)
    if isinstance(uib, str):
        uib = json.loads(uib)
    uac_host = uib.get("uacIP")
    raw_login_token = uib.get("token")
    if not uac_host or not raw_login_token:
        raise SmanosConnectionError("Malformed userReg response from Smanos bootstrap server")

    uac_base = f"https://{uac_host}" if not uac_host.startswith("http") else uac_host
    login_token = escape_smanos_token(raw_login_token)

    ts_s = int(time.time())
    login_url = (
        f"{uac_base}/uac/SET/userLogin/{DCID_CUSTOMER}/{AM_PACKAGE}"
        f"/{email}//{APP_VERSION}/{dev_uuid}"
        f"/{login_token}/{ts_s}/{APP_TYPE}/en/{APP_NAME}"
    )
    headers = {"dcsn": urllib.parse.quote_plus(password, safe="-_.*")}

    try:
        async with session.get(
            login_url, headers=headers, ssl=False, timeout=aiohttp.ClientTimeout(total=15)
        ) as resp:
            login_data = await resp.json(content_type=None)
            status = str(login_data.get("status", resp.status))
            if resp.status != 200 or status != "200" or not login_data.get("token"):
                if status in ("462", "466"):
                    raise SmanosAuthError(f"Invalid Smanos email or password (code {status})")
                raise SmanosAuthError(f"Smanos login rejected (HTTP {resp.status}, status={status})")
            am_token = escape_smanos_token(login_data["token"])
    except aiohttp.ClientError as err:
        raise SmanosConnectionError(f"Cannot reach Smanos login server: {err}") from err

    ts_s = int(time.time())
    list_url = (
        f"{uac_base}/uac/GET/listDevice/{DCID_CUSTOMER}/{AM_PACKAGE}"
        f"/{email}/{am_token}/{ts_s}"
    )
    try:
        async with session.get(list_url, ssl=False, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            if resp.status != 200:
                raise SmanosConnectionError(f"listDevice failed with HTTP {resp.status}")
            dev_resp = await resp.json(content_type=None)
    except aiohttp.ClientError as err:
        raise SmanosConnectionError(f"Cannot fetch Smanos device list: {err}") from err

    raw_list = dev_resp.get("list")
    items = raw_list.get("list", []) if isinstance(raw_list, dict) else (raw_list or [])
    hubs: list[K1HubInfo] = []
    for item in items:
        d = json.loads(item) if isinstance(item, str) else item
        if not isinstance(d, dict):
            continue
        did = str(d.get("gid") or d.get("deviceID") or "").strip()
        cmd_ip = str(d.get("cmdIP") or d.get("cmdDomain") or "").strip()
        if not did or not cmd_ip:
            continue
        hubs.append(
            K1HubInfo(
                device_id=did,
                name=str(d.get("deviceAlias") or d.get("nickName") or f"Smanos K1 ({did})").strip(),
                cmd_ip=cmd_ip,
                auth=str(d.get("auth") or "admin"),
            )
        )

    return am_token, hubs


class SmanosK1MqttClient:
    """Persistent MQTT client for a single Smanos K1/K2 hub."""

    def __init__(
        self,
        device_id: str,
        broker_host: str,
        broker_port: int,
        use_tls: bool,
        username: str | None,
        password: str | None,
        email: str,
        on_state_change: Callable[[], None],
        on_new_accessory: Callable[[K1Accessory], None],
        on_auth_error: Callable[[], None] | None = None,
    ) -> None:
        self.device_id = device_id
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.use_tls = use_tls
        self.username = username
        self.password = password
        self.email = email
        self._on_state_change = on_state_change
        self._on_new_accessory = on_new_accessory
        self._on_auth_error = on_auth_error

        self.app_client_id = f"android_{random.randint(100_000, 999_999)}"
        self.state = K1State()
        self._client: mqtt.Client | None = None

    def start(self) -> None:
        """Connect to the MQTT broker and start the background network loop."""
        client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=str(random.randint(10_000_000, 99_999_999)),
            protocol=mqtt.MQTTv311,
        )
        if self.username:
            client.username_pw_set(self.username, self.password)
        if self.use_tls:
            client.tls_set(cert_reqs=ssl.CERT_NONE)
            client.tls_insecure_set(True)

        client.on_connect = self._handle_connect
        client.on_message = self._handle_message
        client.on_disconnect = self._handle_disconnect
        client.reconnect_delay_set(min_delay=5, max_delay=60)
        client.connect_async(self.broker_host, self.broker_port, keepalive=30)
        client.loop_start()
        self._client = client

    def stop(self) -> None:
        """Disconnect and stop the background MQTT loop."""
        if self._client is not None:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            finally:
                self._client = None

    def request_refresh(self) -> None:
        """Send read-only queries for current alarm mode and all paired devices."""
        if self._client is None:
            return
        pub = get_pub_topic(self.device_id)
        self._client.publish(
            pub,
            build_k1_command(
                self.device_id,
                self.app_client_id,
                self.email,
                "zwave",
                {"action": "get_scene_current"},
            ),
            qos=0,
        )
        self._client.publish(
            pub,
            build_k1_command(
                self.device_id,
                self.app_client_id,
                self.email,
                "zwave",
                {"action": "get_all_devices", "status": "ok"},
            ),
            qos=0,
        )

    def set_scene(self, scene_id: str) -> None:
        """Set the K1 hub alarm mode (1=Home, 2=Disarm, 3=Away)."""
        if self._client is None:
            return
        pub = get_pub_topic(self.device_id)
        self._client.publish(
            pub,
            build_k1_command(
                self.device_id,
                self.app_client_id,
                self.email,
                "zwave",
                {"action": "set_scene_current", "NewSceneId": scene_id},
            ),
            qos=0,
        )

    @staticmethod
    def is_auth_failure(reason_code: Any) -> bool:
        """Return True when a paho-mqtt reason code indicates bad/expired credentials."""
        if reason_code is None:
            return False
        val = getattr(reason_code, "value", reason_code)
        if val in (4, 5, 134, 135):
            return True
        text = str(reason_code).lower()
        return any(k in text for k in ("not authorized", "bad user name", "bad username"))

    def _handle_connect(
        self,
        client: mqtt.Client,
        userdata: Any,
        flags: Any,
        reason_code: Any,
        properties: Any = None,
    ) -> None:
        if self.is_auth_failure(reason_code):
            _LOGGER.warning(
                "Smanos K1 MQTT auth failed for %s (rc=%s); requesting token refresh",
                self.device_id,
                reason_code,
            )
            self.state.online = False
            self._on_state_change()
            if self._on_auth_error is not None:
                self._on_auth_error()
            return
        _LOGGER.info(
            "Connected to Smanos K1 MQTT %s:%d for %s (rc=%s)",
            self.broker_host,
            self.broker_port,
            self.device_id,
            reason_code,
        )
        for topic in get_sub_topics(self.device_id):
            client.subscribe(topic)
        self.state.online = True
        self._on_state_change()
        self.request_refresh()

    def _handle_disconnect(
        self,
        client: mqtt.Client,
        userdata: Any,
        flags: Any,
        reason_code: Any = None,
        properties: Any = None,
    ) -> None:
        _LOGGER.warning("Disconnected from Smanos K1 MQTT for %s (rc=%s)", self.device_id, reason_code)
        self.state.online = False
        self._on_state_change()
        if self.is_auth_failure(reason_code) and self._on_auth_error is not None:
            self._on_auth_error()

    def _handle_message(self, client: mqtt.Client, userdata: Any, msg: mqtt.MQTTMessage) -> None:
        payload_str = msg.payload.decode("utf-8", errors="replace")
        self.process_payload(msg.topic, payload_str)

    def process_payload(self, topic: str, payload_str: str) -> None:
        """Parse an incoming MQTT payload and update state."""
        try:
            data = json.loads(payload_str)
        except ValueError:
            _LOGGER.debug("Ignoring non-JSON message on %s", topic)
            return

        if not isinstance(data, dict):
            return

        # /set/s2c online/offline status
        if data.get("msg") == "online":
            self.state.online = str(data.get("param", "0")) == "1"
            self._on_state_change()
            return

        msg = data.get("message")
        resp = msg.get("response") if isinstance(msg, dict) else data
        if isinstance(resp, str):
            try:
                resp = json.loads(resp)
            except ValueError:
                return
        if not isinstance(resp, dict):
            return

        action = str(resp.get("action", ""))

        # /set/100 status_info
        if action == "status_info":
            self.state.online = str(resp.get("online", "0")) == "1"
            self._on_state_change()
            return

        # /set/101 alarm or sensor push event
        if topic.endswith("/101") or "itemEvent" in resp:
            item_name = str(resp.get("itemName") or "K1 Event").strip()
            raw_event = str(resp.get("itemEvent", "")).strip()
            event_label = decode_item_event(raw_event)
            if event_label and item_name:
                summary = f"{event_label} ({item_name})"
            elif event_label:
                summary = event_label
            else:
                summary = item_name
            attrs = dict(resp)
            if event_label:
                attrs["event_name"] = event_label
            self.state.last_event_summary = summary[:255]
            self.state.last_event_attrs = attrs
            self._on_state_change()
            self.request_refresh()
            return

        # SceneUpdate / CurrentSceneId
        if "CurrentSceneId" in resp or action == "SceneUpdate":
            if "CurrentSceneId" in resp:
                self.state.current_scene = str(resp["CurrentSceneId"])
            if "AlarmState" in resp:
                self.state.alarm_state = str(resp["AlarmState"])
            self.state.online = True
            self._on_state_change()
            return

        # DevicesList (from get_all_devices)
        if isinstance(resp.get("DevicesList"), list):
            for raw_dev in resp["DevicesList"]:
                if not isinstance(raw_dev, dict):
                    continue
                acc = parse_accessory(raw_dev)
                if acc is None:
                    continue
                is_new = acc.dev_id not in self.state.accessories
                self.state.accessories[acc.dev_id] = acc
                if is_new:
                    self._on_new_accessory(acc)
            self._on_state_change()
