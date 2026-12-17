"""Unit tests for the Smanos K1 protocol client (no HA runtime required)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest

# Load const.py and client.py directly without requiring homeassistant installed
PKG_ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "smanos_k1"
pkg = types.ModuleType("smanos_k1")
pkg.__path__ = [str(PKG_ROOT)]
sys.modules["smanos_k1"] = pkg

for mod_name in ("const", "client"):
    spec = importlib.util.spec_from_file_location(f"smanos_k1.{mod_name}", PKG_ROOT / f"{mod_name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"smanos_k1.{mod_name}"] = mod
    spec.loader.exec_module(mod)

client_mod = sys.modules["smanos_k1.client"]
const_mod = sys.modules["smanos_k1.const"]


class TestSmanosK1Client(unittest.TestCase):
    def test_escape_smanos_token(self) -> None:
        self.assertEqual(
            client_mod.escape_smanos_token("a%b c+d/e?f#g&h"),
            "a%25b%20c%2Bd%2Fe%3Ff%23g%26h",
        )

    def test_topics_standard_and_k001(self) -> None:
        self.assertEqual(
            client_mod.get_pub_topic("0100100001"),
            "00s/01/x/300/0100100001/post/110",
        )
        self.assertEqual(
            client_mod.get_sub_topics("0100100001"),
            ["00s/01/x/300/0100100001/set/#"],
        )
        self.assertEqual(
            client_mod.get_pub_topic("K001ABCDEF"),
            "00S/01/K/001/K001ABCDEF/post/110",
        )
        self.assertIn(
            "00S/01/K/001/K001ABCDEF/set/#",
            client_mod.get_sub_topics("K001ABCDEF"),
        )

    def test_parse_accessory_door(self) -> None:
        raw = {
            "DevId": "258",
            "DevName": "Front Door",
            "OFFLine": "0",
            "NodesList": [{"FuncType": "SD", "Value": "1", "UUID": "67240449"}],
            "Battery": {"AttrValue": "95  "},
            "Signal": {"AttrValue": "100  "},
            "Tamper": {"AttrValue": "0   "},
        }
        acc = client_mod.parse_accessory(raw)
        assert acc is not None
        self.assertEqual(acc.dev_id, "258")
        self.assertEqual(acc.name, "Front Door")
        self.assertEqual(acc.func_type, const_mod.FUNC_DOOR)
        self.assertTrue(acc.is_triggered)
        self.assertFalse(acc.offline)
        self.assertEqual(acc.battery, 95)
        self.assertEqual(acc.signal, 100)
        self.assertFalse(acc.tamper)

    def test_process_scene_and_devices_payloads(self) -> None:
        state_calls = []
        new_accs = []
        c = client_mod.SmanosK1MqttClient(
            device_id="0100100001",
            broker_host="127.0.0.1",
            broker_port=8883,
            use_tls=True,
            username="u",
            password="p",
            email="test@example.com",
            on_state_change=lambda: state_calls.append(1),
            on_new_accessory=lambda a: new_accs.append(a.dev_id),
        )

        scene_msg = json.dumps(
            {
                "message": {
                    "response": {
                        "action": "SceneUpdate",
                        "CurrentSceneId": "3",
                        "AlarmState": "0",
                    }
                }
            }
        )
        c.process_payload("00s/01/x/300/0100100001/set/111", scene_msg)
        self.assertTrue(c.state.online)
        self.assertEqual(c.state.current_scene, const_mod.SCENE_AWAY)
        self.assertEqual(c.state.alarm_state, "0")

        dev_msg = json.dumps(
            {
                "message": {
                    "response": {
                        "action": "get_all_devices",
                        "DevicesList": [
                            {
                                "DevId": "264",
                                "DevName": "Back Door",
                                "OFFLine": "0",
                                "NodesList": [{"FuncType": "SD", "Value": "0"}],
                                "Battery": {"AttrValue": "80 "},
                                "Signal": {"AttrValue": "100 "},
                                "Tamper": {"AttrValue": "0 "},
                            }
                        ],
                    }
                }
            }
        )
        c.process_payload("00s/01/x/300/0100100001/set/111", dev_msg)
        self.assertEqual(new_accs, ["264"])
        self.assertIn("264", c.state.accessories)
        self.assertEqual(c.state.accessories["264"].battery, 80)

        # Online/offline s2c payload
        c.process_payload(
            "00s/01/x/300/0100100001/set/s2c",
            json.dumps({"deviceID": "0100100001", "msg": "online", "param": "0"}),
        )
        self.assertFalse(c.state.online)

        # /set/101 push event decoding
        c.process_payload(
            "00s/01/x/300/0100100001/set/101",
            json.dumps(
                {
                    "message": {
                        "response": {
                            "itemName": "user@example.com",
                            "itemEvent": "12",
                        }
                    }
                }
            ),
        )
        self.assertEqual(c.state.last_event_summary, "Disarmed (user@example.com)")
        self.assertEqual(c.state.last_event_attrs["event_name"], "Disarmed")

    def test_auth_failure_detection(self) -> None:
        self.assertTrue(client_mod.SmanosK1MqttClient.is_auth_failure(5))
        self.assertTrue(client_mod.SmanosK1MqttClient.is_auth_failure("Not authorized"))
        self.assertTrue(client_mod.SmanosK1MqttClient.is_auth_failure("Bad user name or password"))
        self.assertFalse(client_mod.SmanosK1MqttClient.is_auth_failure(0))
        self.assertFalse(client_mod.SmanosK1MqttClient.is_auth_failure("Success"))


if __name__ == "__main__":
    unittest.main()
