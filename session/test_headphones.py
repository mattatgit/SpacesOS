"""No host services. Verify connection intent separately from graph readiness."""

import unittest
from threading import Event
from unittest.mock import Mock, patch
import headphones as h

PATH = "/org/bluez/hci0/dev_AA_BB"
DEVICE = dict(Connected=True, Paired=True, UUIDs=[h.A2DP_SINK])
SINK = dict(device="AA_BB", id="instance", active=False, node="52")


class TestHeadphones(unittest.TestCase):
    def setUp(self):
        self.stop = Mock()
        self.stop.wait.return_value = self.stop.is_set.return_value = False
        self.profile = Mock()
        self.device = Mock(return_value=DEVICE)

    def route(self, graphs):
        with (
            patch.object(h, "outputs", side_effect=graphs),
            patch.object(h, "run") as self.run_command,
        ):
            return h.route(PATH, self.stop, self.device, self.profile)

    def test_normal_registration_no_profile(self):
        self.assertTrue(self.route([[SINK], [SINK]]))
        self.profile.assert_not_called()
        self.run_command.assert_called_once_with("wpctl", "set-default", "52")

    def test_late_sink_single_profile(self):
        self.assertTrue(self.route([[], [], [SINK], [SINK]]))
        self.profile.assert_called_once_with(PATH)

    def test_missing_or_wrong_sink(self):
        self.assertFalse(self.route([[dict(SINK, device="CC_DD")]] * 3))
        self.profile.assert_called_once_with(PATH)
        self.run_command.assert_not_called()

    def test_manual_choice_and_disconnect(self):
        self.stop.is_set.side_effect = [False, True]
        self.assertFalse(self.route([[SINK], [SINK]]))
        self.run_command.assert_not_called()
        self.stop.is_set.side_effect = None
        self.device.return_value = dict(DEVICE, Connected=False)
        self.assertFalse(self.route([]))
        self.profile.assert_not_called()

    def test_cancel_during_last_device_read(self):
        for reads, graphs in [(2, [[]]), (3, [[SINK], [SINK]])]:
            self.stop.is_set.return_value = False

            def read(path):
                if self.device.call_count == reads:
                    self.stop.is_set.return_value = True
                return DEVICE

            self.device.reset_mock()
            self.device.side_effect = read
            self.assertFalse(self.route(graphs))
            self.profile.assert_not_called()
            self.run_command.assert_not_called()

    def test_manual_wins_over_inflight_write(self):
        monitor = h.Monitor.__new__(h.Monitor)
        monitor.cancelled = Event()
        entered, release = Event(), Event()
        order = []

        def write():
            entered.set()
            release.wait(2)
            order.append("auto")

        with (
            h.ThreadPoolExecutor(1) as monitor.pool,
            patch.object(h, "outputs", return_value=[SINK]),
            patch.object(
                h, "adjust", side_effect=lambda op, token, known: order.append(token)
            ),
            patch.object(h.GLib, "idle_add"),
        ):
            monitor.pending = monitor.pool.submit(write)
            self.assertTrue(entered.wait(1))
            monitor.manual("earlier")
            monitor.manual("speaker")
            self.assertTrue(monitor.cancelled.is_set())
            release.set()
            monitor.selection.result(2)
        self.assertEqual(order, ["auto", "earlier", "speaker"])

    def test_stale_and_ambiguous(self):
        self.assertFalse(
            self.route(
                [[SINK], [dict(SINK, id="replacement")], [SINK, SINK], [SINK, SINK]]
            )
        )
        self.run_command.assert_not_called()

    def test_service_loss_does_not_repair_blindly(self):
        self.assertFalse(self.route([OSError()] * 3))
        self.profile.assert_not_called()
        self.run_command.assert_not_called()


if __name__ == "__main__":
    unittest.main()
