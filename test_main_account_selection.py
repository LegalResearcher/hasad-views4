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
        browser.side_effect = self.session
        self.calls = []
        self.browser = browser
        self.addCleanup(self.state.cleanup)

    def session(self, username, password):
        box = MagicMock()
        box.__enter__.return_value = lambda url: (self.calls.append((username, url)), "ok")[1]
        return box

    def run_main(self, new):
        self.calls.clear()
        with patch("main.pull_once", return_value=new):
            self.assertEqual(main.main(), 0)
        return list(self.calls)

    def test_each_link_goes_through_all_accounts_in_order(self):
        sent = self.run_main([link(40001), link(40000)])
        self.assertEqual(sent, [(f"user-{n}", link(p)) for p in (40001, 40000) for n in (1, 2, 3)])
        self.assertEqual(main.load_schedule(), {})

    def test_cap_keeps_the_rest_for_the_next_run(self):
        self.assertEqual(len(self.run_main([link(n) for n in range(40000, 40008)])), 18)
        self.assertEqual(len(self.run_main([])), 6)

    def test_old_links_are_dropped(self):
        self.run_main([link(n) for n in range(40000, 40008)])
        self.clock[0] += main.MAX_AGE + 60
        self.assertEqual(self.run_main([]), [])
        self.assertEqual(main.load_schedule(), {})


if __name__ == "__main__":
    unittest.main()
