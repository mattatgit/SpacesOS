import QtQuick
import QtTest
import ".."

Item {
    id: host
    width: 408
    height: 512
    ContextSidebar {
        id: sidebar
        anchors.fill: parent
        opened: false
        personal: true
        personalContent: Item {
            id: conversation
            objectName: "personalPage"
            property string draft: ""
            property string failed: ""
            property bool completed: false
            property Timer transfer: Timer {
                interval: 100
                onTriggered: conversation.completed = true
            }
        }
        sharedContent: Item { objectName: "sharedPage" }
    }
    SidebarReveal {
        id: panels
        opened: false
        permitted: true
        reducedMotion: false
    }
    TestCase {
        name: "SidebarReveal"
        when: windowShown
        function init() {
            panels.permitted = false;
            panels.opened = false;
            panels.reducedMotion = false;
            panels.permitted = true;
        }
        function test_reverseFromVisiblePosition() {
            compare(panels.x, 36);
            compare(panels.opacity, 0);
            panels.opened = true;
            tryCompare(panels, "progress", 1);
            panels.opened = false;
            verify(panels.visible && !panels.enabled);
            tryVerify(() => panels.progress > 0 && panels.progress < 1);
            const offset = panels.x;
            fuzzyCompare(offset, 36 * (1 - panels.opacity), 0.001);
            panels.opened = true;
            compare(panels.x, offset);
            tryCompare(panels, "progress", 1);
            compare(panels.x, 0);
            panels.opened = false;
            tryCompare(panels, "visible", false);
            compare(panels.x, 36);
        }
        function test_immediateConcealmentAndReducedMotion() {
            panels.opened = true;
            tryCompare(panels, "progress", 1);
            panels.opened = false;
            panels.permitted = false;
            verify(!panels.visible && !panels.enabled);
            compare(panels.progress, 0);
            panels.permitted = true;
            panels.opened = true;
            panels.reducedMotion = true;
            compare(panels.progress, 1);
            panels.opened = false;
            compare(panels.progress, 0);
            panels.opened = true;
            panels.permitted = false;
            verify(!panels.visible);
        }
    }
    TestCase {
        name: "ContextSidebar"
        when: windowShown
        function test_privateLifecycle() {
            verify(!findChild(sidebar, "personalPage"));
            sidebar.opened = true;
            const page = findChild(sidebar, "personalPage");
            verify(page.visible);
            page.draft = "private";
            page.failed = "retry";
            page.transfer.start();
            sidebar.opened = false;
            tryCompare(page, "visible", false);
            tryCompare(page, "completed", true);
            sidebar.personal = false;
            sidebar.opened = true;
            tryCompare(findChild(sidebar, "sharedPage"), "visible", true);
            verify(!page.visible);
            sidebar.opened = false;
            sidebar.personal = true;
            sidebar.opened = true;
            tryCompare(page, "visible", true);
            compare(findChild(sidebar, "personalPage"), page);
            compare(page.draft, "private");
            compare(page.failed, "retry");
        }
    }
}
