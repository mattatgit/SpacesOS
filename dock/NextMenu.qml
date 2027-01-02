import QtQuick
import QtQuick.Controls.Basic
import "IssueIndex.js" as Issues

Popup {
    id: menu
    required property var host
    property string section: ""
    property var card: null
    property var trigger: null
    readonly property bool tiny: host.width < 336
    readonly property var entries: {
        switch (section) {
        case "ask": return [...Issues.recipients.map(r => ["Ask "+r,r]), ["Copy link","Link"]];
        case "scope": return [["Backlog","Backlog",host.scope==="Backlog"],["All open","All open",host.scope==="All open"]];
        case "source": return [["SpacesOS issues","issues"],["Refresh now","refresh"]];
        case "layout": return [
            ...(tiny ? [["Backlog","Backlog"],["All open","All open"],["Saved","Saved"],["Filters","filter",false,true],
                ["Previous page","prev"],["Next page","next"]] : []),
            [host.placement.requestedRows === 1 ? "Show two rows" : "Show one row","rows"],
            ["Always show header","pin",host.pinned], ["Widget at rest","rest",false,true],
            ["Move widget","move"], ["Remove Up Next","remove"]];
        case "rest": return [["Widget at rest","layout",false,false,true]];
        case "filter": return [...Issues.fields.map((k,i) => [Issues.names[i],k,false,true,false,host.filters[k] || "All"]),
            ["Clear filters","clear"]];
        default:
            const key = section;
            if (!Issues.fields.includes(key)) return [];
            const rows = Issues.filter(host.feed.rows,host.options,key);
            const choices = key === "order" ? Issues.orders : ["",...new Set(rows.map(r => r[key]).concat(host.filters[key]).filter(Boolean).sort())];
            return [[Issues.names[Issues.fields.indexOf(key)],"filter",false,false,true],
                ...choices.map(v => [v || "All",v,host.filters[key] === v])];
        }
    }
    function show(button, name, issue) {
        card = issue ?? null;
        trigger = button;
        section = name;
        open();
        focusList();
    }
    function focusList() {
        list.currentIndex = 0; list.positionViewAtBeginning(); list.forceActiveFocus();
    }
    function change(name) {
        const back = entries[0]?.[4] && entries[0][1] === name;
        section = name;
        focusList();
        if (!host.motion) return;
        slide.from = back ? -26 : 26;
        transition.restart();
    }
    function choose(row) {
        if (!row) return;
        const action = row[1];
        if (row[3] || row[4]) { change(action); return; }
        const group = section;
        close();
        if (group === "ask") host.copyIssue(card, action);
        else if (Issues.fields.includes(group)) host.filter(group,action);
        else if (action === "clear") host.filter();
        else if (action === "refresh") host.feed.refresh();
        else if (action === "issues") Qt.openUrlExternally(Issues.repository);
        else if (action === "rows") host.placement.resize(3-host.placement.requestedRows);
        else if (action === "pin") {
            host.pinned = !host.pinned;
            host.desktop.preferences.setValue("upNext/header",Number(host.pinned));
            host.desktop.preferences.sync();
        } else if (action === "move") Qt.callLater(host.moveTile);
        else if (action === "remove") host.placement.setAdded(false);
        else if (action === "prev") host.turn(-1);
        else if (action === "next") host.turn(1);
        else host.selectScope(action);
    }
    parent: host
    popupType: Popup.Item
    focus: true
    padding: 6; width: section === "ask" ? 176 : section === "scope" ? 154 : 252
    height: Math.min(host.placement.area.height,12+entries.length*32+(section==="rest" ? 164 : 0))
    readonly property point anchor: trigger ? trigger.mapToItem(host,trigger.width,trigger.height) : Qt.point(0,0)
    x: Math.max(-host.x+4,Math.min(anchor.x-width,host.placement.area.width-host.x-width-4))
    y: Math.max(host.placement.area.y-host.y,anchor.y+height+6 <= host.placement.area.y+host.placement.area.height-host.y
        ? anchor.y+6 : anchor.y-(trigger?.height ?? 0)-height-6)
    background: Rectangle {
        radius: 12; color: menu.host.dark ? "#303133" : "#fafaf9"
        border.width: 1; border.color: menu.host.dark ? "#40ffffff" : "#24000000"
    }
    contentItem: Column {
        id: page
        clip: true
        transform: Translate { id: shift }
        ParallelAnimation {
            id: transition
            NumberAnimation { id: slide; target: shift; property: "x"; to: 0; duration: 160; easing.type: Easing.OutCubic }
            NumberAnimation { target: page; property: "opacity"; from: 0.3; to: 1; duration: 125 }
        }
        ListView {
            id: list
            width: parent.width; height: menu.height-12-(tuning.visible ? 164 : 0)
            model: menu.entries; clip: true; keyNavigationWraps: true
            Keys.onReturnPressed: menu.choose(menu.entries[currentIndex])
            Keys.onEnterPressed: menu.choose(menu.entries[currentIndex])
            Keys.onSpacePressed: menu.choose(menu.entries[currentIndex])
            Keys.onRightPressed: if (menu.entries[currentIndex]?.[3]) menu.choose(menu.entries[currentIndex])
            Keys.onLeftPressed: if (menu.entries[0]?.[4]) menu.change(menu.entries[0][1])
            delegate: AbstractButton {
                required property var modelData
                required property int index
                width: list.width; height: 32; hoverEnabled: true
                Accessible.name: modelData[0]; focusPolicy: Qt.NoFocus
                onHoveredChanged: if (hovered) list.currentIndex = index
                onClicked: menu.choose(modelData)
                background: Rectangle {
                    radius: 7
                    color: list.currentIndex === index ? menu.host.press : "transparent"
                }
                contentItem: Item {
                    NextGlyph {
                        x: 4; y: 7; scale: 0.8; ink:menu.host.ink
                        visible: !!modelData[4] || !!modelData[2]
                        symbol: modelData[4] ? "left" : "tick"
                    }
                    Text {
                        x: 25; anchors.verticalCenter: parent.verticalCenter
                        text: modelData[0]; textFormat: Text.PlainText; color: menu.host.ink
                        font.family: menu.host.family; font.pixelSize: 14; font.weight: Font.Medium
                    }
                    Text {
                        anchors.right: parent.right; anchors.rightMargin: 28; anchors.verticalCenter: parent.verticalCenter
                        color:menu.host.meta; text:modelData[5] ?? ""; textFormat: Text.PlainText
                        font.family:menu.host.family; font.pixelSize:13
                    }
                    NextGlyph {
                        x: parent.width-22; y: 7; scale:0.72; ink:menu.host.meta; symbol:"right"; visible:!!modelData[3]
                    }
                }
            }
        }
        Column {
            id: tuning
            visible: menu.section === "rest"; width: parent.width-22; x: 11; spacing: 6
            Repeater {
                model: ["Opacity","Icon saturation"]
                Column {
                    required property string modelData
                    required property int index
                    width: tuning.width
                    Row {
                        width: parent.width
                        Text { width: parent.width-44; text: modelData; font.family:menu.host.family; font.pixelSize:14; color:menu.host.ink }
                        Text { text: Math.round(slider.value)+"%"; font.family:menu.host.family; font.pixelSize:13; color:menu.host.meta }
                    }
                    Slider {
                        id: slider
                        objectName: index ? "colour" : "strength"
                        width: parent.width; height: 36
                        from: index ? 0 : 20; to: 100; stepSize: 1
                        Accessible.name: modelData
                        value: index ? menu.host.style.colour : menu.host.style.strength
                        onMoved: {
                            const style = menu.host.style;
                            style.change(index ? style.strength : value,index ? value : style.colour);
                        }
                        background: Rectangle {
                            x: slider.leftPadding; y: 15; width: slider.availableWidth; height: 7; radius: 4; color: menu.host.press
                            Rectangle { width: slider.visualPosition * parent.width; height: 7; radius: 4; color: menu.host.meta }
                        }
                        handle: Rectangle {
                            x: slider.leftPadding + slider.visualPosition*(slider.availableWidth-width); y:9
                            width:18; height:18; radius:9; color: "white"; border.color:slider.visualFocus ? "#2288dd" : "#33000000"
                        }
                    }
                }
            }
            NextButton {
                objectName: "resetRest"
                text: "Reset to defaults"; host: menu.host; width: parent.width; normal: menu.host.press
                onClicked: menu.host.style.change(65,60)
            }
        }
    }
}
