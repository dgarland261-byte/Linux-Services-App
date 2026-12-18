import unittest
from unittest.mock import patch, call

from PySide6.QtTest import QTest
from services import QApplication, Dashboard, QMessageBox, inventory

app = QApplication.instance() or QApplication([])
FILES = '[{"unit_file":"relay.service","state":"enabled"}]'
UNITS = '[{"unit":"relay.service","sub":"running","description":"Example daemon"}]'


class ServicesTest(unittest.TestCase):
    @patch("services.systemctl", side_effect=[FILES, RuntimeError("offline")])
    def test_offline(self, command):
        rows, error = inventory()
        self.assertEqual(error, "offline")
        self.assertEqual(rows["relay.service"], ("Unknown", "enabled", ""))

    def wait_ready(self, window):
        for _ in range(100):
            if not window.busy:
                return
            QTest.qWait(20)
        self.fail("Worker did not finish")

    @patch("services.systemctl", side_effect=[FILES, UNITS, "", FILES, "[]"])
    def test_search_confirmation_and_refresh(self, command):
        window = Dashboard()
        self.addCleanup(window.close)
        self.addCleanup(window.pool.shutdown)
        self.wait_ready(window)
        window.search.setText("missing")
        self.assertEqual(window.table.rowCount(), 0)
        window.search.setText("DAEMON")
        window.state.setCurrentText("Running")
        self.assertEqual(window.table.rowCount(), 1)
        window.table.selectRow(0)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.No):
            window.buttons[1].click()
        self.assertEqual(command.call_count, 2)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            window.buttons[1].click()
        self.wait_ready(window)
        self.assertEqual(command.call_args_list[2], call("stop", "--", "relay.service"))
        self.assertEqual(window.rows["relay.service"][0], "Unloaded")
        self.assertEqual(window.table.rowCount(), 0)
        self.assertFalse(window.buttons[1].isEnabled())
