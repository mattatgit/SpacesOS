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
    function dismiss(): void { desktop.managerMode = ""; dismissed(); }
    function choose(mode: string): void { desktop.openManager(mode); }
    function systemFiles(id: string, reveal: bool): void {
        if (!desktop.personal || !desktop.managerMode) return;
        const path = id === "trash:///" ? id : Quickshell.env("HOME") + "/" + id;
        desktop.managerMode = "";
        Quickshell.execDetached(["nautilus", reveal ? "--select" : "--new-window", path]);
    }
    function visit(path: string): void {
        if (!desktop.personal || apps || !desktop.managerMode || folder.running) return;
        folder.visit(path);
    }
    LocalFolder {
        id: folder
        onPathChanged: files.reset()
    }
    onCategoriesChanged: if (installed && !categories.some(c => c.id === installed.category)) installed.category = ""
    function enterMode(): void {
        if (!desktop.managerMode || !desktop.personal) return;
        if (!apps && !folder.loaded && !folder.running) folder.visit("");
        active.focusSearch();
    }
    Connections {
        target: manager.desktop
        function onManagerModeChanged(): void { Qt.callLater(manager.enterMode); }
    }
    Component.onCompleted: Qt.callLater(enterMode)
    Keys.onEscapePressed: {
        if (targetDock.editing) targetDock.cancel();
        else if (active.query) active.query = "";
        else dismiss();
    }
    Shortcut { sequence: "Ctrl+F"; enabled: manager.visible; onActivated: manager.active.focusSearch() }
    Shortcut { sequence: "Ctrl+Tab"; enabled: manager.visible; onActivated: manager.choose(manager.apps ? "files" : "apps") }
    Shortcut { sequence: "Ctrl+1"; enabled: manager.visible; onActivated: manager.active.list = false }
    Shortcut { sequence: "Ctrl+2"; enabled: manager.visible; onActivated: manager.active.list = true }
    Shortcut { sequence: "Alt+Up"; enabled: manager.visible && !manager.apps && !!folder.path; onActivated: manager.visit(folder.parentPath) }
    Shortcut { sequence: "F5"; enabled: manager.visible && !manager.apps; onActivated: folder.visit(folder.path) }

    Rectangle {
        id: nav
        x: manager.inset; y: x; height: parent.height - 2 * y
        width: Math.min(264, Math.max(184, Math.round(264 * manager.scaleFactor)))
        color: "#f3f3f3"; radius: 16
        readonly property int padding: Math.round(24 * manager.scaleFactor)
        Row {
            x: nav.padding; spacing: 0; height: 56
            Repeater {
                model: ["files", "apps"]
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
            glyph: manager.apps ? "installed" : "drive"
            text: manager.apps ? qsTr("Installed") : qsTr("All files")
            selected: true
            onClicked: {
                manager.active.reset();
                if (manager.apps) installed.category = "";
                else manager.visit("");
            }
        }
        ManagerButton {
            x: primary.x; y: primary.y + 44; width: primary.width
            visible: !manager.apps
            family: manager.family; text: qsTr("Open in Files ↗")
            onClicked: manager.systemFiles(folder.path, false)
        }
        Text {
            id: sectionTitle
            x: primary.x + 8; y: Math.min(Math.round(244 * manager.scaleFactor), Math.max(primary.y + 88, parent.height * 0.22))
            height: 32; verticalAlignment: Text.AlignVCenter
            text: manager.apps ? qsTr("Categories") : qsTr("Locations")
            font.family: manager.family; font.pixelSize: 14; font.weight: Font.DemiBold; color: "#171717"
            font.variableAxes: ({ "wght": 600 })
        }
        Repeater {
            model: 2
            ListView {
                id: links
                required property int index
                visible: manager.apps === (index === 0)
                x: primary.x; width: primary.width; y: sectionTitle.y + 40
                height: Math.max(0, bin.y - y - 12)
                model: index === 0 ? manager.categories : folder.snapshot.places
                clip: true; spacing: 8
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { width: 5 }
                delegate: ManagerButton {
                    required property var modelData
                    width: links.width; text: modelData.name; family: manager.family
                    selected: modelData.id === (manager.apps ? installed.category : folder.path)
                    onClicked: {
                        if (manager.apps) installed.category = modelData.id;
                        else manager.visit(modelData.id);
                    }
                }
            }
        }
        ManagerButton {
            id: bin
            x: primary.x; y: parent.height - height - nav.padding
            width: primary.width; text: qsTr("Bin"); family: manager.family; glyph: "bin"
            onClicked: manager.systemFiles("trash:///", false)
        }
    }
    BrowserPane {
        id: installed
        pinTarget: targetDock
        desktop: manager.desktop; apps: true
        x: manager.contentLeft; y: manager.inset; width: manager.width - x - manager.rightGap; height: nav.height
        factor: manager.scaleFactor
        visible: manager.apps
        rows: desktop.catalogue.installed
        busy: !desktop.catalogue.ready && desktop.catalogue.running
        failed: !desktop.catalogue.running
        title: category || qsTr("All")
        onChosen: row => desktop.applicationRequested(row.id)
        onRetry: desktop.catalogue.retry()
    }
    BrowserPane {
        id: files
        desktop: manager.desktop; apps: false
        x: installed.x; y: installed.y; width: installed.width; height: installed.height; factor: installed.factor
        visible: !manager.apps
        rows: folder.snapshot.entries
        busy: folder.running; failed: folder.failed
        title: folder.path ? qsTr("Home") + "  /  " + folder.path.split("/").join("  /  ") : qsTr("Home")
        canGoUp: !!folder.path
        onUp: manager.visit(folder.parentPath)
        onChosen: row => row.directory ? manager.visit(row.id) : manager.systemFiles(row.id, true)
        onRetry: manager.visit(folder.failed ? folder.requested : folder.path)
    }
    ManagerButton {
        objectName: "dismiss-manager"
        x: parent.width - width - manager.inset; y: manager.inset + 6
        width: 36; height: 36; pixels: 23; centred: true
        text: "×"; Accessible.name: qsTr("Close"); family: manager.family
        onClicked: manager.dismiss()
    }
    DockSurface {
        visible: targetDock.visible
        anchors.fill: targetDock
        readonly property var profile: Profiles.atHeight(manager.desktop.profile)
        tint: profile.tint; outline: profile.outline; shadowColor: profile.shadow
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
