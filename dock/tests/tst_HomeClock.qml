import QtQuick
import QtTest
import ".."

Item {
    width: 160; height: 160
    QtObject {
        id: prefs
        property var values: ({})
        function value(name, fallback) { return values[name] ?? fallback; }
        function setValue(name, data) { values[name] = data; }
        function sync() {}
    }
    WidgetPlacement {
        id: slot
        settings: prefs
        widgetId: "clock"
        spaceId: "home"
        area: Qt.rect(0,48,1280,680)
    }
    AnalogueDial {
        id: dial
        anchors.fill: parent
        family: "sans-serif"; ink: "white"
        time: new Date(2026, 0, 1, 12, 0, 0)
    }
    TestCase {
        name: "HomeClock"
        when: windowShown
        function init() {
            prefs.values = {};
            slot.spaceId = "home";
            slot.area = Qt.rect(0,48,1280,680);
            slot.restore();
        }
        function test_optInAndIsolation() {
            verify(!slot.added);
            compare(Object.keys(prefs.values).length, 0);
            slot.setAdded(true);
            slot.drag(360, 178);
            slot.commit();
            slot.spaceId = "ithos";
            verify(!slot.added);
            compare(slot.cell, Qt.point(0,0));
            slot.spaceId = "home";
            verify(slot.added);
            compare(slot.cell, Qt.point(2,1));
            slot.setAdded(false);
            slot.restore();
            verify(!slot.added);
            slot.setAdded(true);
            compare(slot.cell, Qt.point(2,1));
            compare(Object.keys(prefs.values).length, 1);
        }
        function test_gridAndCancel() {
            slot.setAdded(true);
            compare(slot.position, Qt.point(24,72));
            compare(slot.size + slot.stride, 344);
            slot.drag(91, 92);
            compare(slot.pending, Qt.point(0,1));
            compare(slot.face, Qt.point(115,164));
            compare(slot.destination, Qt.point(24,256));
            slot.handleKey({key: Qt.Key_Escape});
            slot.commit();
            compare(slot.cell, Qt.point(0,0));
            slot.drag(9999, 9999);
            slot.commit();
            compare(slot.cell, Qt.point(5,2));
            slot.drag(-9999, -9999);
            slot.commit();
            compare(slot.cell, Qt.point(0,0));
        }
        function test_resizeKeepsPreference() {
            slot.setAdded(true);
            slot.drag(9999, 9999);
            slot.commit();
            const stored = prefs.values[slot.key];
            slot.drag(-130,0);
            slot.area = Qt.rect(0,48,162,160);
            verify(!slot.editing && slot.fits);
            compare(slot.position, Qt.point(1,48));
            slot.area = Qt.rect(0,48,162,159);
            verify(!slot.fits);
            compare(prefs.values[slot.key], stored);
            slot.area = Qt.rect(0,48,1280,680);
            compare(slot.cell, Qt.point(5,2));
        }
        function test_keyboard() {
            slot.setAdded(true);
            slot.beginKeyboard();
            for (const key of [Qt.Key_Right, Qt.Key_Down, Qt.Key_Return]) slot.handleKey({key});
            compare(slot.cell, Qt.point(1,1));
            slot.beginKeyboard();
            for (const key of [Qt.Key_Left, Qt.Key_Up, Qt.Key_Escape]) slot.handleKey({key});
            compare(slot.cell, Qt.point(1,1));
            slot.beginKeyboard();
            slot.handleKey({key:Qt.Key_Delete});
            verify(!slot.added && !slot.editing);
        }
        function test_invalidData() {
            for (const data of ["malformed", "[]", '{"visible":true,"column":-1,"row":1}', '{"visible":1,"column":0,"row":0}']) {
                prefs.values[slot.key] = data;
                slot.restore();
                verify(!slot.added);
                compare(prefs.values[slot.key], data);
            }
        }
        function test_timeJump() {
            dial.time = new Date(2026,1,1,23,59,59);
            compare(dial.hourAngle, 359.5);
            dial.time = new Date(2026,1,2,0,0,0);
            compare(dial.hourAngle, 0);
            dial.time = new Date(2026,1,2,15,27,23);
            compare(dial.hourAngle, 103.5);
            compare(dial.minute, 27);
        }
    }
}
