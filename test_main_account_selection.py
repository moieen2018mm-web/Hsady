import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import main


def link(number):
    return f"https://t.me/{main.TARGET_CHANNEL}/{number}"


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.state = tempfile.TemporaryDirectory()
        self.clock = [1_000_000]
        self.sender = MagicMock(return_value="ok")
        accounts = [(n, f"user-{n}", f"pw-{n}") for n in (1, 2, 3)]
        patches = [
            patch.object(main, "SCHEDULE_PATH", os.path.join(self.state.name, "s.json")),
            patch("main.load_accounts", return_value=accounts),
            patch("main.time.time", side_effect=lambda: self.clock[0]),
        ]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        browser = patch("main.BrowserSender").start()
        self.addCleanup(patch.stopall)
        browser.return_value.__enter__.return_value = self.sender
        self.browser = browser
        self.addCleanup(self.state.cleanup)

    def run_main(self, new):
        self.sender.reset_mock()
        with patch("main.pull_once", return_value=new):
            self.assertEqual(main.main(), 0)
        return [c.args[0] for c in self.sender.call_args_list]

    def test_two_passes_one_hour_apart_with_different_accounts(self):
        counts = []
        for new in ([link(40000)], [], [], []):
            counts.append(len(self.run_main(new)))
            self.clock[0] += 1800
        self.assertEqual(counts, [1, 0, 1, 0])
        users = [c.args[0] for c in self.browser.call_args_list]
        self.assertEqual(len(set(users)), 2)
        self.assertEqual(main.load_schedule(), {})

    def test_cap_prefers_new_and_newest(self):
        sent = self.run_main([link(n) for n in range(40000, 40030)])
        self.assertEqual(len(sent), 18)
        self.assertEqual(set(sent), {link(n) for n in range(40012, 40030)})

    def test_old_links_are_dropped(self):
        self.run_main([link(n) for n in range(40000, 40030)])
        self.clock[0] += main.MAX_AGE + 60
        self.assertEqual(self.run_main([]), [])
        self.assertEqual(main.load_schedule(), {})


if __name__ == "__main__":
    unittest.main()
