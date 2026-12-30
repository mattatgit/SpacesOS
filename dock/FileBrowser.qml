import QtQuick
import QtQuick.Controls.Basic

Item {
    id: browser
    signal blankTapped()
    required property LocalFolder files
    property real previewLeft: 0
    property real previewRight: 0
    property bool compact: false
    property var inset: null
    property bool dark: false
    property color shelfInk: "#171717"
    property bool collapsed: false
    property bool searchOpen: false
    readonly property string family: files.desktop.fontFamily
    readonly property string section: compact && !files.collections.includes(files.section)
        && files.section !== "All files" ? files.lastTab : files.section
    readonly property bool overview: section === "Overview" && !files.searching
    readonly property var rows: files.rows(section)
    readonly property bool list: files.list
    readonly property string positionKey: (files.searching ? "search/" + files.query + files.here
        : section === "All files" ? files.location + "/" + files.path : section) + (list ? "/list" : "/grid")
    function focusSearch(): void { searchOpen = true; search.forceActiveFocus(); }
    function backOut(): bool {
        if (files.preview) {
            if (detailLoader.item?.info) detailLoader.item.info = false;
            else if (detailLoader.item?.dismissImage) detailLoader.item.dismissImage();
            else files.closePreview();
        }
        else if (files.searching || (compact && searchOpen)) {
            searchOpen = false; files.query = ""; files.here = false;
        } else return false;
        return true;
    }
    function restore(returning = false) {
        if (!visible || !grid.count || !grid.visible) return;
        const index = rows.findIndex(row => row.key === files.selected);
        grid.currentIndex = index;
        const saved = files.positions[positionKey];
        grid.contentY = grid.originY + Math.min(saved?.offset ?? 0, Math.max(0,grid.contentHeight-grid.height));
        // Preview can move the selected Recent to the front. Only the explicit
        // return may reveal it again when the user previously scrolled away.
        if (index >= 0 && (returning || saved?.width !== grid.width || saved?.selected !== files.selected))
            grid.positionViewAtIndex(index, GridView.Contain);
        if (returning && index >= 0) grid.savePosition();
    }
    Connections {
        target: browser.files
        function onRestoreSelection(collection: string): void {
            if (browser.overview || collection !== browser.section) return;
            Qt.callLater(() => {
                if (!browser.visible || !grid.visible) return;
                browser.restore(true);
                grid.forceActiveFocus();
            });
        }
        function onPreviewChanged(): void { if (!browser.files.preview) Qt.callLater(browser.restore); }
    }
    onVisibleChanged: if (visible) Qt.callLater(restore)
    onRowsChanged: Qt.callLater(restore)
    onPositionKeyChanged: Qt.callLater(restore)
    component Action: ManagerButton { dark: browser.dark; family: browser.family; centred: true; height: 32 }
    Item {
        id: header
        enabled: !browser.files.preview
        width: parent.width; height: browser.compact ? 40 : 48
        Loader {
            anchors.fill: parent; active: browser.compact
            sourceComponent: DockSurface {
                material: browser.inset
                tint: "#e6ffffff"
            }
        }
        Row {
            id: tabs
            visible: browser.compact && !browser.searchOpen && !browser.files.searching
            x: 4; y: 4
            Repeater {
                model: browser.files.collections
                Action {
                    required property string modelData
                    width: modelData === "Favourites" ? 84 : 60
                    pixels: 13; text: modelData === "Recent" ? qsTr("Recents") : modelData
                    selected: browser.section === modelData
                    ink: browser.shelfInk
                    opacity: selected || hovered ? 1 : 0.64
                    background: Rectangle {
                        anchors.bottom: parent.bottom; anchors.horizontalCenter: parent.horizontalCenter
                        width: 16; height: 2; color: parent.selected ? browser.shelfInk : "transparent"
                    }
                    onClicked: { browser.collapsed = false; browser.files.select(modelData); }
                }
            }
        }
        Action {
            visible: tabs.visible && !browser.collapsed
            x: tabs.x + tabs.width; y: 4; width: 30
            // The manager bitmap has an opaque light background.
            contentItem: Item {
                Rectangle {
                    anchors.centerIn: parent; anchors.horizontalCenterOffset: -1; anchors.verticalCenterOffset: -1
                    width: 11; height: 11; radius: 6; color: "transparent"
                    border.width: 1.5; border.color: browser.shelfInk
                    Rectangle { x: 8; y: 10; width: 6; height: 1.5; rotation: 45; radius: 1; color: browser.shelfInk }
                }
            }
            Accessible.name: qsTr("Search files")
            onClicked: browser.focusSearch()
        }
        Row {
            id: history
            visible: !browser.compact
            y: 8; spacing: 3
            Action { text: "←"; width: 32; Accessible.name: qsTr("Back"); enabled: browser.files.backward.length > 0; opacity: enabled ? 1 : 0.3; onClicked: browser.files.travel(false) }
            Action { text: "→"; width: 32; Accessible.name: qsTr("Forward"); enabled: browser.files.forward.length > 0; opacity: enabled ? 1 : 0.3; onClicked: browser.files.travel(true) }
        }
        Rectangle {
            id: field
            // This inset is always a light text-entry surface.
            visible: !tabs.visible
            x: history.visible ? 76 : 0; width: views.x - 10 - x; height: parent.height
            color: "#ededed"; radius: 12
            Image { x: 14; anchors.verticalCenter: parent.verticalCenter; source: "assets/manager/search.png" }
            TextField {
                id: search
                x: 34; width: scope.x - x; height: parent.height
                background: null; selectByMouse: true
                font.family: browser.family; font.pixelSize: 14
                color: "#171717"; placeholderTextColor: "#686e69"; placeholderText: qsTr("Search all your files")
                text: browser.files.query
                onTextEdited: browser.files.query = text
                onAccepted: if (browser.rows.length && browser.files.searching) browser.files.choose(browser.rows[0])
                Keys.onDownPressed: {
                    grid.forceActiveFocus();
                    if (grid.currentIndex < 0 && grid.count) grid.currentIndex = 0;
                    grid.selectCurrent();
                }
            }
            Action {
                id: scope; dark: false; y: (parent.height - height)/2
                x: parent.width - width - 33; width: 90; pixels: 12
                selected: browser.files.here
                text: qsTr("In this Space"); fill: selected ? "#cbd5cd" : hovered ? "white" : "transparent"
                onClicked: browser.files.here = !browser.files.here
            }
            Action {
                x: parent.width - width; y: (parent.height-height)/2; width: 32
                visible: browser.compact || browser.files.searching
                dark: false; text: "×"; pixels: 18; Accessible.name: qsTr("Clear search")
                onClicked: browser.backOut()
            }
        }
        Row {
            id: views
            anchors.right: parent.right; anchors.rightMargin: browser.compact ? 3 : 0
            anchors.verticalCenter: parent.verticalCenter
            ViewSelector {
                visible: !browser.collapsed && (!browser.compact || (tabs.visible && header.width >= 334))
                width: browser.compact ? 62 : 88
                height: browser.compact ? 32 : 48
                family: browser.family; list: browser.list
                onChoose: listView => browser.files.list = listView
            }
            Action {
                visible: browser.compact; width: 30
                text: browser.collapsed ? "+" : "−"
                Accessible.name: browser.collapsed ? qsTr("Expand Files") : qsTr("Collapse Files")
                onClicked: browser.collapsed = !browser.collapsed
            }
        }
    }
    Item {
        id: caption
        y: header.height + (browser.compact ? 4 : 27)
        width: parent.width; height: visible ? 38 : 0
        visible: !browser.overview && (!browser.compact || browser.section === "All files" || browser.files.searching)
        Action {
            id: up; width: 32
            visible: !browser.files.searching && browser.section === "All files" && !!browser.files.path
            text: "↑"; Accessible.name: qsTr("Parent folder")
            onClicked: browser.files.visit(browser.files.parentPath)
        }
        Text {
            x: up.visible ? 36 : 4
            width: parent.width - x - 84; height: 32
            text: browser.files.title; textFormat: Text.PlainText; elide: Text.ElideLeft
            font.family: browser.family; font.pixelSize: browser.compact ? 14 : 18
            font.weight: Font.DemiBold; verticalAlignment: Text.AlignVCenter; color: browser.shelfInk
        }
        Action {
            anchors.right: parent.right; width: 78; pixels: 13; text: qsTr("Refresh")
            onClicked: browser.files.request("refresh")
        }
    }
    GridView {
        id: grid
        GridBackground { view: grid; enabled: !browser.compact; onTapped: browser.blankTapped() }
        y: caption.y + caption.height + 6
        width: parent.width; height: Math.max(0,parent.height-y)
        enabled: !browser.files.preview
        clip: true; visible: !browser.overview && !browser.collapsed
        readonly property int columns: browser.list ? 1 : browser.compact ? (width >= 346 ? 3 : 2) : Math.max(1, Math.floor((width+20)/185))
        cellWidth: Math.floor(width/columns)
        cellHeight: browser.list ? 64 : cellWidth + (browser.compact ? 29 : 48)
        model: browser.overview ? [] : browser.rows
        boundsBehavior: Flickable.StopAtBounds
        keyNavigationEnabled: true; highlightMoveDuration: 0
        ScrollBar.vertical: ScrollBar { width: 6 }
        function savePosition(): void {
            browser.files.positions[browser.positionKey] = {
                width, offset:contentY-originY, selected:browser.files.selected};
        }
        onMovementEnded: savePosition()
        onWidthChanged: Qt.callLater(browser.restore)
        onVisibleChanged: if (visible) Qt.callLater(browser.restore)
        Keys.onReturnPressed: if (currentIndex >= 0) browser.files.choose(browser.rows[currentIndex])
        Keys.onSpacePressed: event => {
            if (currentIndex < 0 || event.isAutoRepeat) return;
            selectCurrent();
            savePosition();
            browser.files.quickLook(browser.rows[currentIndex],browser.section);
        }
        Keys.onPressed: event => {
            if (event.key === Qt.Key_F && event.modifiers === Qt.ControlModifier) {
                browser.focusSearch(); event.accepted = true;
            }
        }
        // A model reset can transiently set currentIndex to zero. Only user
        // navigation should replace the identity restored across refreshes.
        function selectCurrent(): void {
            if (currentIndex >= 0 && browser.rows[currentIndex])
                browser.files.selected = browser.rows[currentIndex].key;
        }
        Keys.onReleased: event => {
            if ([Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_Home, Qt.Key_End,
                 Qt.Key_PageUp, Qt.Key_PageDown].includes(event.key)) selectCurrent();
        }
        delegate: Item {
            required property var modelData
            required property int index
            width: grid.cellWidth; height: grid.cellHeight
            FileTile {
                anchors.horizontalCenter: parent.horizontalCenter
                width: browser.list ? parent.width - 8 : parent.width - 24
                height: browser.list ? 62 : width + 46
                keyboard: grid.activeFocus && grid.currentIndex === parent.index
                shelfInk: browser.shelfInk
                collection: browser.section
                row: parent.modelData; files: browser.files; compact: browser.compact; list: browser.list
            }
        }
        Rectangle {
            anchors.centerIn: parent
            visible: !grid.count
            radius: 16; color: browser.compact ? "transparent" : "#f8f8f8"
            width: Math.min(parent.width, 416); height: Math.min(96, parent.height)
            Text {
                width: parent.width - 30; anchors.centerIn: parent; horizontalAlignment: Text.AlignHCenter
                text: browser.files.busy || (browser.files.awaiting && !browser.files.snapshot.places) ? qsTr("Looking for files…")
                    : browser.files.searching ? qsTr("No matches. Try another name or location.")
                    : browser.section === "All files" ? (browser.files.snapshot.unavailable ? qsTr("Folder unavailable. Choose another location.") : qsTr("This folder is empty."))
                    : browser.section === "Favourites" ? qsTr("Star a file to keep it here.")
                    : browser.section === "Shared" ? qsTr("No shared contributions")
                    : qsTr("Files you preview or open will appear here.")
                color: browser.compact ? browser.shelfInk : "#626662"; font.family: browser.family; font.pixelSize: 14; wrapMode: Text.Wrap
            }
        }
    }
    Loader {
        enabled: !browser.files.preview
        active: browser.overview
        y: header.height + 28
        width: parent.width; height: parent.height - y
        sourceComponent: FilesOverview { files: browser.files; onBlankTapped: browser.blankTapped() }
    }
    Loader {
        id: detailLoader
        readonly property bool wide: !!(browser.files.preview?.image || browser.files.preview?.video) && !browser.compact
        x: wide ? browser.previewLeft : 0
        width: browser.width - x + (wide ? browser.previewRight : 0)
        height: browser.height
        active: !!browser.files.preview && !browser.collapsed && (browser.compact
            ? browser.files.desktop.sidebarOpen && !browser.files.desktop.managerMode
            : browser.files.desktop.managerMode === "files")
        sourceComponent: browser.files.preview?.video ? videoViewer : wide ? imageViewer : detail
    }
    Component { id: videoViewer; VideoPreview { files: browser.files; compact: browser.compact } }
    Component { id: imageViewer; ImageQuickView { files: browser.files } }
    Component {
        id: detail
        FilePreview {
            files: browser.files; compact: browser.compact
            onExpand: browser.files.desktop.expandFiles(browser.section)
        }
    }
    Action {
        anchors.right: parent.right; anchors.bottom: parent.bottom
        visible: browser.compact && !browser.collapsed && !browser.files.preview
        width: 32; height: 32; dark: false; fill: "#171717"
        Accessible.name: qsTr("Expand into Files")
        Image { anchors.centerIn: parent; source: "assets/manager/expand.svg" }
        onClicked: browser.files.desktop.expandFiles(browser.section)
    }
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 6
        visible: !!browser.files.message
        width: Math.min(message.implicitWidth + 24, parent.width-12); height: message.height + 16
        color: "#303632"; radius: 10
        Text {
            id: message
            width: parent.width - 20; anchors.centerIn: parent; wrapMode: Text.Wrap
            text: browser.files.message; color: "white"; font.family: browser.family; font.pixelSize: 13
        }
    }
}
