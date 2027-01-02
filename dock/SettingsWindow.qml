import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import Quickshell
import "MotionAssets.js" as MotionAssets
import "SettingsIndex.js" as Index

Window {
    id: win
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
    readonly property color soft: dark ? "#a4a7a3" : "#868b87"
    readonly property color sheet: dark ? "#353535" : "white"
    readonly property color ctrl: dark ? "#3c3c3c" : "#e9e9e9"
    readonly property color hover: dark ? "#14ffffff" : "#0c000000"
    readonly property color backdrop: dark ? "#202122" : "#f3f3f3"
    readonly property int duration: desktop.reducedMotion ? 0 : 210
    readonly property bool narrow: width < 700
    readonly property bool full: visibility === Window.FullScreen
    property bool compact: false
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
    readonly property int limit: Math.min(776, Math.max(360, Screen.height - 64 - desktop.profile - 32))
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
    flags: Qt.Window | Qt.FramelessWindowHint
    transientParent: null
    width: compact ? 376 : 736
    height: desired
    Behavior on height {
        enabled: win.ready && win.visible && !win.full
        NumberAnimation { duration: win.duration; easing.type: Easing.OutCubic }
    }
    function present() {
        if (!available) return;
        if (!visible) {
            layout = Index.restore(desktop.preferences.value("settings/overview", ""));
            appearance = desktop.preferences.value("settings/appearance", "Auto");
            const saved = saver.current !== "off" ? saver.current : desktop.preferences.value("settings/art", "range");
            previousArt = saver.choices.indexOf(saved) > 0 ? saved : "range";
            selectTab(false);
            confirmation = "";
            saver.checkTiming();
        }
        if (!visible || visibility === Window.Minimized) showNormal();
        raise();
        requestActivate();
        Qt.callLater(() => ready = visible);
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
        if (row.compact) return;
        Qt.callLater(() => {
            if (!row || !expanded.includes(key)) return;
            reveal(row, desired);
        });
    }
    onClosing: event => { event.accepted = false; hide(); }
    onVisibilityChanged: desktop.settingsOpen = win.visible && win.visibility !== Window.Minimized
    onVisibleChanged: if (!visible) {
        desktop.settingsOpen = ready = false;
        desktop.overviewDrag = dragKey = "";
    }
    onAvailableChanged: if (!available && visible) hide()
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
    Shortcut { sequence: "Ctrl+W"; onActivated: win.close() }
    Shortcut { sequence: "Escape"; onActivated: {
        if (search.text || search.activeFocus) { search.clear(); root.forceActiveFocus(); }
        else if (win.full) win.showNormal();
        else win.close();
    } }

    component LabelText: Text {
        color: win.ink
        font.family: win.family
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
        border.color: win.hover
        Rectangle {
            width: parent.width
            radius: parent.radius
            height: 48 + Math.max(0,120 - page.contentY)
            color: win.dark ? "#80181818" : "#80ffffff"
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: parent.radius; color: win.dark ? "#1c1d1d" : "#f9f9f9" }
        }
        MouseArea { width: parent.width; height: 48; onPressed: win.startSystemMove() }
        Row {
            x: 16; y: 12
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
                        if (modelData === "fold") win.showMinimized();
                        else if (modelData === "close") win.close();
                        else if (win.full) win.showNormal();
                        else win.showFullScreen();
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
            width: 140; height: 48; anchors.horizontalCenter: parent.horizontalCenter
            horizontalAlignment: Text.AlignHCenter; text: win.title; font.weight: 600; font.variableAxes: ({"wght":600})
            opacity: Math.min(1, Math.max(0,(page.contentY - 88)/32))
        }
        AbstractButton {
            id: resize
            visible: !win.full
            x: parent.width-50; y: 8; width: 36; height: 32
            Accessible.name: win.narrow ? "Two columns" : "One column"
            onClicked: win.compact = !win.compact
            background: Rectangle { color: resize.hovered || resize.visualFocus ? win.hover : "transparent"; radius: 6 }
            contentItem: Item {
                Rectangle {
                    anchors.centerIn: parent; width: 17; height: 14; radius: 3; color: "transparent"; border.color: win.mid
                    Rectangle { visible: !win.narrow; anchors.centerIn: parent; width: 1; height: 13; color: win.mid }
                }
            }
        }
        Flickable {
            id: page
            y: 48; width: parent.width; height: parent.height-56
            contentWidth: width; contentHeight: 120 + win.band + body.implicitHeight + 8
            boundsBehavior: Flickable.StopAtBounds
            flickableDirection: Flickable.VerticalFlick
            clip: true
            interactive: !win.dragKey
            ScrollBar.vertical: ScrollBar { width: 8 }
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
            LabelText { x: 120; y: 24; height: 24; text: win.title; font.weight: 600; font.variableAxes: ({"wght":600}); font.pixelSize: 18 }
            LabelText { x: 120; y: 50; height: 20; text: qsTr("Adjust all your Spaces OS settings here."); font.pixelSize: 13; color: win.mid }
            Grid {
                id: body
                readonly property real targetHeight: {
                    if (!win.listing || stacks.count !== 2) return implicitHeight;
                    const a = stacks.itemAt(0)?.listHeight ?? 0, b = stacks.itemAt(1)?.listHeight ?? 0;
                    return win.narrow ? a + spacing + b : Math.max(a,b);
                }
                x: 16; y: 120 + win.band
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
        Rectangle {
            x: 0; y: 48 + Math.max(0,120 - page.contentY)
            height: win.band; width: parent.width; color: win.backdrop
            Rectangle {
                x: 16; y: 16; width: win.columnWidth; height: 48; radius: 8; color: win.ctrl
                Repeater {
                    model: ["Overview", "All settings"]
                    AbstractButton {
                        id: tab
                        required property string modelData
                        required property int index
                        x: 8 + index * (width+8); y: 8; width: (parent.width-24)/2; height: 32
                        text: modelData
                        readonly property bool selected: index ? win.listing : win.overview
                        onClicked: win.selectTab(index === 1)
                        background: Rectangle {
                            radius: 5
                            color: landing.containsDrag ? "#4313ac46" : tab.selected ? win.sheet : tab.hovered || tab.visualFocus ? win.hover : "transparent"
                        }
                        contentItem: LabelText {
                            text: tab.text; horizontalAlignment: Text.AlignHCenter; font.weight: 600; font.variableAxes: ({"wght":600})
                            color: tab.selected ? win.ink : win.soft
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
                    font.family: win.family; font.pixelSize: 14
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
