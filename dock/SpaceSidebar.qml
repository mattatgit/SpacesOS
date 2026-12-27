import QtQuick
import "chat"

Item {
    id: sidebar
    required property DesktopState desktop
    readonly property bool alertsAllowed: desktop.kwinLogin && desktop.personal && desktop.loginFocus.safe
        && !!desktop.approvedScreen && desktop.presented
    readonly property int outstanding: alerts.item?.count ?? 0
    readonly property int alertHeight: alerts.item?.height ?? 0
    readonly property int chatOffset: alertHeight ? alertHeight + 8 : 0
    readonly property bool showing: chat.showing || desktop.sidebarOpen || outstanding > 0
    Loader {
        id: alerts
        active: sidebar.desktop.kwinLogin
        width: sidebar.width
        sourceComponent: NoticeStack {
            desktop: sidebar.desktop
            permitted: sidebar.alertsAllowed
            limit: Math.max(56,Math.min(312, sidebar.height - (sidebar.desktop.sidebarOpen ? 346 : 0)))
        }
    }
    readonly property bool hasFiles: desktop.filesAvailable && desktop.sidebarOpen
    readonly property bool hasChat: (!desktop.kwin || desktop.kwinLogin) && desktop.personal && desktop.sidebarOpen
    property bool chatCollapsed: false
    readonly property Item chatTarget: hasChat ? chat : null
    readonly property var surface: desktop.materials?.paint("panel.files") ?? null
    readonly property Item filesTarget: hasFiles ? panel : null
    readonly property real usable: Math.max(0,height - chatOffset) - (hasChat && hasFiles ? 8 : 0)
    implicitWidth: 408; implicitHeight: 1128
    Shortcut {
        sequence: "Escape"
        enabled: sidebar.desktop.sidebarOpen && !sidebar.desktop.managerMode
        onActivated: {
            if (sidebar.hasFiles && browser.backOut()) return;
            sidebar.desktop.sidebarOpen = false;
        }
    }
    Shortcut {
        sequence: "Ctrl+F"
        enabled: sidebar.hasFiles && !sidebar.desktop.managerMode
        onActivated: { browser.collapsed = false; browser.focusSearch(); }
    }
    ContextSidebar {
        id: chat
        y: sidebar.chatOffset
        width: parent.width
        height: !sidebar.hasChat ? 0 : sidebar.chatCollapsed ? 56
            : sidebar.hasFiles && !browser.collapsed ? Math.min(612,Math.round(sidebar.usable * 0.52))
            : Math.min(612,sidebar.usable - (sidebar.hasFiles ? 56 : 0))
        opened: sidebar.hasChat
        personal: sidebar.desktop.personal
        reducedMotion: sidebar.desktop.reducedMotion
        personalContent: ChatSidebar {
            files: sidebar.desktop.kwinLogin ? sidebar.desktop.files : null
            fontFamily: sidebar.desktop.fontFamily
            interactive: sidebar.hasChat && !sidebar.chatCollapsed
            onClosed: sidebar.chatCollapsed = !sidebar.chatCollapsed
        }
        sharedContent: Item {}
    }
    ManagerButton {
        visible: sidebar.hasChat
        anchors.right: parent.right; anchors.rightMargin: 12; y: sidebar.chatOffset + 12
        family: sidebar.desktop.fontFamily; width: 32; centred: true
        text: sidebar.chatCollapsed ? "+" : "−"
        Accessible.name: sidebar.chatCollapsed ? qsTr("Expand chat") : qsTr("Collapse chat")
        onClicked: sidebar.chatCollapsed = !sidebar.chatCollapsed
    }
    Rectangle {
        id: panel
        y: sidebar.chatOffset + (sidebar.hasChat ? chat.height + 8 : 0)
        width: sidebar.width
        height: browser.collapsed ? 56 : Math.max(0, Math.min(508,sidebar.height-y))
        visible: sidebar.hasFiles
        radius: sidebar.surface?.radius ?? 16; color: sidebar.surface ? "transparent" : "#e6fafafa"; clip: true
        DockSurface { anchors.fill: parent; visible: !!sidebar.surface; material: sidebar.surface }
        FileBrowser {
            id: browser
            anchors.fill: parent; anchors.margins: 8
            files: sidebar.desktop.files
            shelfInk: sidebar.surface?.ink ?? "#171717"
            compact: true
        }
    }
}
