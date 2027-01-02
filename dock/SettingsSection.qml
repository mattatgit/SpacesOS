import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import Quickshell
import "SettingsIndex.js" as Index

Rectangle {
    id: panel
    required property var host
    required property string section
    property bool compact: false
    property bool rule: false
    readonly property var desktop: host.desktop
    readonly property var saver: host.saver
    readonly property var hw: host.hardware
    readonly property bool opened: host.expanded.includes(section)
    readonly property bool expanded: !compact || opened
    readonly property string name: Index.catalogue[section][0]
    readonly property bool switched: expanded && ["saver","wifi","bt","sound"].includes(section)
    readonly property bool on: section === "saver" ? saver.current !== "off" : section === "wifi" ? hw.wifi
        : section === "bt" ? hw.bluetooth : !hw.muted
    function radio(channel, available, summary) {
        if (!available) return hw.state(channel) === "loading" ? "Checking…" : "Unavailable";
        return hw.caption(channel,summary);
    }
    readonly property string summary: {
        switch (section) {
        case "user": return host.user;
        case "look": return host.appearance;
        case "access": return desktop.reducedMotion ? "Reduced motion" : "Standard";
        case "clock": return desktop.arlo.clockFormat + " hour";
        case "dock": return desktop.profile + " px";
        case "saver": return saver.names[saver.choices.indexOf(saver.current)];
        case "lock": return saver.activeMinutes?.[1] === saver.minutes[1] ? saver.minutes[1] + " min"
            : saver.checking ? "Checking…" : "Unconfirmed";
        case "display": return hw.brightness < 0 ? "" : hw.brightness + "%";
        case "wifi": return radio("wifi", hw.wifiAvailable, hw.wifiSummary);
        case "bt": return radio("bluetooth", hw.bluetoothAvailable, hw.bluetooth
            ? hw.devices.filter(d => d.connected).map(d => d.name).join(", ") || "Not connected" : "Off");
        case "sound": return hw.volume < 0 ? "" : hw.muted ? "Muted" : hw.volume + "%";
        case "power": return desktop.charge < 0 ? "" : Math.round(desktop.charge) + "%";
        default: return "";
        }
    }
    width: host.columnWidth
    implicitHeight: expanded ? Math.max(160, 48 + details.height + 16) : 48
    height: implicitHeight
    clip: compact
    Behavior on height {
        enabled: panel.compact && !!panel.host.resizingSection && panel.host.duration > 0
        NumberAnimation { duration: panel.host.duration; easing.type: Easing.OutCubic }
    }
    // Grow in place until the window hits its limit, then scroll only the
    // overflow, keeping the triggering header below the sticky navigation.
    onHeightChanged: if (compact && expanded && host.resizingSection === section)
        host.reveal(panel, host.limit)
    color: compact ? "transparent" : host.sheet
    radius: 12
    Rectangle { visible: panel.rule; x: 56; width: parent.width-72; height: 1; color: panel.host.hover }
    component Sample: Item {
        id: sample
        property url artwork
        layer.enabled: true
        layer.effect: MultiEffect { maskEnabled: true; maskSource: clipping }
        Rectangle { id: clipping; anchors.fill: parent; radius: 8; visible: false; layer.enabled: true }
        Rectangle { anchors.fill: parent; color: panel.host.ctrl }
        Image {
            anchors.fill: parent
            source: sample.artwork; sourceSize.width: 320
            fillMode: Image.PreserveAspectCrop; mipmap: true
        }
    }
    component Caption: Text {
        font.family: panel.host.family; font.pixelSize: 13; color: panel.host.mid
        textFormat: Text.PlainText; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter
    }
    component Choice: AbstractButton {
        id: opt
        property bool chosen: false
        height: 32
        implicitWidth: label.implicitWidth+22
        opacity: enabled ? 1 : 0.42
        background: Rectangle {
            radius: 6
            color: opt.down || opt.hovered || opt.visualFocus ? panel.host.hover : opt.chosen ? panel.host.ink : panel.host.ctrl
        }
        contentItem: Caption {
            id: label
            text: opt.text; horizontalAlignment: Text.AlignHCenter; font.weight: 550
            color: opt.chosen && !opt.hovered && !opt.visualFocus && !opt.down ? panel.host.sheet : panel.host.ink
        }
    }
    component Pill: AbstractButton {
        id: pill
        required property bool value
        width: 40; height: 36
        opacity: enabled ? 1 : 0.45
        Accessible.role: Accessible.Switch
        Accessible.checked: value
        contentItem: Item {
            Rectangle {
                anchors.centerIn: parent; width: 32; height: 16; radius: 8
                color: pill.value ? "#13ac46" : "#999e9c"
                border.width: pill.visualFocus ? 1 : 0; border.color: panel.host.ink
                Rectangle {
                    x: pill.value ? 18 : 2; y: 2; width: 12; height: 12; radius: 6; color: "white"
                    Behavior on x { NumberAnimation { duration: panel.host.duration * 0.6 } }
                }
            }
        }
    }
    readonly property bool portraitCard: section === "user" && !compact
    Sample {
        visible: panel.portraitCard
        x: 16; y: 16; width: 128; height: 128
        artwork: visible ? panel.desktop.portrait : ""
        SettingsGlyph {
            visible: !panel.desktop.portrait.toString()
            anchors.centerIn: parent; width: 42; height: 42
            ink: panel.host.mid; section: "user"; portrait: ""
        }
    }
    Column {
        visible: panel.portraitCard; x: 160; y: 36; spacing: 8; width: panel.width-176
        Caption { text: "Profile" }
        Caption { width: parent.width; font.pixelSize: 16; color: panel.host.ink; text: panel.host.user }
        Caption { text: "Home"; color: panel.host.soft }
    }
    AbstractButton {
        id: header
        width: parent.width - (panel.switched ? 60 : 0); height: panel.portraitCard ? 160 : 48
        text: panel.name
        Accessible.description: panel.compact ? "Expand or collapse" : "Drag section"
        // Native drag completion may also deliver the button release.
        property bool dragged: false
        onClicked: if (!dragged && (panel.compact || panel.section === "saver")) panel.host.toggle(panel.section,panel)
        background: Rectangle {
            radius: 10; color: header.hovered || header.visualFocus ? panel.host.hover : "transparent"
        }
        contentItem: Item {
            visible: !panel.portraitCard
            SettingsGlyph {
                x: 16; y: 15; width: 18; height: 18
                section: panel.section; ink: panel.host.ink; portrait: panel.desktop.portrait
            }
            Caption {
                x: panel.compact ? 56 : 48; height: 48; width: 128
                text: panel.name; font.pixelSize: 14; font.weight: 600; font.variableAxes: ({"wght":600}); color: panel.host.ink
            }
            Caption {
                visible: !panel.expanded
                x: 167; width: parent.width-214; height: 48
                horizontalAlignment: Text.AlignRight; color: panel.host.soft; text: panel.summary
            }
            Item {
                visible: panel.compact && !panel.switched
                x: parent.width-26; y: 21; width: 12; height: 6; rotation: panel.opened ? 0 : -90
                Repeater {
                    model: 2
                    Rectangle {
                        required property int index
                        x: index*5; y: 2; width: 8; height: 1.6; radius: 1; color: panel.host.mid; rotation: index ? -45 : 45
                    }
                }
            }
        }
        DragHandler {
            id: lift
            target: null
            grabPermissions: PointerHandler.CanTakeOverFromAnything
            onActiveChanged: if (active) {
                header.dragged = true;
                header.down = false;
                panel.host.dragKey = panel.section;
                panel.desktop.overviewDrag = panel.host.overview ? panel.section : "";
                header.Drag.active = true;
            }
        }
        Drag.dragType: Drag.Automatic
        Drag.supportedActions: panel.host.overview ? Qt.MoveAction : Qt.CopyAction
        Drag.proposedAction: panel.host.overview ? Qt.MoveAction : Qt.CopyAction
        Drag.mimeData: panel.host.overview ? ({"application/x-spaces-overview":panel.section})
                                           : ({"application/x-spaces-section":panel.section})
        Drag.hotSpot: Qt.point(26,24)
        Drag.onDragFinished: {
            panel.desktop.overviewDrag = panel.host.dragKey = "";
        }
        property var dragImage
        onPressed: {
            dragged = false;
            grabToImage(result => { dragImage = result; header.Drag.imageSource = result.url; });
        }
        Keys.onDeletePressed: if (panel.host.overview) panel.host.place(panel.section,false)
        Keys.onPressed: event => {
            if (event.key === Qt.Key_O && (event.modifiers & Qt.ShiftModifier) && !panel.host.overview) {
                event.accepted = true;
                panel.host.place(panel.section,true);
            }
        }
    }
    Pill {
        x: parent.width-52; y: 6; visible: panel.switched; value: panel.on
        Accessible.name: panel.name
        enabled: panel.section === "saver" ? panel.saver.available && !panel.saver.running :
            panel.section === "wifi" ? panel.hw.wifiAvailable : panel.section === "bt" ? panel.hw.bluetoothAvailable : panel.hw.volume >= 0
        onClicked: {
            if (panel.section === "saver") panel.saver.request(panel.on ? "off" : panel.host.previousArt);
            else if (panel.section === "wifi") panel.hw.wifiPower(!value);
            else if (panel.section === "bt") panel.hw.bluetoothPower(!value);
            else panel.hw.mute();
        }
    }
    Loader {
        id: details
        x: 16; y: 48; width: parent.width-32
        // Keep the contents in place while the clipping edge closes.
        active: !panel.portraitCard && (panel.expanded || panel.height > 48)
        enabled: panel.expanded
        sourceComponent: {
            switch (panel.section) {
            case "saver": case "lock": return idle;
            case "look": return themes;
            case "dock": case "clock": return choices;
            case "display": case "sound": return level;
            case "access": return accessibility;
            default: return info;
            }
        }
    }
    Component {
        id: themes
        Row {
            id: themeRow
            spacing: 12
            Repeater {
                model: ["Light", "Dark", "Auto"]
                AbstractButton {
                    id: theme
                    required property string modelData
                    required property int index
                    width: (themeRow.width-24)/3; height: 88
                    text: modelData
                    Accessible.checked: panel.host.appearance === modelData
                    contentItem: Item {
                        Sample {
                            width: parent.width; height: 56
                            artwork: panel.desktop.navigation.activeSpace.wallpaper
                            Rectangle { x: 10; y: 7; width: 48; height: 16; radius: 4; color: "#aeffffff" }
                            Rectangle {
                                x: 31; y: 22; width: parent.width; height: 50; radius: 6
                                color: theme.index === 1 ? "#292929" : "#f8f8f8"
                                Rectangle { visible: theme.index === 2; x: 30; height: parent.height; width: parent.width; color: "#292929" }
                                Row {
                                    x: 6; y: 5; spacing: 2
                                    Repeater { model: 3; Rectangle { width: 4; height: 4; radius: 2; color: "#999999" } }
                                }
                            }
                        }
                        Rectangle {
                            width: parent.width; height: 56; radius: 8; color: "transparent"
                            border.width: panel.host.appearance === theme.text ? 2 : theme.hovered || theme.visualFocus ? 1 : 0
                            border.color: panel.host.ink
                        }
                        Caption { y: 60; width: parent.width; height: 24; horizontalAlignment: Text.AlignHCenter; text: theme.text; color: panel.host.ink }
                    }
                    onClicked: {
                        panel.host.appearance = text;
                        panel.host.save("appearance",text);
                    }
                }
            }
        }
    }
    Component {
        id: choices
        Row {
            id: choicesRow
            spacing: 8
            property var values: panel.section === "clock" ? [12,24] : [56,64,72,80]
            Repeater {
                model: choicesRow.values
                Choice {
                    required property var modelData
                    text: modelData + (panel.section === "clock" ? " hour" : panel.section === "dock" ? " px" : "")
                    width: (choicesRow.width+8)/choicesRow.values.length-8
                    chosen: panel.summary === text
                    onClicked: {
                        if (panel.section === "clock") {
                            panel.desktop.arlo.send("preference", {name:"clock",value:modelData});
                        } else panel.desktop.setProfile(modelData);
                    }
                }
            }
        }
    }
    Component {
        id: accessibility
        Item {
            implicitHeight: 40
            Caption { text: "Reduce motion"; height: 36 }
            Pill {
                anchors.right: parent.right; value: panel.desktop.reducedMotion
                enabled: !panel.desktop.motionOverride && panel.desktop.arlo.online
                Accessible.name: "Reduce motion"
                onClicked: panel.desktop.arlo.send("preference", {name:"motion",value:!value})
            }
        }
    }
    Component {
        id: level
        Column {
            property bool audio: panel.section === "sound"
            Caption { text: (parent.audio ? "Volume" : "Brightness") + "    " + (panel.summary || "Unavailable"); height: 28 }
            Slider {
                width: parent.width; from: parent.audio ? 0 : 1; to: 100; stepSize: 1
                enabled: !!panel.summary
                value: parent.audio ? panel.hw.volume : panel.hw.brightness
                Accessible.name: parent.audio ? "Volume" : "Brightness"
                onMoved: parent.audio ? panel.hw.setVolume(value) : panel.hw.setBrightness(value)
            }
        }
    }
    Component {
        id: info
        Column {
            spacing: 8
            Caption {
                width: parent.width; height: 30; font.pixelSize: 15; color: panel.host.ink
                text: {
                    switch (panel.section) {
                    case "pad": return "Tap to click";
                    case "about": return "Spaces OS";
                    case "power": return panel.summary ? panel.summary + (panel.desktop.charging ? "   Charging" : "") : "Battery unavailable";
                    case "wifi": return panel.summary;
                    case "bt": return panel.summary;
                    default: return panel.summary;
                    }
                }
            }
            Choice {
                visible: panel.section === "pad"; text: "Trackpad preferences…"
                onClicked: if (panel.host.available) Quickshell.execDetached(["spaces-trackpad","choose"])
            }
        }
    }
    component Delay: Item {
        id: delay
        required property int slot
        required property string label
        property bool shortForm: false
        width: parent.width; height: 32
        Caption { text: delay.label; width: parent.width-(delay.shortForm ? 86 : 102); height: 32 }
        ComboBox {
            id: minutes
            anchors.right: parent.right; width: delay.shortForm ? 84 : 98; height: 32
            enabled: !panel.saver.running && panel.saver.available
            Accessible.name: delay.label
            model: panel.saver.options.filter(m => delay.slot === 0 ? m < panel.saver.minutes[1]
                : delay.slot === 1 ? m > panel.saver.minutes[0] : true)
            currentIndex: model.indexOf(panel.saver.minutes[delay.slot])
            textRole: ""
            font.family: panel.host.family; font.pixelSize: 13
            displayText: panel.saver.minutes[delay.slot] + " min"
            palette.button: panel.host.ctrl; palette.buttonText: panel.host.ink
            palette.base: panel.host.sheet; palette.text: panel.host.ink
            onActivated: i => panel.saver.timing(delay.slot, model[i])
        }
    }
    Component {
        id: idle
        Column {
            id: idleBody
            spacing: 6
            readonly property bool art: panel.section === "saver"
            readonly property bool more: !art || panel.compact || panel.opened
            Row {
                visible: idleBody.art; width: parent.width; spacing: 16
                Sample {
                    width: 128; height: 72
                    artwork: visible ? "assets/screensaver/" + (panel.on ? panel.saver.current : panel.host.previousArt) + ".png" : ""
                    opacity: panel.on ? 1 : 0.5
                    AbstractButton {
                        id: sampleButton
                        anchors.fill: parent; enabled: panel.on && !panel.saver.running
                        Accessible.name: "Preview screensaver"
                        onClicked: panel.saver.request("preview")
                        background: Rectangle { color: sampleButton.hovered || sampleButton.visualFocus ? "#60000000" : "#18000000" }
                        contentItem: Caption {
                            text: sampleButton.hovered || sampleButton.visualFocus ? "Preview" : panel.summary
                            color: "white"; style: Text.Raised; styleColor: "#60000000"
                            horizontalAlignment: Text.AlignHCenter
                        }
                    }
                }
                Column {
                    width: parent.width-144; spacing: 8
                    Delay { enabled: panel.on; shortForm: true; slot: 0; label: "Start in" }
                    Delay { shortForm: true; slot: 1; label: "Lock in" }
                }
            }
            Delay { visible: !idleBody.art; slot: 1; label: "Require password" }
            Row {
                visible: !panel.saver.confirmed && !panel.saver.checking
                width: parent.width; spacing: 8
                Caption {
                    width: parent.width - retry.width - 8; height: 42
                    wrapMode: Text.WordWrap; color: panel.host.ink
                    objectName: "timingWarning"
                    text: Index.timerWarning(panel.saver.minutes, panel.saver.activeMinutes)
                }
                Choice {
                    id: retry
                    objectName: "retryTiming"
                    text: qsTr("Retry")
                    enabled: !panel.saver.running
                    onClicked: panel.saver.retryTiming()
                }
            }
            Choice {
                visible: idleBody.art && !panel.compact
                width: parent.width; text: "Hot Corners and display sleep  " + (panel.opened ? "−" : "+")
                onClicked: panel.host.toggle(panel.section,panel)
            }
            Row {
                visible: idleBody.more && idleBody.art; spacing: 6
                Repeater {
                    model: 3
                    Choice {
                        required property int index
                        text: panel.saver.names[index+1]
                        chosen: panel.host.previousArt === panel.saver.choices[index+1]
                        enabled: panel.on && !panel.saver.running
                        objectName: "artwork-" + panel.saver.choices[index+1]
                        onClicked: if (panel.on) panel.saver.request(panel.saver.choices[index+1])
                    }
                }
                Choice { objectName: "studyPreview"; text: "Preview"; enabled: panel.on && !panel.saver.running; onClicked: panel.saver.request("preview") }
            }
            Delay { visible: idleBody.more; slot: 2; label: "Display off after lock" }
            Caption { visible: idleBody.more && idleBody.art; text: panel.on ? "Hot Corners" : "Turn on Screensaver to use Hot Corners"; height: 24 }
            Grid {
                visible: idleBody.more && idleBody.art
                columns: 2; spacing: 6
                Repeater {
                    model: ["↖   Top left","Top right   ↗","↙   Bottom left","Bottom right   ↘"]
                    Choice {
                        required property int index
                        required property string modelData
                        width: (idleBody.width-6)/2; text: modelData
                        enabled: panel.on && !panel.saver.running
                        chosen: !!(panel.saver.corners & (1 << index))
                        onClicked: panel.saver.corner(index)
                    }
                }
            }
            Caption { visible: panel.saver.failed; text: "Couldn’t update. Check the current settings."; color: panel.host.ink }
        }
    }
}
