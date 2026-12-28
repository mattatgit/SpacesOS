import QtQuick
import QtQuick.Controls.Basic

Popup {
    id: menu
    objectName: "worldMenu"
    required property WorldClocks world
    required property var material
    required property date liveTime
    readonly property color ink: material?.ink ?? "white"
    readonly property color secondary: Qt.alpha(ink,0.78)
    readonly property color accent: ink.hslLightness > .5 ? "#c0b6ff" : "#482eb4"
    readonly property double instant: scrub.instant
    readonly property int today: visible && world ? world.at("clock",scrub.live).day : 0
    readonly property bool moving: !!world?.draft.keyboard
    readonly property bool dragging: !!world?.draft.dragging
    property string page: "list"
    property string chosen: "clock"
    property int selected: 0
    property bool keyboardNav: false
    property string notice: ""
    readonly property var results: page === "add" ? world.search(search.text) : []
    readonly property var actions: {
        if (page !== "actions") return [];
        const entries = [{op:"place", text: world.placed(chosen) ? qsTr("Move on Home") : qsTr("Add to Home")}];
        if (world.placed(chosen)) entries.push({op:"remove",text:qsTr("Remove from Home")});
        const i = world.favourites.indexOf(chosen);
        if (i > 0) entries.push({op:"up", text:qsTr("Move up")});
        if (i >= 0 && i + 1 < world.favourites.length) entries.push({op:"down", text:qsTr("Move down")});
        if (i >= 0) entries.push({op:"forget", text:qsTr("Remove from list")});
        return entries;
    }

    popupType: Popup.Window
    x: 0; y: parent.height
    // Keep the painted surface at 216 × 336. The transparent insets
    // leave space for the shadow when KWin slides it away from the edge.
    width: 216 + 18; height: 336 + 8
    padding: 0; topInset: 8; topPadding: 8; rightInset: 18; rightPadding: 18
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    onAboutToShow: {
        keyboardNav = false;
        notice = "";
        resetPage(0);
        list.positionViewAtBeginning();
    }
    onAboutToHide: {
        world?.draft.cancel();
        scrub.reset();
        search.text = "";
        page = "list";
    }
    background: DockSurface { material: menu.material; tint: "#3d3d3d" }

    function resetPage(index) {
        page = "list";
        selected = Math.max(0,index);
        search.text = "";
        root.forceActiveFocus();
        list.positionViewAtIndex(selected, ListView.Contain);
    }
    function openSearch() {
        page = "add"; selected = 0;
        search.forceActiveFocus();
    }
    function actionsFor(id) {
        chosen = id;
        selected = 0;
        page = "actions";
        root.forceActiveFocus();
    }
    function addResult(i) {
        const id = results[i];
        if (!id) return;
        world.add(id);
        resetPage(world.rows.indexOf(id));
        Qt.callLater(() => list.positionViewAtIndex(selected,ListView.Contain));
    }
    function alertFull() {
        notice = qsTr("No free cell on Home");
        clearNotice.restart();
    }
    function place(id) {
        if (!world.start(id,true)) { alertFull(); return; }
        resetPage(world.rows.indexOf(id));
    }
    function perform(i) {
        const op = actions[i]?.op;
        if (!op) return;
        if (op === "place") return place(chosen);
        if (op === "remove") world.saveTile(chosen,false,world.layout[chosen] ?? Qt.point(0,0));
        else world.edit(chosen, op === "up" ? -1 : op === "down" ? 1 : 0);
        resetPage(world.rows.indexOf(chosen));
    }
    function inside(point) {
        return point.x >= 0 && point.x < root.width && point.y >= 0 && point.y < root.height;
    }
    function beginDrag(id) {
        if (world.start(id,false)) return true;
        alertFull();
        return false;
    }
    function aim(point) {
        if (!dragging) return;
        // The layer is pinned to the top-left of the Home output. Keep
        // the original popup grab until release, even outside its bounds.
        const origin = root.mapToGlobal(0,0);
        world.draft.pointAt(origin.x + point.x, origin.y + point.y);
        if (inside(point)) world.draft.onGrid = false;
    }
    function drop(point) {
        if (!dragging) return;
        aim(point);
        const ok = world.draft.accepted;
        world.draft.commit();
        if (ok) close();
    }
    function select(delta) {
        const view = page === "add" ? matches : page === "actions" ? commands : list;
        selected = Math.max(0,Math.min(view.count - 1, selected + delta));
        view.positionViewAtIndex(selected,ListView.Contain);
        keyboardNav = true;
    }
    function key(event) {
        const k = event.key;
        const enter = [Qt.Key_Return,Qt.Key_Enter,Qt.Key_Space].includes(k);
        if (moving || dragging) {
            if (moving || k === Qt.Key_Escape) world.draft.handleKey(event);
            if (!world.draft.editing) close();
            event.accepted = true;
            return;
        }
        if (k === Qt.Key_Escape) {
            if (page === "list") close(); else resetPage(world.rows.indexOf(chosen));
        } else if (k === Qt.Key_Up || k === Qt.Key_Down || k === Qt.Key_Tab || k === Qt.Key_Backtab) {
            select(k === Qt.Key_Up || k === Qt.Key_Backtab ? -1 : 1);
        } else if (enter && !(page === "add" && k === Qt.Key_Space)) {
            if (!event.isAutoRepeat) {
                if (page === "add") addResult(selected);
                else if (page === "actions") perform(selected);
                else place(world.rows[selected]);
            }
        } else if (page !== "list") return;
        else if (k === Qt.Key_Left || k === Qt.Key_Right)
            scrub.nudge((k === Qt.Key_Left ? -1 : 1) * (event.modifiers & Qt.ShiftModifier ? 15 : 1));
        else if (k === Qt.Key_Home || k === Qt.Key_N) scrub.reset();
        else if ([Qt.Key_Plus,Qt.Key_Equal,Qt.Key_A].includes(k)) openSearch();
        else if (k === Qt.Key_Menu || k === Qt.Key_M || k === Qt.Key_F10) actionsFor(world.rows[selected]);
        else return;
        event.accepted = true;
    }

    contentItem: FocusScope {
        id: root
        focus: true
        Keys.onPressed: event => menu.key(event)
        Timer { id: clearNotice; interval: 1800; onTriggered: menu.notice = "" }
        component Caption: Text {
            font.family: menu.font.family
            font.pixelSize: 12; font.weight: Font.Medium
            color: menu.ink
            verticalAlignment: Text.AlignVCenter
            textFormat: Text.PlainText; elide: Text.ElideRight
        }
        component Command: Button {
            id: button
            property bool highlight: false
            focusPolicy: Qt.NoFocus; hoverEnabled: true
            height: 32
            background: Rectangle {
                color: button.hovered || button.down || button.highlight ? Qt.alpha(menu.ink,0.1) : "transparent"
                radius: 6
            }
            contentItem: Caption {
                text: button.text
                font: button.font
                color: menu.ink
                horizontalAlignment: Text.AlignHCenter
            }
        }
        Caption {
            x: 16; height: 40; width: reset.visible ? 105 : 150
            text: menu.page === "add" ? qsTr("Add city") : menu.page === "actions"
                ? (menu.chosen === "clock" ? qsTr("Device clock") : menu.world.catalogue[menu.chosen].name)
                : qsTr("World clock")
            font.pixelSize: 14; font.weight: Font.DemiBold
        }
        Command {
            id: reset
            visible: menu.page === "list" && (menu.moving || scrub.reviewing)
            enabled: !menu.moving || menu.world.draft.accepted
            opacity: enabled ? 1 : .5
            x: 119; y: 5; width: 49; height: 30
            text: menu.moving ? qsTr("Place") : qsTr("Now")
            font.pixelSize: 12; font.weight: Font.DemiBold
            onClicked: {
                if (menu.moving) { menu.world.draft.commit(); menu.close(); }
                else scrub.reset();
            }
            background: Rectangle { radius: 15; color: Qt.alpha(menu.accent, reset.hovered ? .32 : .18) }
        }
        Command {
            x: 171; y: 4; width: 36
            readonly property bool adding: menu.page === "list" && !menu.moving
            text: adding ? "+" : "×"
            font.pixelSize: 22
            Accessible.name: adding ? qsTr("Add city") : qsTr("Back to World clock")
            onClicked: {
                if (menu.moving) menu.world.draft.cancel();
                else if (adding) menu.openSearch();
                else menu.resetPage(menu.world.rows.indexOf(menu.chosen));
            }
        }
        ListView {
            id: list
            visible: menu.page === "list"
            y: 40; width: parent.width; height: 256
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: menu.visible && menu.world ? menu.world.rows : []
            interactive: !menu.dragging && !menu.moving
            ScrollBar.vertical: ScrollBar { width: 5; policy: ScrollBar.AsNeeded }
            delegate: WorldCityRow {
                required property string modelData
                width: list.width
                cityId: modelData
                menu: root.popup
                enabled: !root.popup.moving
            }
            Caption {
                visible: list.count === 1
                x: 16; y: 95; width: 184
                color: menu.secondary
                wrapMode: Text.WordWrap
                text: qsTr("Add a city with +. Drag a clock onto Home or select it for more options.")
            }
        }
        readonly property var popup: menu
        WorldScrubber {
            id: scrub
            visible: menu.page === "list" && !menu.moving && !menu.dragging && !menu.notice
            x: 16; y: 296; width: 184; height: 40
            ink: menu.ink; accent: menu.accent
            family: menu.font.family
            live: Math.floor(menu.liveTime.getTime()/60000)*60000
        }
        Caption {
            visible: menu.moving || menu.dragging || !!menu.notice
            x: 12; y: 296; width: 192; height: 40
            horizontalAlignment: Text.AlignHCenter
            color: menu.accent
            text: menu.notice || (!menu.world?.draft.onGrid ? qsTr("Drag onto Home")
                : !menu.world.draft.accepted ? qsTr("Occupied · Try another cell")
                : menu.moving ? qsTr("Arrow keys · Return to place") : qsTr("Release to place on Home"))
        }
        TextField {
            id: search
            visible: menu.page === "add"
            x: 12; y: 40; width: 192; height: 32
            leftPadding: 9; rightPadding: 9
            font: menu.font
            color: menu.ink
            placeholderText: qsTr("Search cities")
            placeholderTextColor: menu.secondary
            background: Rectangle { radius: 7; color: Qt.alpha(menu.ink,.09) }
            Keys.onPressed: event => menu.key(event)
            onTextChanged: if (menu.page === "add") { menu.selected = 0; matches.positionViewAtBeginning(); }
        }
        ListView {
            id: matches
            visible: menu.page === "add"
            x: 8; y: 78; width: 200; height: 246
            clip: true; boundsBehavior: Flickable.StopAtBounds
            model: menu.results
            ScrollBar.vertical: ScrollBar { width: 5; policy: ScrollBar.AsNeeded }
            delegate: Command {
                required property string modelData
                required property int index
                width: matches.width; height: 42
                highlight: menu.selected === index
                text: menu.world.catalogue[modelData].name
                onClicked: menu.addResult(index)
                contentItem: Column {
                    Caption { width: parent.width; text: parent.parent.text; font.weight: Font.DemiBold }
                    Caption {
                        width: parent.width; font.pixelSize: 10; color: menu.secondary
                        text: menu.world.catalogue[parent.parent.modelData].zone.replace(/_/g," ")
                    }
                }
            }
            Caption { x: 8; y: 8; visible: !matches.count; text: qsTr("No matching cities") }
        }
        ListView {
            id: commands
            visible: menu.page === "actions"
            x: 8; y: 42; width: 200; height: 240
            model: menu.actions
            delegate: Command {
                required property var modelData
                required property int index
                width: commands.width; height: 36
                text: modelData.text
                highlight: menu.keyboardNav && menu.selected === index
                onClicked: menu.perform(index)
            }
        }
    }
}
