import QtQuick
import QtTest
import ".."

Item {
    width: 600; height: 680
    SessionCard { id: card; family: "sans-serif"; anchors.centerIn: parent }
    SignalSpy { id: confirmed; target: card; signalName: "confirmed" }
    SignalSpy { id: cancelled; target: card; signalName: "cancelled" }
    TestCase {
        name: "SessionCard"
        when: windowShown
        function init() {
            card.choose(false);
            card.textScale = 1;
            confirmed.clear();
            cancelled.clear();
        }
        function test_defaultAndDuplicate() {
            card.present("unknown");
            verify(!card.opened);
            card.present("logout");
            card.present("reboot");
            compare(card.action, "logout");
            verify(findChild(card, "session-cancel").activeFocus);
            keyClick(Qt.Key_Return);
            compare(cancelled.count, 1);
            compare(confirmed.count, 0);
        }
        function test_heldAndEscape() {
            card.present("poweroff");
            keyClick(Qt.Key_Tab);
            verify(card.confirming);
            keyRelease(Qt.Key_Return);
            verify(card.opened);
            keyPress(Qt.Key_Return);
            wait(550);
            compare(confirmed.count, 0);
            keyClick(Qt.Key_Escape);
            keyRelease(Qt.Key_Return);
            compare(confirmed.count, 0);
            compare(cancelled.count, 1);
        }
        function test_clickOnlyOnce() {
            card.present("reboot");
            const target = findChild(card, "session-confirm");
            mouseClick(target, 2, 2);
            mouseClick(target, 2, 2);
            compare(confirmed.count, 1);
            compare(confirmed.signalArguments[0][0], "reboot");
        }
        function test_scaled() {
            card.present("poweroff");
            const reminder = findChild(card, "session-reminder");
            const button = findChild(card, "session-confirm");
            compare(button.width, 144);
            compare(button.height, 56);
            compare(card.width, 320);
            compare(card.height, 320);
            for (const scale of [1, 1.5, 2]) {
                card.textScale = scale;
                wait(20);
                verify(reminder.y + reminder.height < button.y);
            }
            verify(card.opened);
            compare(confirmed.count, 0);
        }
    }
}
