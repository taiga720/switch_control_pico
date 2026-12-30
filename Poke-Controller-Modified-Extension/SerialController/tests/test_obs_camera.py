import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ObsCamera


class FakeWebSocket:
    def __init__(self, hello, request_response):
        self.messages = [json.dumps({"op": 0, "d": hello})]
        self.request_response = request_response
        self.sent = []
        self.closed = False

    def recv(self):
        return self.messages.pop(0)

    def send(self, raw_message):
        message = json.loads(raw_message)
        self.sent.append(message)
        if message["op"] == 1:
            self.messages.append(json.dumps({"op": 2, "d": {"negotiatedRpcVersion": 1}}))
        elif message["op"] == 6:
            response = self.request_response
            response["d"]["requestId"] = message["d"]["requestId"]
            self.messages.append(json.dumps(response))

    def close(self):
        self.closed = True


class ToggleVirtualCameraTests(unittest.TestCase):
    def make_response(self, active=True):
        return {
            "op": 7,
            "d": {
                "requestStatus": {"result": True, "code": 100},
                "responseData": {"outputActive": active},
            },
        }

    def test_toggles_camera_and_returns_new_state(self):
        connection = FakeWebSocket({"rpcVersion": 1}, self.make_response())
        with patch("websocket.create_connection", return_value=connection):
            self.assertTrue(ObsCamera.toggle_virtual_camera())

        request = next(message for message in connection.sent if message["op"] == 6)
        self.assertEqual(request["d"]["requestType"], "ToggleVirtualCam")
        self.assertTrue(connection.closed)

    def test_requests_password_when_obs_requires_authentication(self):
        connection = FakeWebSocket(
            {"rpcVersion": 1, "authentication": {"salt": "salt", "challenge": "challenge"}},
            self.make_response(),
        )
        with patch("websocket.create_connection", return_value=connection):
            with self.assertRaises(ObsCamera.ObsCameraAuthenticationRequired):
                ObsCamera.toggle_virtual_camera()
        self.assertTrue(connection.closed)

    def test_uses_password_for_obs_authentication(self):
        authentication = {"salt": "salt", "challenge": "challenge"}
        connection = FakeWebSocket(
            {"rpcVersion": 1, "authentication": authentication},
            self.make_response(active=False),
        )
        with patch("websocket.create_connection", return_value=connection):
            self.assertFalse(ObsCamera.toggle_virtual_camera("test-password"))

        identify = next(message for message in connection.sent if message["op"] == 1)
        self.assertEqual(
            identify["d"]["authentication"],
            ObsCamera._obs_authentication("test-password", authentication),
        )

    def test_reports_obs_request_failure(self):
        response = {
            "op": 7,
            "d": {
                "requestStatus": {"result": False, "code": 500, "comment": "Virtual camera unavailable"},
            },
        }
        connection = FakeWebSocket({"rpcVersion": 1}, response)
        with patch("websocket.create_connection", return_value=connection):
            with self.assertRaisesRegex(ObsCamera.ObsCameraError, "Virtual camera unavailable"):
                ObsCamera.toggle_virtual_camera()


if __name__ == "__main__":
    unittest.main()
