import QtQuick
import "chat"

Item {
    id: sidebar
    required property DesktopState desktop
    readonly property bool alertsAllowed: desktop.kwinLogin && desktop.personal && desktop.loginFocus.safe
        && !!desktop.approvedScreen && desktop.presented
    readonly property string receipt: alertsAllowed ? (alerts.item?.receipt ?? "") : ""
    readonly property int outstanding: alerts.item?.count ?? 0
    readonly property int alertHeight: alerts.item?.height ?? 0
    readonly property int chatOffset: alertHeight ? alertHeight + 8 : 0
    readonly property bool showing: panels.showing || outstanding > 0
    readonly property bool hasFiles: desktop.filesAvailable
    readonly property bool hasChat: (!desktop.kwin || desktop.kwinLogin) && desktop.personal
    readonly property string space: desktop.navigation.activeSpace?.id ?? ""
    onSpaceChanged: panels.conceal()
    property bool chatCollapsed: false
    readonly property Item chatTarget: hasChat && panels.progress > 0 ? chat : null
    readonly property Item filesTarget: hasFiles && panels.progress > 0 ? panel : null
    readonly property real slide: panels.x
    readonly property var surface: desktop.materials?.paint("panel.files") ?? null
    readonly property var inset: desktop.materials?.paint("panel.header") ?? null
    readonly property color ink: surface?.ink ?? "#171717"
    readonly property bool dark: desktop.materials?.appearance === "dark"
    readonly property real usable: Math.max(0,height - chatOffset - (hasChat && hasFiles ? 8 : 0))
    implicitWidth: 408; implicitHeight: 1128
    Loader {
        id: alerts
        active: sidebar.desktop.kwinLogin
        width: sidebar.width
        sourceComponent: NoticeStack {
            desktop: sidebar.desktop
            permitted: sidebar.alertsAllowed
            expanded: panels.showing
            limit: Math.max(56,Math.min(312, sidebar.height - (expanded ? 346 : 0)))
        }
    }
    Binding {
        target: sidebar.desktop.files
        property: "sidebarShowing"
        value: panels.showing && sidebar.hasFiles
    }
    Shortcut {
        sequence: "Escape"
        enabled: panels.interactive && !sidebar.desktop.managerMode
        onActivated: {
            if (sidebar.hasFiles && browser.backOut()) return;
            sidebar.desktop.sidebarOpen = false;
        }
    }
    Shortcut {
        sequence: "Ctrl+F"
        enabled: panels.interactive && sidebar.hasFiles && !sidebar.desktop.managerMode
        onActivated: { browser.collapsed = false; browser.focusSearch(); }
    }
    Shortcut {
        sequence: "F6"
        enabled: panels.interactive && sidebar.outstanding > 0 && !sidebar.desktop.managerMode
        onActivated: alerts.item.focusNewest()
    }
    component Surface: DockSurface {
        anchors.fill: parent
        material: sidebar.surface
        tint: "#e6fafafa"
    }
    SidebarReveal {
        id: panels
        width: parent.width; height: parent.height
        opened: sidebar.desktop.sidebarOpen
        reducedMotion: sidebar.desktop.reducedMotion
        permitted: (!sidebar.desktop.kwinLogin || sidebar.alertsAllowed) && (sidebar.hasChat || sidebar.hasFiles)
        Item {
            id: chat
            visible: sidebar.hasChat
            y: sidebar.chatOffset
            width: parent.width
            height: !sidebar.hasChat ? 0 : sidebar.chatCollapsed ? 56
                : sidebar.hasFiles && !browser.collapsed ? Math.min(612,Math.round(sidebar.usable * 0.52))
                : Math.max(0, Math.min(612,sidebar.usable - (sidebar.hasFiles ? 56 : 0)))
            Surface {}
            ContextSidebar {
                anchors.fill: parent
                opened: panels.showing && sidebar.hasChat
                personal: sidebar.desktop.personal
                personalContent: ChatSidebar {
                    files: sidebar.desktop.kwinLogin ? sidebar.desktop.files : null
                    fontFamily: sidebar.desktop.fontFamily
                    interactive: panels.interactive && sidebar.hasChat && !collapsed
                    collapsed: sidebar.chatCollapsed
                    ink: sidebar.ink
                    dark: sidebar.dark
                    inset: sidebar.inset
                    onClosed: sidebar.chatCollapsed = !sidebar.chatCollapsed
                }
                sharedContent: Item {}
            }
        }
        Item {
            id: panel
            y: sidebar.chatOffset + (sidebar.hasChat ? chat.height + 8 : 0)
            width: parent.width
            height: browser.collapsed ? 56 : Math.max(0, Math.min(508,sidebar.height-y))
            visible: sidebar.hasFiles
            Surface {}
            Item {
                anchors.fill: parent; clip: true
                FileBrowser {
                    id: browser
                    anchors.fill: parent; anchors.margins: 8
                    files: sidebar.desktop.files
                    shelfInk: sidebar.ink
                    inset: sidebar.inset
                    dark: sidebar.dark
                    compact: true
                }
            }
        }
    }
}
