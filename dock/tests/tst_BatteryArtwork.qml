import QtQuick
import QtTest
import ".."

Item {
    width: 24; height: 24
    BatteryArtwork { id: icon; level: 0; charging: false; full: false }

    TestCase {
        name: "BatteryArtwork"
        when: windowShown
        function test_proportions() {
            compare(icon.width, 24);
            compare(icon.height, 24);
            for (const level of [0, 8, 35, 49, 50, 51, 71, 96, 99.8, 100]) {
                icon.level = level;
                compare(icon.partial, level !== 50 && level < 100);
                fuzzyCompare(icon.fillWidth, level / 5, 0.001);
            }
        }
        function test_stateOverrides() {
            icon.level = 80;
            icon.full = true;
            verify(!icon.partial);
            icon.full = false;
            icon.charging = true;
            verify(!icon.partial);
            icon.charging = false;
            verify(icon.partial);
        }
    }
}
