import QtQuick
import QtTest
import ".."

Rectangle {
    color: "#303030"
    width: 220; height: 54
    FontLoader { id: tight; source: "../assets/fonts/InterTight-Variable.ttf" }
    MenuTypography { id: styles; tightFamily: tight.name; interFamily: "Inter" }
    component Sample: SpaceBarButton {
        width: 210
        text: "Home Recents Help 12:34"
        hoverEnabled: false
    }
    Sample {
        id: sample
        font.family: tight.name
        font.pixelSize: 14
        font.variableAxes: ({ "wght": 400 })
    }
    TestCase {
        name: "MenuTypography"
        when: windowShown
        function test_renderedWeights() {
            tryCompare(tight, "status", FontLoader.Ready);
            if (!waitForRendering(sample)) wait(30);
            const a = grabImage(sample);
            sample.font = styles.label;
            compare(sample.contentItem.font.variableAxes.wght, 500);
            verify(waitForRendering(sample.contentItem));
            const b = grabImage(sample);
            sample.font = styles.heading;
            compare(sample.contentItem.font.variableAxes.wght, 600);
            verify(waitForRendering(sample.contentItem));
            const c = grabImage(sample);
            sample.font = styles.appName;
            compare(sample.contentItem.font.weight, Font.Bold);
            compare(sample.contentItem.font.variableAxes.wght, 700);
            compare(sample.contentItem.font.pixelSize, 14);
            verify(waitForRendering(sample.contentItem));
            const d = grabImage(sample);
            compare(styles.row.variableAxes.wght, 500);
            compare(styles.row.pixelSize, 12);
            compare(styles.privacy.weight, Font.Medium);
            verify(!a.equals(b) && !b.equals(c) && !a.equals(c));
            verify(!d.equals(a) && !d.equals(b) && !d.equals(c));
        }
    }
}
