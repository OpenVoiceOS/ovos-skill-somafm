"""The installed package, without the help of the source tree."""
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from ovos_utils.fakebus import FakeBus
from requests import Response, Session

CHANNELS = b"""<channels>
<channel id="groovesalad"><title>Groove Salad</title></channel>
<channel id="secretagent"><title>Secret Agent</title></channel>
</channels>"""


class TransportError(Exception):
    """radiosoma can use another client than requests, with its own errors."""


class TestInstalledSkill(unittest.TestCase):
    def test_imports_outside_the_source_tree(self):
        with tempfile.TemporaryDirectory() as empty:
            result = subprocess.run([sys.executable, "-E", "-c", "import skill_ovos_somafm"],
                                    cwd=empty, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr[-600:])

    def test_loads_while_somafm_does_not_answer(self):
        from skill_ovos_somafm import SomaFMSkill
        bus, keywords = FakeBus(), {}
        bus.on("ovos.common_play.register_keyword",
               lambda m: keywords.update({m.data["label"]: m.data}))
        feed = Response()
        feed.status_code = 200
        feed._content = CHANNELS
        with patch.object(Session, "get", side_effect=[TransportError, feed]), \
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
