import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import "MotionAssets.js" as MotionAssets
import "SettingsIndex.js" as Index

FloatingWindow {
    id: win
    signal devices(string section)
    required property DesktopState desktop
    required property ScreenSaver saver
    required property bool online
    readonly property bool available: online && saver.available
    readonly property var hardware: desktop.controls
    readonly property string family: desktop.fontFamily
    property string user: Quickshell.env("USER") || qsTr("Home")
    property string appearance: "Auto"
    readonly property bool dark: appearance === "Auto" ? desktop.library.appearance === "dark" : appearance === "Dark"
    readonly property color ink: dark ? "#f8f8f8" : "#171717"
    readonly property color mid: dark ? "#c3c3c3" : "#6b6b6b"
    readonly property color soft: dark ? "#a4a7a3" : "#929992"
    readonly property color sheet: dark ? "#353535" : "white"
    readonly property color ctrl: dark ? "#3c3c3c" : "#e9e9e9"
    readonly property color hover: dark ? "#14ffffff" : "#0c000000"
    readonly property color chip: dark ? "#2e2e2e" : "#fafafa"
    readonly property bool glass: !!desktop.materials?.live && Quickshell.env("SPACES_REDUCED_TRANSPARENCY") !== "1"
    readonly property color backdrop: glass ? (dark ? "#c9202122" : "#bff3f3f3") : (dark ? "#222222" : "#eeeeec")
    // On fractional Wayland outputs the screen can report the rounded
    // buffer scale (2) while this window actually renders at 1.5.
    readonly property real displayScale: root.Window.window?.devicePixelRatio ?? 0
    property int availableWidth: desktop.approvedScreen?.width ?? 768
    readonly property int availableHeight: desktop.approvedScreen?.height ?? 840
    readonly property string displaySize: displayScale > 0 && desktop.approvedScreen
        ? Math.round(availableWidth * displayScale) + " × " + Math.round(availableHeight * displayScale) : ""
    property string clickMode: ""
    readonly property bool updatingTrackpad: trackpadProcess.running
    function trackpad(mode) {
        if (!available || trackpadProcess.running) return;
        trackpadProcess.command = [Quickshell.shellPath("../scripts/spaces-trackpad"), mode];
        trackpadProcess.running = true;
    }
    Process {
        id: trackpadProcess
        stdout: StdioCollector {
            onStreamFinished: {
                const mode = text.trim().split(" ").pop();
                win.clickMode = ["physical", "tapping"].includes(mode) ? mode : "";
            }
        }
        onExited: (code, status) => { if (code || status) win.clickMode = ""; }
    }
    onVisibleChanged: {
        if (visible) trackpad("status");
        else {
            ready = false;
            desktop.overviewDrag = dragKey = "";
        }
        desktop.settingsOpen = visible && !minimized;
    }
    Connections {
        target: win.contentItem.Window.window
        function onActiveChanged() {
            if (win.visible && win.contentItem.Window.window?.active) win.trackpad("status");
        }
    }
    onMinimizedChanged: desktop.settingsOpen = visible && !minimized
    readonly property int duration: desktop.reducedMotion ? 0 : 210
    readonly property bool narrow: width < 700
    readonly property bool full: fullscreen
    property bool all: false
    property string term: ""
    property string resizingSection: ""
    onNarrowChanged: resizingSection = ""
    property var priorRows: []
    property real priorScroll: 0
    readonly property real scrollOffset: page.contentY
    property string confirmation: ""
    function searchFor(value) {
        const next = value.trim();
        if (next === term) return;
        resizingSection = "";
        restoreScroll.stop();
        if (!term) {
            priorRows = expanded.slice();
            priorScroll = page.contentY;
        }
        term = next;
        if (term) {
            expanded = /hot ?corner|sleep|(?:screen|display) off/i.test(term) ? ["saver"] : [];
            page.contentY = Math.min(120, priorScroll);
        } else {
            expanded = priorRows;
            // The restored delegates must have their final heights first.
            restoreScroll.restart();
        }
    }
    Timer {
        id: restoreScroll
        interval: 1
        onTriggered: page.contentY = Math.min(win.priorScroll, Math.max(0,page.contentHeight-page.height))
    }
    Timer { id: briefly; interval: 1800; onTriggered: win.confirmation = "" }
    readonly property bool listing: all && !term
    readonly property bool overview: !all && !term
    property var layout: Index.initial
    property var expanded: []
    property string dragKey: ""
    property bool saverDetails: false
    property string previousArt: "range"
    property bool ready: false
    // Repeated hardware polls may replace arrays without changing any match.
    // Keep delegates (including open choosers and drag sources) alive.
    readonly property string matchKey: term ? JSON.stringify(Index.search(term, {
        user:[user], wifi:hardware.networks.map(n => n.name),
        bt:hardware.devices.map(d => d.name), dock:desktop.applications.map(a => a.name || "")
    })) : ""
    readonly property var results: matchKey ? JSON.parse(matchKey) : ({matches:[], related:[]})
    readonly property bool split: !!results.related.length
    readonly property int band: narrow ? 144 : 80
    readonly property int limit: Math.min(776, Math.max(360, availableHeight - 64 - desktop.profile - 32))
    // Measure the destination once, independently of each row's animated
    // height. Even a window with only 24 px left to grow gets the full ease.
    function listExtent(items, gap) {
        let total = Math.max(0, items.count - 1) * gap;
        for (let i = 0; i < items.count; ++i)
            total += items.itemAt(i)?.implicitHeight ?? 0;
        return total;
    }
    readonly property int desired: Math.min(limit, Math.max(360, 48 + 120 + band + body.targetHeight + 16))
    readonly property int columnWidth: (width - (narrow ? 32 : 48)) / (narrow ? 1 : 2)
    title: qsTr("Settings")
    color: "transparent"
    visible: false
    implicitWidth: availableWidth < 768 ? 376 : 736
    implicitHeight: easedHeight
    property int easedHeight: desired
    // A floating toplevel uses implicit size only on creation. Apply later
    // content changes to the connected window, leaving fullscreen to KWin.
    function fit() {
        const window = contentItem.Window.window;
        if (window && !full && visible) {
            window.width = implicitWidth;
            window.height = easedHeight;
        }
    }
    onEasedHeightChanged: fit()
    onImplicitWidthChanged: fit()
    onFullChanged: if (!full) Qt.callLater(fit)
    minimumSize: Qt.size(376,360)
    onWindowConnected: contentItem.Window.window.flags |= Qt.FramelessWindowHint

    // Paint, input and the compositor's background effect share one contour.
    property Region outline: Region { item: root; radius: root.radius }
    mask: outline
    BackgroundEffect.blurRegion: glass ? outline : null
    Behavior on easedHeight {
        enabled: win.ready && win.visible && !win.full
        NumberAnimation { duration: win.duration; easing.type: Easing.OutCubic }
    }
    // Start the existing short-lived reader before mapping the window.
    // Only wait for devices on Overview, never indefinitely for a slow one.
    readonly property bool firstSnapshot: layout.every(column => column.every(key => {
        const channel = ({wifi:"wifi", bt:"bluetooth", sound:"audio", display:"display"})[key];
        return !channel || !!hardware.current[channel];
    }))
    Timer { id: opening; interval: 160; onTriggered: win.revealWindow() }
    onFirstSnapshotChanged: if (firstSnapshot && opening.running) {
        // SystemControls publishes the reading in the same event as current.
        Qt.callLater(() => { if (opening.running && firstSnapshot) revealWindow(); });
    }
    function present() {
        if (!available || opening.running) return;
        if (!visible) {
            desktop.settingsOpen = true;
            layout = Index.restore(desktop.preferences.value("settings/overview", ""));
            appearance = desktop.preferences.value("settings/appearance", "Auto");
            const saved = saver.current !== "off" ? saver.current : desktop.preferences.value("settings/art", "range");
            previousArt = saver.choices.indexOf(saved) > 0 ? saved : "range";
            selectTab(false);
            confirmation = "";
            saver.checkTiming();
            if (!firstSnapshot) { opening.start(); return; }
        }
        revealWindow();
    }
    function revealWindow() {
        opening.stop();
        if (!available) return;
        visible = true;
        minimized = false;
        Qt.callLater(() => {
            fit();
            contentItem.Window.window?.requestActivate();
            ready = visible;
        });
    }
    function save(key, value) {
        desktop.preferences.setValue("settings/" + key, value);
        desktop.preferences.sync();
    }
    function place(key, add) {
        if (!available || !visible) return;
        if (!Index.ids.includes(key)) return;
        const present = layout.some(col => col.includes(key));
        if (!add && !present) return;
        if (!present || !add) {
            layout = Index.place(layout, key, add);
            save("overview", JSON.stringify(layout));
        }
        confirmation = !add ? qsTr("Removed from Overview")
            : present ? qsTr("Already in Overview") : qsTr("Added to Overview");
        briefly.restart();
    }
    function selectTab(next) {
        resizingSection = "";
        saverDetails = false;
        all = next;
        search.clear();
        restoreScroll.stop();
        expanded = [];
        page.contentY = 0;
        root.forceActiveFocus();
    }
    function reveal(row, windowHeight) {
        const y = row.mapToItem(page,0,0).y;
        const overflow = y + row.height - (windowHeight - 48) + 12;
        if (overflow > 0) page.contentY += Math.min(overflow, Math.max(0,y-band));
    }
    function toggle(key, row) {
        resizingSection = row.compact ? key : "";
        expanded = expanded.includes(key) ? expanded.filter(k => k !== key) : expanded.concat(key);
        if (key === "saver" && !expanded.includes(key)) saverDetails = false;
        // With Reduce Motion the delegate can reach its new height before
        // the Flickable has its new bounds. Reveal again after layout.
        if (row.compact && duration > 0) return;
        Qt.callLater(() => {
            if (!row || !expanded.includes(key)) return;
            reveal(row, desired);
        });
    }
    onAvailableChanged: if (!available) {
        opening.stop();
        visible = false;
        desktop.settingsOpen = false;
    }
    Connections {
        target: win.desktop
        function onSettingsRequested() {
            if (!win.available) return;
            win.desktop.arlo.opened = win.desktop.quickOpen = false;
            win.present();
        }
        function onRemovePlacement(section: string) { win.place(section, false); }
    }
    Connections {
        target: win.saver
        function onCurrentChanged() {
            if (win.saver.current !== "off" && win.visible) {
                win.previousArt = win.saver.current;
            }
        }
    }
    Shortcut { sequence: "Ctrl+F"; onActivated: { search.forceActiveFocus(); search.selectAll(); } }
    Shortcut { sequence: "Ctrl+W"; onActivated: win.visible = false }
    Shortcut { sequence: "Escape"; onActivated: {
        if (search.text || search.activeFocus) { search.clear(); root.forceActiveFocus(); }
        else if (win.full) win.fullscreen = false;
        else win.visible = false;
    } }

    component LabelText: Text {
        color: win.ink
        font.family: win.family
        font.weight: 500; font.variableAxes: ({"wght":500})
        font.pixelSize: 14
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
        elide: Text.ElideRight
    }
    Rectangle {
        id: root
        anchors.fill: parent
        focus: true
        radius: win.full ? 0 : 16
        color: win.backdrop
        readonly property bool pinned: page.contentY >= 120
        Rectangle {
            width: parent.width
            topLeftRadius: root.radius; topRightRadius: root.radius
            color: root.pinned ? (win.dark ? "#b3242424" : "#b3f6f6f5") : (win.dark ? "#80181818" : "#80ffffff")
            // Continue the compact material under the pinned strip, stopping
            // within the rounded window instead of repainting the outer edge.
            height: root.pinned ? 48 + win.band : 48 + Math.max(0,120 - page.contentY)
        }
        MouseArea { width: parent.width; height: 48; onPressed: win.startSystemMove() }
        Rectangle {
            x: 15; y: 15; width: 66; height: 26; radius: 9
            color: win.dark ? "#3c3c3c" : "#f1efec"; border.color: win.hover
        }
        Row {
            x: 16; y: 16
            Repeater {
                model: ["fold","expand","close"]
                AbstractButton {
                    id: action
                    required property string modelData
                    width: modelData === "expand" ? 20 : 22; height: 24
                    leftPadding: modelData === "fold" ? 2 : 0
                    rightPadding: modelData === "close" ? 2 : 0
                    Accessible.name: modelData === "fold" ? "Minimise" : modelData === "close" ? "Close" : win.full ? "Restore" : "Fullscreen"
                    onClicked: {
                        if (modelData === "fold") win.minimized = true;
                        else if (modelData === "close") win.visible = false;
                        else if (win.full) win.fullscreen = false;
                        else win.fullscreen = true;
                    }
                    background: Rectangle { radius: 8; color: action.hovered || action.visualFocus ? win.hover : "transparent" }
                    contentItem: Item {
                        // Fold includes its complete 20 x 24 hit area in the SVG.
                        Image {
                            anchors.centerIn: parent
                            anchors.alignWhenCentered: false
                            width: action.modelData === "fold" ? 20 : action.modelData === "expand" ? 11 : 10
                            height: action.modelData === "fold" ? 24 : width
                            source: "file://" + Quickshell.shellPath("../session/window-controls/" + (win.dark ? "dark-" : "light-") + action.modelData + ".svg")
                            sourceSize: Qt.size(width*2, height*2)
                            fillMode: Image.PreserveAspectFit
                            smooth: true
                        }
                    }
                }
            }
        }
        LabelText {
            width: 140; y: 4; height: 48; anchors.horizontalCenter: parent.horizontalCenter
            horizontalAlignment: Text.AlignHCenter; text: win.title; font.weight: 600; font.variableAxes: ({"wght":600})
            opacity: Math.min(1, Math.max(0,(page.contentY - 88)/32))
        }
        Flickable {
            id: page
            y: 48; width: parent.width; height: parent.height-56
            contentWidth: width; contentHeight: 120 + win.band + body.implicitHeight + 8
            boundsBehavior: Flickable.StopAtBounds
            flickableDirection: Flickable.VerticalFlick
            clip: true
            interactive: !win.dragKey
            ScrollBar.vertical: ScrollBar { width: 6; policy: ScrollBar.AsNeeded; visible: active }
            Rectangle {
                x: 16; y: 8; width: 80; height: 80; radius: 12
                color: win.dark ? "#101011" : "#d9d9d9"
                Image {
                    anchors.centerIn: parent
                    anchors.verticalCenterOffset: -2
                    width: parent.width; height: parent.height
                    source: MotionAssets.settings.fallback
                    mipmap: true
                }
            }
            LabelText { x: win.narrow ? 112 : 120; y: 20; height: 24; text: win.title; font.weight: 600; font.variableAxes: ({"wght":600}); font.pixelSize: 18 }
            LabelText {
                x: win.narrow ? 112 : 120; y: 46; width: parent.width-x-12; height: 38
                text: qsTr("Adjust all your Spaces OS settings here.\nDrag a section to Overview to add it.")
                lineHeight: 18; lineHeightMode: Text.FixedHeight
                font.pixelSize: win.narrow ? 12 : 13; color: win.mid
            }
            // Clip the scrolling rows at the sticky strip. Painting a second
            // tinted rectangle over them would double the opacity at its ends.
            Item {
                id: viewport
                readonly property real scrolled: Math.max(0,page.contentY - 120)
                y: 120 + win.band + scrolled
                width: page.width
                height: Math.max(0,page.height-win.band)
                clip: true
                Grid {
                    id: body
                    readonly property real targetHeight: {
                        if (!win.listing || stacks.count !== 2) return implicitHeight;
                        const a = stacks.itemAt(0)?.listHeight ?? 0, b = stacks.itemAt(1)?.listHeight ?? 0;
                        return win.narrow ? a + spacing + b : Math.max(a,b);
                    }
                    x: 16; y: -viewport.scrolled
                    columns: win.narrow ? 1 : 2
                    spacing: 16
                    Repeater {
                        id: stacks
                        model: win.desktop.kwinLogin ? 2 : 0
                        Column {
                            id: stack
                            readonly property real listHeight: win.listExtent(groups,spacing)
                            required property int index
                            readonly property var cards: win.overview ? win.layout[index] : win.split ?
                                (index ? win.results.related : win.results.matches) : win.results.matches.filter((_,i) => i % 2 === index)
                            width: win.columnWidth
                            spacing: 16
                            LabelText {
                                visible: !!win.term && (win.split || (!stack.index && !win.results.matches.length))
                                leftPadding: 16; height: 16; font.weight: 600; font.variableAxes: ({"wght":600}); font.pixelSize: 13
                                text: !win.results.matches.length ? qsTr("No settings found") : stack.index ? qsTr("Related settings")
                                    : win.results.matches.length === 1 ? qsTr("Best match") : qsTr("Matches")
                            }
                            LabelText {
                                visible: !stack.index && (!!win.term && !win.results.matches.length || win.overview && !win.layout[0].length && !win.layout[1].length)
                                leftPadding: 16; color: win.mid; font.pixelSize: 13
                                text: win.term ? qsTr("Try “volume”, “tap” or “motion”.") : qsTr("Drag a section from All settings to Overview.")
                            }
                            Repeater {
                                id: groups
                                model: win.listing ? Index.groups[stack.index] : []
                                Rectangle {
                                    id: group
                                    implicitHeight: win.listExtent(rows,0)
                                    required property var modelData
                                    width: stack.width; height: entries.implicitHeight; radius: 12; color: win.sheet
                                    Column {
                                        id: entries
                                        width: parent.width
                                        Repeater {
                                            id: rows
                                            model: group.modelData
                                            SettingsSection {
                                                required property string modelData
                                                required property int index
                                                host: win; section: modelData; compact: true
                                                rule: index > 0
                                            }
                                        }
                                    }
                                }
                            }
                            Repeater {
                                model: win.listing ? [] : stack.cards
                                SettingsSection {
                                    required property string modelData
                                    host: win; section: modelData
                                }
                            }
                        }
                    }
                }
            }
        }
        Item {
            x: 0; y: 48 + Math.max(0,120 - page.contentY)
            height: win.band; width: parent.width
            Rectangle {
                x: 16; y: 16; width: win.columnWidth; height: 48; radius: 8; color: win.ctrl
                Rectangle {
                    objectName: "selection"
                    visible: !win.term
                    x: win.all ? 16 + width : 8; y: 8
                    width: (parent.width-24)/2; height: 32; radius: 6
                    color: win.sheet
                    Behavior on x { NumberAnimation { duration: win.duration; easing.type: Easing.OutCubic } }
                }
                Repeater {
                    id: tabs
                    model: ["Overview", "All settings"]
                    AbstractButton {
                        id: tab
                        required property string modelData
                        required property int index
                        x: 8 + index * (width+8); y: 8; width: (parent.width-24)/2; height: 32
                        text: modelData
                        readonly property bool selected: index ? win.listing : win.overview
                        objectName: index ? "tabAll" : "tabOverview"
                        function activateTab(i, keyboard) {
                            win.selectTab(i === 1);
                            if (keyboard) tabs.itemAt(i).forceActiveFocus(Qt.TabFocusReason);
                        }
                        onClicked: activateTab(index,visualFocus)
                        Accessible.role: Accessible.PageTab
                        Accessible.selected: selected
                        Keys.onLeftPressed: activateTab(0,true)
                        Keys.onRightPressed: activateTab(1,true)
                        background: Rectangle {
                            radius: 6; color: "transparent"
                            border.width: landing.containsDrag ? 2 : tab.visualFocus ? 1 : 0
                            border.color: landing.containsDrag ? "#36acee" : win.mid
                        }
                        contentItem: LabelText {
                            text: tab.text; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 13
                            font.weight: 500; font.variableAxes: ({"wght":500})
                            color: tab.selected ? win.ink : tab.hovered ? win.mid : win.soft
                        }
                        DropArea {
                            id: landing
                            anchors.fill: parent
                            enabled: !tab.index && !win.overview && !!win.dragKey
                            onEntered: event => event.accepted = event.formats.includes("application/x-spaces-section")
                            onDropped: event => {
                                if (!enabled || !event.formats.includes("application/x-spaces-section")) return;
                                const key = win.dragKey;
                                event.acceptProposedAction();
                                Qt.callLater(() => win.place(key,true));
                            }
                        }
                    }
                }
            }
            Rectangle {
                width: win.columnWidth; height: 48; radius: 8; color: win.ctrl
                x: win.narrow ? 16 : 32+width; y: win.narrow ? 80 : 16
                Rectangle {
                    x: 17; y: 16; width: 13; height: 13; radius: 7
                    color: "transparent"; border.color: win.ink; border.width: 1.7
                    Rectangle { color: win.ink; x: 10; y: 12; width: 7; height: 2; radius: 1; rotation: 45 }
                }
                TextField {
                    id: search
                    x: 48; width: parent.width - 88; height: 48; padding: 0
                    font.family: win.family; font.pixelSize: 13; font.weight: 500; font.variableAxes: ({"wght":500})
                    placeholderText: qsTr("Search for any setting")
                    Accessible.name: placeholderText
                    placeholderTextColor: win.soft; color: win.ink
                    background: Item {}
                    onTextChanged: win.searchFor(text)
                }
                AbstractButton {
                    x: parent.width-40; width: 36; height: 48; visible: !!search.text
                    Accessible.name: qsTr("Clear search")
                    contentItem: LabelText { text: "×"; font.pixelSize: 22; horizontalAlignment: Text.AlignHCenter }
                    onClicked: { search.clear(); search.forceActiveFocus(); }
                }
            }
        }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            y: 8; height: 32; radius: 16; width: feedback.implicitWidth + 32
            visible: !!win.confirmation
            color: win.ink
            LabelText {
                id: feedback
                anchors.centerIn: parent
                text: win.confirmation; color: win.sheet; font.pixelSize: 13
                Accessible.role: Accessible.AlertMessage
                Accessible.name: text
            }
        }
    }
}
