import QtQuick
import QtTest
import ".."

Item {
    width: 240
    height: 128

    SpaceBarButton {
        id: button
        width: 72
        text: "Recents"
    }
    SignalSpy { id: presses; target: button; signalName: "clicked" }
    SignalSpy { id: actions; target: button; signalName: "activated" }
    Item { id: otherAnchor }

    TestCase {
        name: "SpaceBarTargets"
        when: windowShown

        function init() {
            wait(60);
            button.dismissed = null;
            actions.clear();
        }

        function test_repeatAfterRelease() {
            mouseClick(button, 24, 20);
            wait(7);
            mouseClick(button, 24, 20);
            tryCompare(actions, "count", 1);
            wait(70);
            compare(actions.count, 1);
            mouseClick(button, 24, 20);
            tryCompare(actions, "count", 2);
        }

        function test_popupHandoff() {
            button.canceled();
            button.dismissed = button;
            button.canceled();
            wait(70);
            compare(actions.count, 0);
            button.dismissed = otherAnchor;
            button.canceled();
            tryCompare(actions, "count", 1);
        }

        function test_edgeClicks() {
            compare(button.height, 48);
            compare(button.background.y, 8);
            compare(button.background.height, 32);
            compare(button.popupAnchor.y + button.popupAnchor.height, 40);
            for (const y of [0, 7, 8, 24, 39, 40, 47]) {
                presses.clear();
                mousePress(button, 36, y);
                verify(button.down);
                compare(presses.count, 0);
                mouseRelease(button, 36, y);
                compare(presses.count, 1);
                verify(!button.down);
            }
            mouseClick(button, 36, 48);
            compare(presses.count, 1);
        }
    }
}
