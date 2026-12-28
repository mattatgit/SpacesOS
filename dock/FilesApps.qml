import QtQuick
import QtQuick.Controls.Basic
import Quickshell
import "DockProfiles.js" as Profiles

Rectangle {
    id: manager
    required property DesktopState desktop
    readonly property string family: desktop.fontFamily
    readonly property bool apps: desktop.managerMode === "apps"
    readonly property var active: apps ? installed : files
    readonly property bool viewing: !apps && !!(folder.preview?.image || folder.preview?.video)
    readonly property real scaleFactor: Math.max(0.78, Math.min(1, width / 1920, height / 1280))
    readonly property real inset: Math.round(16 * scaleFactor)
    readonly property int contentLeft: Math.max(nav.x + nav.width + 24, Math.round(width * 416 / 1920))
    readonly property int rightGap: Math.max(64, Math.round(width * 184 / 1920))
    readonly property var categories: {
        const available = new Set();
        for (const app of desktop.catalogue.installed)
            for (const category of app.categories) available.add(category);
        return [{name: qsTr("All"), id: ""}].concat(Array.from(available).sort().map(name => ({id: name, name})));
    }
    color: "white"
    signal dismissed()
    function dismiss(): void { desktop.dismissManager(); dismissed(); }
    function choose(mode: string): void { desktop.openManager(mode); }
    function openTrash(): void {
        if (desktop.kwin || !desktop.personal || !desktop.managerMode) return;
        desktop.dismissManager();
        Quickshell.execDetached(["nautilus", "--new-window", "trash:///"]);
    }
    readonly property LocalFolder folder: desktop.files
    onCategoriesChanged: if (installed && !categories.some(c => c.id === installed.category)) installed.category = ""
    function enterMode(): void {
        if (!desktop.managerMode || !desktop.filesAvailable) return;
        if (apps) installed.focusSearch();
        else { folder.request("view"); files.focusSearch(); files.restore(); }
    }
    Connections {
        target: manager.desktop
        function onManagerModeChanged(): void { Qt.callLater(manager.enterMode); }
    }
    Component.onCompleted: Qt.callLater(enterMode)
    Shortcut {
        sequence: "Escape"
        enabled: manager.visible
        onActivated: {
            if (targetDock.editing) targetDock.cancel();
            else if (!manager.apps && files.backOut()) return;
            else if (manager.apps && installed.query) installed.query = "";
            else manager.dismiss();
        }
    }
    Shortcut { sequence: "Ctrl+F"; enabled: manager.visible; onActivated: manager.active.focusSearch() }
    Shortcut { sequence: "Ctrl+Tab"; enabled: manager.visible; onActivated: manager.choose(manager.apps ? "files" : "apps") }
    Shortcut { sequence: "Ctrl+1"; enabled: manager.visible && !manager.viewing; onActivated: manager.apps ? installed.list = false : manager.folder.list = false }
    Shortcut { sequence: "Ctrl+2"; enabled: manager.visible; onActivated: manager.apps ? installed.list = true : manager.folder.list = true }
    Shortcut { sequence: "Alt+Left"; enabled: manager.visible && !manager.apps; onActivated: manager.folder.travel(false) }
    Shortcut { sequence: "Alt+Right"; enabled: manager.visible && !manager.apps; onActivated: manager.folder.travel(true) }
    Shortcut { sequence: "Alt+Up"; enabled: manager.visible && !manager.apps && !!folder.path; onActivated: manager.folder.visit(manager.folder.parentPath) }
    Shortcut { sequence: "F5"; enabled: manager.visible && !manager.apps; onActivated: manager.folder.request("refresh") }

    // Behind the interactive subtrees. A release after a content press
    // cannot become a tap here. Qt cancels the tap on drag or grab theft.
    Item {
        anchors.fill: parent
        enabled: !manager.folder.preview && !targetDock.editing
        TapHandler {
            gesturePolicy: TapHandler.DragThreshold
            onTapped: if (!manager.folder.preview && !targetDock.editing) manager.dismiss()
        }
    }
    Rectangle {
        id: nav
        MouseArea { anchors.fill: parent }
        x: manager.inset; y: x; height: parent.height - 2 * y
        width: Math.min(264, Math.max(184, Math.round(264 * manager.scaleFactor)))
        color: "#f3f3f3"; radius: 16
        readonly property int padding: Math.round(24 * manager.scaleFactor)
        Row {
            x: nav.padding; spacing: 0; height: 56
            Repeater {
                model: manager.desktop.personal ? ["files", "apps"] : ["files"]
                ManagerButton {
                    required property string modelData
                    text: modelData === "apps" ? qsTr("Apps") : qsTr("Files")
                    objectName: "switch-" + modelData
                    family: manager.family; pixels: 18; height: 56; width: 64
                    selected: manager.desktop.managerMode === modelData
                    ink: selected || hovered ? "#171717" : "#9ea39e"
                    background: Rectangle {
                        anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.leftMargin: 8
                        height: 2; width: parent.modelData === "apps" ? 43 : 38
                        color: parent.selected ? "#171717" : parent.hovered ? "#cccfcc" : "transparent"
                    }
                    onClicked: manager.choose(modelData)
                }
            }
        }
        ManagerButton {
            id: primary
            x: nav.padding; y: Math.round(96 * manager.scaleFactor)
            width: parent.width - x * 2; family: manager.family
            visible: manager.apps; glyph: "installed"; text: qsTr("Installed")
            selected: true
            onClicked: { installed.reset(); installed.category = ""; }
        }
        FileLocations {
            x: primary.x; y: primary.y; width: primary.width
            height: external.y - y - 8
            visible: !manager.apps
            files: manager.folder
        }
        Text {
            id: sectionTitle
            visible: manager.apps
            x: primary.x + 8; y: Math.min(Math.round(244 * manager.scaleFactor), Math.max(primary.y + 88, parent.height * 0.22))
            height: 32; verticalAlignment: Text.AlignVCenter
            text: qsTr("Categories")
            font.family: manager.family; font.pixelSize: 14; font.weight: Font.DemiBold; color: "#171717"
            font.variableAxes: ({ "wght": 600 })
        }
        ListView {
            id: links
            visible: manager.apps
            x: primary.x; width: primary.width; y: sectionTitle.y + 40
            height: Math.max(0, bin.y - y - 12)
            model: manager.categories
            clip: true; spacing: 8
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { width: 5 }
            delegate: ManagerButton {
                required property var modelData
                width: links.width; text: modelData.name; family: manager.family
                selected: modelData.id === installed.category
                onClicked: installed.category = modelData.id
            }
        }
        ManagerButton {
            id: external
            x: primary.x; y: bin.y - height - 4; width: primary.width; family: manager.family
            visible: !manager.apps && !manager.desktop.kwin && manager.desktop.personal && manager.folder.location === "home"
            text: qsTr("GNOME Files ↗")
            onClicked: manager.folder.request("external")
        }
        ManagerButton {
            id: bin
            visible: !manager.desktop.kwin && manager.desktop.personal
            x: primary.x; y: parent.height - height - nav.padding
            width: primary.width; text: qsTr("Bin ↗"); family: manager.family; vector: "bin"
            onClicked: manager.openTrash()
        }
    }
    BrowserPane {
        id: installed
        onBlankTapped: if (!targetDock.editing) manager.dismiss()
        pinTarget: targetDock
        desktop: manager.desktop; apps: true
        x: manager.contentLeft; y: manager.inset; width: manager.width - x - manager.rightGap; height: nav.height
        factor: manager.scaleFactor
        visible: manager.apps
        rows: desktop.catalogue.installed
        busy: !desktop.catalogue.ready && desktop.catalogue.running
        failed: !desktop.catalogue.ready && !desktop.catalogue.running
        title: category || qsTr("All")
        onChosen: row => desktop.applicationRequested(row.id)
        onRetry: desktop.catalogue.retry()
    }
    FileBrowser {
        id: files
        onBlankTapped: if (!manager.folder.preview) manager.dismiss()
        files: manager.folder
        // Keep the source grid fixed while the preview covers the wider canvas.
        x: installed.x; y: installed.y; width: installed.width
        previewLeft: nav.x + nav.width + manager.inset - x
        previewRight: manager.rightGap - manager.inset
        height: installed.height
        visible: !manager.apps
    }
    DockSurface {
        visible: targetDock.visible
        anchors.fill: targetDock
        readonly property var profile: Profiles.atHeight(manager.desktop.profile)
        tint: profile.tint; outline: profile.outline; shadowColor: profile.shadow
    }
    DockEnds {
        anchors.fill: targetDock
        visible: targetDock.visible
        dockState: manager.desktop
        binHovered: false
        inset: targetDock.row.inset
    }
    ToolsDock {
        id: targetDock
        visible: editing && manager.apps
        onEditingChanged: if (!editing && manager.apps) installed.focusSearch()
        dockState: manager.desktop
        tooltipFont: manager.family
        returnHovered: false
        width: Math.min(implicitWidth, manager.width - 16)
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 8
    }
}
