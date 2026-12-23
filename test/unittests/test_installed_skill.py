"""The installed package, without the help of the source tree."""
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from ovos_utils.fakebus import FakeBus
from requests import ConnectionError, Response, Session

CHANNELS = b"""<channels>
<channel id="groovesalad"><title>Groove Salad</title></channel>
<channel id="secretagent"><title>Secret Agent</title></channel>
</channels>"""


def answer(status, body):
    response = Response()
    response.status_code = status
    response._content = body
    return response


class TestInstalledSkill(unittest.TestCase):
    def test_imports_outside_the_source_tree(self):
        with tempfile.TemporaryDirectory() as empty:
            result = subprocess.run([sys.executable, "-E", "-c", "import skill_ovos_somafm"],
                                    cwd=empty, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr[-600:])

    def test_loads_while_somafm_does_not_answer(self):
        """Only the HTTP request is replaced, the rest is the installed radiosoma."""
        for failure in (answer(503, b"<html>Service Unavailable</html>"),
                        answer(503, b""),
                        ConnectionError("no route to host")):
            with self.subTest(failure=failure):
                self.assert_loads_and_tries_again(failure)

    def assert_loads_and_tries_again(self, failure):
        from skill_ovos_somafm import SomaFMSkill
        bus, keywords = FakeBus(), {}
        bus.on("ovos.common_play.register_keyword",
               lambda m: keywords.update({m.data["label"]: m.data}))
        with patch.object(Session, "request", side_effect=[failure, answer(200, CHANNELS)]), \
                patch.object(SomaFMSkill, "schedule_event", autospec=True) as schedule:
            skill = SomaFMSkill(bus=bus, skill_id="somafm.test")
            self.addCleanup(skill.default_shutdown)
            self.assertEqual(list(keywords), ["radio_streaming_provider"])
            schedule.assert_called_once()

            _, retry, _ = schedule.call_args.args
            retry()
            schedule.assert_called_once()
        self.assertEqual(sorted(keywords["radio_station"]["samples"]),
                         ["Groove Salad", "Secret Agent"])


if __name__ == "__main__":
    unittest.main()
