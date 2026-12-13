#!/usr/bin/env python3
"""Tests of how the admin pictures are taken from recordings.

    python3 -m unittest discover -s site -p 'test_refresh_shots.py'
"""

import json
import pathlib
import tempfile
import unittest
import urllib.error
import urllib.request

import admin_replay
import refresh_shots

#: A contract in the shape interface/answers.d.ts gives it.
CONTRACT_TEXT = """
export interface GetAnswers {
  "/api/status": StatusAnswer;
  "/api/pi": PiAnswer;
}

export interface PostAnswers {
  "/api/machine": MachineAnswer;
}
"""

#: How long a test waits for the replay to answer, in seconds.
ANSWER_SECONDS = 5


def recording_with(**answers):
    """A recording that answers each GET path given with its JSON."""
    return {"answers": {admin_replay.request_key("GET", path.replace("_", "/")): {
        "status": 200, "type": admin_replay.JSON_TYPE, "json": body}
        for path, body in answers.items()}}


class ContractTest(unittest.TestCase):
    def test_the_routes_are_those_of_get_answers(self):
        self.assertEqual(admin_replay.contract_routes(CONTRACT_TEXT), ["/api/status", "/api/pi"])

    def test_a_contract_without_get_answers_is_refused(self):
        with self.assertRaises(ValueError):
            admin_replay.contract_routes("export interface PostAnswers {\n}")

    def test_a_route_the_recording_lacks_is_missing(self):
        recording = recording_with(_api_status={})
        self.assertEqual(admin_replay.missing_routes(recording, ["/api/status", "/api/pi"]), ["/api/pi"])


class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.web = pathlib.Path(tempfile.mkdtemp())
        (self.web / "index.html").write_text("<title>desk</title>")
        recording = recording_with(_api_pi={"product": "Previously BM", "version": "0.2.2"})
        recording["answers"]["GET /api/activity/stream"] = {
            "status": 200, "type": admin_replay.EVENT_STREAM,
            "stream": [[0, "event: rest\ndata: {}\n\n"]]}
        self.replay = admin_replay.Replay(self.web, recording, "0.3.0").start()

    def tearDown(self):
        self.replay.shutdown()
        self.replay.server_close()

    def asked(self, path):
        with urllib.request.urlopen(self.replay.url + path, timeout=ANSWER_SECONDS) as answer:
            return answer.read()

    def test_the_interface_is_served_from_its_folder(self):
        self.assertEqual(self.asked(""), b"<title>desk</title>")

    def test_the_pi_names_the_release_being_pictured(self):
        self.assertEqual(json.loads(self.asked("api/pi")),
                         {"product": "Previously BM", "version": "0.3.0"})

    def test_a_question_the_recording_lacks_is_noted(self):
        with self.assertRaises(urllib.error.HTTPError) as refused:
            self.asked("api/files")
        refused.exception.close()
        self.assertEqual(self.replay.unanswered, {"GET /api/files"})

    def test_a_stream_plays_again_from_its_start(self):
        with urllib.request.urlopen(self.replay.url + "api/activity/stream",
                                    timeout=ANSWER_SECONDS) as answer:
            self.assertEqual(answer.read(44), b"event: rest\ndata: {}\n\n" * 2)


class AsReleasedTest(unittest.TestCase):
    def test_the_update_names_the_release_installed_and_current(self):
        self.assertEqual(admin_replay.as_released("GET /api/update?check=1",
                                                  {"installed": None, "published": "1.12.4", "newer": True},
                                                  "1.13.0"),
                         {"installed": "1.13.0", "published": "1.13.0", "newer": False})


class OnTheBoardTest(unittest.TestCase):
    def test_the_board_readings_come_from_the_pi(self):
        mac = recording_with(_api_pi={"product": "Previously", "model": None, "sound": None},
                             _api_status={"running": False, "ready": {
                                 "emulator": False, "system": True, "configuration": True,
                                 "set_up": False}})
        pi = recording_with(_api_pi={name: name for name in refresh_shots.PI_READINGS},
                            _api_status={"running": True, "console_active": True,
                                         "uptime_seconds": 60, "boot": "b"},
                            _api_activity={"cores": [1]}, _api_notifications={"notifications": []})
        pi["answers"]["GET /api/activity/stream"] = {"status": 200, "type": "", "stream": []}
        answers = refresh_shots.on_the_board(mac, pi)["answers"]
        self.assertEqual(answers["GET /api/pi"]["json"]["model"], "model")
        self.assertEqual(answers["GET /api/pi"]["json"]["product"], "Previously")
        self.assertEqual(answers["GET /api/pi"]["json"]["sound"], refresh_shots.QUIET_CARD)
        self.assertTrue(answers["GET /api/status"]["json"]["running"])
        self.assertTrue(answers["GET /api/status"]["json"]["ready"]["set_up"])
        self.assertEqual(answers["GET /api/activity"]["json"], {"cores": [1]})


class RecordingsTest(unittest.TestCase):
    def test_each_recording_is_of_its_own_version(self):
        for version in refresh_shots.VERSIONS:
            pi = admin_replay.read_recording(version.recording)["answers"]["GET /api/pi"]["json"]
            self.assertEqual(pi["product"], version.product, version.key)

    def test_each_recording_answers_what_its_pinned_interface_reads(self):
        for version in refresh_shots.VERSIONS:
            tag = refresh_shots.newest_tag(version)
            if tag is None:
                self.skipTest("GitHub does not answer")
            with tempfile.TemporaryDirectory() as folder:
                interface = refresh_shots.interface_of(version, tag, folder)
                routes = admin_replay.contract_routes((interface / admin_replay.CONTRACT).read_text())
            recording = admin_replay.read_recording(version.recording)
            self.assertEqual(admin_replay.missing_routes(recording, routes), [], version.key)


if __name__ == "__main__":
    unittest.main()
