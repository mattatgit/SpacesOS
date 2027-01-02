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
    // A previous worker's snapshot can still be cached when we reopen.
    // Never infer a switch position from missing or unconfirmed readings.
    readonly property bool known: {
        switch (section) {
        case "wifi": return hw.state("wifi") === "ready" && hw.wifiAvailable;
        case "bt": return hw.state("bluetooth") === "ready" && hw.bluetoothAvailable;
        case "sound": return hw.state("audio") === "ready" && hw.volume >= 0;
        case "saver": return saver.options.length > 0;
        case "pad": return !!host.clickMode;
        case "access": return !!desktop.motionOverride || desktop.arlo.online;
        default: return true;
        }
    }
    readonly property var connections: section === "bt" && known ? hw.devices.filter(d => d.active) : []
    readonly property string batteryState: desktop.fullyCharged ? "Fully charged" : desktop.charging ? "Charging" : "On battery"
    readonly property string summary: {
        switch (section) {
        case "user": return host.user;
        case "look": return host.appearance;
        case "access": return desktop.reducedMotion ? "Reduced motion" : "Default";
        case "clock": return desktop.arlo.clockFormat + " hour";
        case "dock": return desktop.profile + "px";
        case "saver": return saver.names[saver.choices.indexOf(saver.current)];
        case "lock": return saver.activeMinutes?.[1] === saver.minutes[1] ? Index.minutes(saver.minutes[1])
            : saver.checking ? "Checking…" : "Unconfirmed";
        case "display": return host.displayScale > 0 ? Math.round(host.displayScale * 100) + "%" : "Unavailable";
        case "pad": return host.clickMode === "tapping" ? "Tap to click" : host.clickMode === "physical" ? "Physical clicks" : "Unavailable";
        case "wifi": return hw.caption("wifi", known ? hw.wifiSummary : "");
        case "bt": return hw.caption("bluetooth", !known ? "" : !hw.bluetooth ? "Off"
            : connections.length + (connections.length === 1 ? " device connected" : " devices connected"));
        case "sound": return !known ? hw.caption("audio", "") : hw.muted ? "Muted" : hw.volume + "%";
        case "power": return desktop.charge < 0 ? "Unavailable" : Math.round(desktop.charge) + "% · " + batteryState;
        default: return "";
        }
    }
    width: host.columnWidth
    implicitHeight: expanded ? Math.max(compact ? 0 : 160, details.y + details.height + 16) : 48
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
        property int weight: 500
        font.weight: weight; font.variableAxes: ({"wght": weight})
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
            text: opt.text; horizontalAlignment: Text.AlignHCenter; weight: 550
            color: opt.chosen && !opt.hovered && !opt.visualFocus && !opt.down ? panel.host.sheet : panel.host.ink
        }
    }
    component Pill: AbstractButton {
        id: pill
        required property bool value
        width: 40; height: 36
        // Only a confirmed response to this control may move its thumb.
        // Initial reads, external changes and background checks snap in place.
        signal requested()
        Timer { id: intent; interval: 1500 }
        Connections {
            target: panel.hw
            enabled: intent.running && ["wifi","bt","sound"].includes(panel.section)
            function onActionRejected() { intent.stop(); }
        }
        onClicked: { intent.restart(); requested(); }
        Accessible.ignored: !panel.known
        Accessible.role: Accessible.Switch
        Accessible.checked: value
        contentItem: Item {
            Rectangle {
                anchors.centerIn: parent; width: 32; height: 16; radius: 8
                visible: panel.known
                onVisibleChanged: if (!visible) intent.stop()
                color: pill.value ? "#13ac46" : "#999e9c"
                border.width: pill.visualFocus ? 1 : 0; border.color: panel.host.ink
                Rectangle {
                    objectName: "thumb-" + panel.section
                    x: pill.value ? 18 : 2; y: 2; width: 12; height: 12; radius: 6; color: "white"
                    Behavior on x {
                        enabled: intent.running && panel.known && pill.visible && panel.host.duration > 0
                        NumberAnimation { duration: panel.host.duration * 0.6; onStopped: intent.stop() }
                    }
                }
            }
        }
    }
    component Arrow: Item {
        property color ink: panel.host.soft
        width: 12; height: 12
        Repeater {
            model: 2
            Rectangle {
                required property int index
                x: index ? 5 : 1; y: 5; width: 6; height: 1.6; radius: 1
                color: parent.ink; rotation: index ? -45 : 45
            }
        }
    }
    readonly property bool portraitCard: section === "user" && !compact
    Component {
        id: profile
        Item {
            implicitHeight: 128
            Sample {
                width: 128; height: 128; artwork: panel.desktop.portrait
                SettingsGlyph {
                    visible: !panel.desktop.portrait.toString()
                    anchors.centerIn: parent; width: 42; height: 42
                    ink: panel.host.mid; section: "user"; portrait: ""
                }
            }
            Column {
                x: 144; width: parent.width-x; spacing: 16
                Repeater {
                    // The local session has no Spaces ID or account editor.
                    model: ["Username", "Session"]
                    Column {
                        required property int index
                        required property string modelData
                        width: parent.width; spacing: 4
                        Caption { height: 12; font.pixelSize: 10; text: parent.modelData; color: panel.host.soft }
                        Rectangle {
                            width: parent.width; height: 40; radius: 8; color: panel.host.chip
                            Caption {
                                anchors.fill: parent; leftPadding: 16; rightPadding: 8; color: panel.host.ink
                                text: parent.parent.index ? "Home · KWin" : panel.host.user
                            }
                        }
                    }
                }
            }
        }
    }
    AbstractButton {
        id: header
        width: parent.width - (panel.switched ? 60 : 0); height: panel.portraitCard ? 160 : 48
        text: panel.name
        Accessible.description: panel.compact ? "Expand or collapse" : "Drag section"
        // Native drag completion may also deliver the button release.
        property bool dragged: false
        onClicked: {
            if (dragged) return;
            if (panel.compact || panel.section === "saver") panel.host.toggle(panel.section,panel);
            else if (panel.section === "wifi" || panel.section === "bt") panel.host.devices(panel.section);
        }
        z: 1
        background: Item {}
        contentItem: Item {
            readonly property bool hint: header.hovered || header.visualFocus
            SettingsGlyph {
                visible: !panel.portraitCard
                x: 15; y: 15; width: 18; height: 18
                section: panel.section; ink: panel.host.ink; portrait: panel.desktop.portrait
            }
            Caption {
                id: title
                visible: !panel.portraitCard
                x: panel.compact ? 56 : 40; height: 48
                text: panel.name; font.pixelSize: 14; weight: 600
                color: parent.hint ? panel.host.mid : panel.host.ink
                font.underline: header.visualFocus
            }
            Caption {
                visible: !panel.expanded
                x: title.x + title.width + 10; width: Math.max(0,parent.width-x-48); height: 48
                horizontalAlignment: Text.AlignRight; color: panel.host.dark ? panel.host.soft : "#929992"
                text: panel.summary
            }
            Arrow {
                visible: panel.compact ? !panel.switched : ["saver","wifi","bt"].includes(panel.section)
                x: panel.compact ? parent.width-26 : title.x + title.width + 8
                y: 18; rotation: panel.compact && !panel.opened ? -90 : 0
                ink: parent.hint || panel.compact && panel.host.dark ? panel.host.ink : panel.host.soft
                Behavior on rotation { NumberAnimation { duration: panel.host.duration } }
            }
            Grid {
                visible: panel.portraitCard && parent.hint
                x: 4; y: 74; columns: 2; spacing: 2
                Repeater {
                    model: 6
                    Rectangle { width: 2; height: 2; radius: 1; color: panel.host.mid }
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
        objectName: "slot-" + panel.section
        x: parent.width-52; y: 6; visible: panel.switched; value: panel.on
        Accessible.name: panel.name
        enabled: panel.known && (panel.section !== "saver" || (panel.saver.available && !panel.saver.running))
        onRequested: {
            if (panel.section === "saver") panel.saver.request(panel.on ? "off" : panel.host.previousArt);
            else if (panel.section === "wifi") panel.hw.wifiPower(!value);
            else if (panel.section === "bt") panel.hw.bluetoothPower(!value);
            else panel.hw.mute();
        }
    }
    Loader {
        id: details
        x: 16; y: panel.portraitCard ? 16 : 48; width: parent.width-32
        // Keep the contents in place while the clipping edge closes.
        active: panel.expanded || panel.height > 48
        enabled: panel.expanded
        sourceComponent: {
            switch (panel.section) {
            case "saver": case "lock": return idle;
            case "look": return themes;
            case "dock": case "clock": return choices;
            case "display": case "sound": return level;
            case "access": return accessibility;
            case "user": return profile;
            case "bt": case "wifi": return wireless;
            case "power": return battery;
            case "pad": return trackpad;
            default: return about;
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
                            x: -2; y: -2; width: parent.width+4; height: 60; radius: 10; color: "transparent"
                            border.width: panel.host.appearance === theme.text || theme.hovered || theme.visualFocus ? 1 : 0
                            border.color: theme.visualFocus ? panel.host.ink : panel.host.soft
                        }
                        Caption { y: 60; width: parent.width; height: 24; horizontalAlignment: Text.AlignHCenter; text: theme.text; color: panel.host.appearance === theme.text ? panel.host.ink : panel.host.soft }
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
        Item {
            id: options
            readonly property bool clock: panel.section === "clock"
            implicitHeight: 96
            SystemClock { id: local; enabled: options.clock && panel.host.visible; precision: SystemClock.Seconds }
            AnalogueDial {
                visible: options.clock; width: 96; height: 96
                time: local.date; family: panel.host.family; ink: panel.host.ink
            }
            Caption {
                x: 112; height: 40; font.pixelSize: 16; weight: 600; color: panel.host.ink
                visible: options.clock
                text: Qt.formatTime(local.date, panel.desktop.arlo.clockFormat === 24 ? "HH:mm" : "h:mm ap")
            }
            Rectangle {
                visible: !options.clock
                width: parent.width; height: 48; radius: 8; color: panel.host.chip
                Row {
                    id: pins
                    anchors.centerIn: parent; spacing: 5
                    Repeater {
                        model: options.clock ? [] : panel.desktop.applications.filter(a => !a.temporary).slice(0,8)
                        Image { required property var modelData; width: 32; height: 32; source: modelData.icon; mipmap: true; fillMode: Image.PreserveAspectFit }
                    }
                }
                Caption { anchors.centerIn: parent; visible: !pins.width; text: "No shortcuts" }
            }
            Caption { visible: !options.clock; y: 56; height: 40; text: "Size" }
            Rectangle {
                x: options.clock ? 112 : 52; y: options.clock ? 48 : 56
                width: parent.width-x; height: 40; radius: 8; color: panel.host.chip
                Row {
                    id: choicesRow
                    anchors.fill: parent; anchors.margins: 4; spacing: 4
                    property var values: options.clock ? [12,24] : [56,64,72,80]
                    Repeater {
                        model: choicesRow.values
                        AbstractButton {
                            id: valueButton
                            required property int modelData
                            text: modelData + (options.clock ? "-hour" : "")
                            width: (choicesRow.width+4)/choicesRow.values.length-4; height: 32
                            readonly property bool chosen: (options.clock ? panel.desktop.arlo.clockFormat : panel.desktop.profile) === modelData
                            Accessible.checked: chosen
                            background: Rectangle {
                                radius: 6; color: valueButton.chosen ? panel.host.sheet : "transparent"
                                border.width: valueButton.visualFocus ? 1 : 0; border.color: panel.host.mid
                            }
                            contentItem: Caption {
                                text: valueButton.text; horizontalAlignment: Text.AlignHCenter
                                color: valueButton.chosen || valueButton.hovered ? panel.host.ink : panel.host.soft
                            }
                            onClicked: {
                                if (options.clock) panel.desktop.arlo.send("preference", {name:"clock",value:modelData});
                                else panel.desktop.setProfile(modelData);
                            }
                        }
                    }
                }
            }
        }
    }
    Component {
        id: accessibility
        Item {
            implicitHeight: 84
            Caption { text: "Reduce motion"; color: panel.host.ink; height: 36 }
            Caption { y: 52; text: "Limits motion in Spaces and Settings."; height: 20 }
            Pill {
                anchors.right: parent.right; value: panel.desktop.reducedMotion
                enabled: !panel.desktop.motionOverride && panel.desktop.arlo.online
                Accessible.name: "Reduce motion"
                onRequested: panel.desktop.arlo.send("preference", {name:"motion",value:!value})
            }
        }
    }
    Component {
        id: level
        Item {
            id: levels
            implicitHeight: panel.compact && !audio ? 123 : 96
            Caption { visible: !levels.audio && panel.compact; y: 102; height: 24; text: "Display scale · " + panel.summary }
            readonly property bool audio: panel.section === "sound"
            readonly property string channel: audio ? "audio" : "display"
            readonly property int reading: audio ? panel.hw.volume : panel.hw.brightness
            readonly property bool ready: panel.hw.state(channel) === "ready" && reading >= 0
            Rectangle {
                width: parent.width; height: levels.audio ? 56 : 48; radius: 8; color: panel.host.chip
                Rectangle {
                    visible: !levels.audio
                    x: 9; y: 10; width: 32; height: 23; radius: 3; color: panel.host.ink
                    Image {
                        anchors.fill: parent; anchors.margins: 2
                        source: panel.desktop.navigation.activeSpace.wallpaper
                        sourceSize.width: 80; mipmap: true; fillMode: Image.PreserveAspectCrop
                    }
                    Rectangle { y: 26; width: 32; height: 2; radius: 1; color: panel.host.ink }
                }
                Badge {
                    visible: !levels.audio; x: 56; width: parent.width - 64
                    title: /^(eDP|LVDS|DSI)/i.test(panel.desktop.approvedScreen?.name ?? "") ? "Built-in display"
                        : panel.desktop.approvedScreen?.name || "Display"
                    detail: panel.host.displaySize ? panel.host.displaySize + (panel.compact ? "" : " · " + panel.summary) : "Unavailable"
                }
                Disc { visible: levels.audio; section: "sound"; deviceIcon: "audio-speakers"; powered: levels.ready }
                Selector {
                    visible: levels.audio; x: 38; width: parent.width-x; anchors.verticalCenter: parent.verticalCenter
                    objectName: "audioOutput"
                    model: levels.ready ? panel.hw.outputs : []; textRole: "name"
                    enabled: levels.ready && count > 0
                    currentIndex: levels.ready ? panel.hw.outputs.findIndex(o => o.active) : -1
                    displayText: levels.ready ? currentText || "Output unavailable" : panel.hw.caption("audio","")
                    Accessible.name: "Sound output"
                    onActivated: i => panel.hw.output(model[i].id)
                }
            }
            AbstractButton {
                x: -6; y: 68; width: 24; height: 32
                enabled: levels.audio && levels.ready; focusPolicy: levels.audio ? Qt.StrongFocus : Qt.NoFocus
                Accessible.ignored: levels.audio && !levels.ready
                Accessible.name: levels.audio ? panel.hw.muted ? "Unmute" : "Mute" : "Brightness"
                onClicked: panel.hw.mute()
                background: Rectangle { radius: 6; color: parent.visualFocus ? panel.host.hover : "transparent" }
                contentItem: Item {
                    SettingsGlyph {
                        anchors.centerIn: parent; width: 14; height: 14
                        objectName: "levelGlyph-" + levels.channel
                        visible: !levels.audio || levels.ready
                        section: levels.audio ? (panel.hw.muted ? "muted" : "sound") : "brightness"
                        ink: levels.ready ? panel.host.ink : panel.host.soft; portrait: ""
                    }
                }
            }
            Slider {
                id: slider
                objectName: levels.audio ? "volume" : "brightness"
                x: 19; y: 68; height: 32; width: percent.x - x - 7; padding: 0
                from: levels.audio ? 0 : 1; to: 100; stepSize: 1
                enabled: levels.ready
                Accessible.name: levels.audio ? "Volume" : "Brightness"
                property string targetId: ""
                property int pending: -1
                property int sequence: 0
                readonly property int received: panel.hw.readings[levels.channel+"Sequence"] ?? 0
                onReceivedChanged: if (received >= sequence && !pressed && !commit.running) pending = -1
                onEnabledChanged: if (!enabled) pending = -1
                value: pending >= 0 ? pending : Math.max(from,levels.reading)
                function flush() {
                    commit.stop();
                    if (!enabled || pending < 0) return;
                    if (levels.audio) {
                        if (targetId !== panel.hw.outputId) { pending = -1; return; }
                        panel.hw.setVolume(pending);
                        sequence = panel.hw.lastAudio;
                    } else {
                        panel.hw.setBrightness(pending);
                        sequence = panel.hw.lastDisplay;
                    }
                }
                Timer { id: commit; interval: levels.audio ? 45 : 85; onTriggered: slider.flush() }
                onMoved: {
                    pending = Math.round(value);
                    if (!commit.running) commit.start();
                }
                onPressedChanged: {
                    if (pressed) targetId = panel.hw.outputId;
                    else flush();
                }
                background: Rectangle {
                    y: 12; height: 8; width: slider.width; radius: 4; color: panel.host.ctrl
                    Rectangle {
                        width: slider.enabled ? thumb.x + thumb.width / 2 : 0
                        height: 8; radius: 4; color: panel.host.ink
                    }
                }
                handle: Rectangle {
                    id: thumb
                    visible: slider.enabled
                    x: (slider.width-width)*slider.visualPosition; y: 5
                    width: 22; height: 22; radius: 11
                    color: slider.visualFocus ? panel.host.mid : "#14000000"
                    Rectangle { anchors.centerIn: parent; width: 18; height: 18; radius: 9; color: "white" }
                    Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: "#17b239" }
                }
            }
            Caption {
                id: percent
                objectName: "percent-" + levels.channel
                anchors.right: parent.right; y: 72; height: 24; width: levels.ready ? 32 : 114
                color: panel.host.soft; font.pixelSize: 12; horizontalAlignment: Text.AlignRight
                text: levels.ready ? Math.round(slider.value) + "%" : panel.hw.caption(levels.channel,"")
            }
        }
    }
    component Badge: Column {
        required property string title
        required property string detail
        anchors.verticalCenter: parent.verticalCenter; spacing: 1
        Caption { width: parent.width; height: 16; text: parent.title; weight: 600; color: panel.host.ink }
        Caption { width: parent.width; height: 13; text: parent.detail; font.pixelSize: 10; color: panel.host.soft }
    }
    component Disc: Rectangle {
        required property string section
        property bool powered: true
        property string deviceIcon: ""
        x: 8; width: 24; height: 24; radius: 12; anchors.verticalCenter: parent.verticalCenter
        color: powered ? "#36acee" : panel.host.soft
        Image {
            id: hardwareIcon
            anchors.centerIn: parent; width: 15; height: 15
            source: ["input-keyboard","input-mouse","audio-headphones","audio-headset","audio-speakers"].includes(parent.deviceIcon)
                ? "file://" + Quickshell.env("SPACES_CURSOR_PATH") + "/Adwaita/symbolic/devices/" + parent.deviceIcon + "-symbolic.svg" : ""
            sourceSize: Qt.size(30,30)
            layer.enabled: status === Image.Ready
            layer.effect: MultiEffect { brightness: 1 }
        }
        SettingsGlyph {
            visible: hardwareIcon.status !== Image.Ready
            anchors.centerIn: parent; width: 16; height: 16; section: parent.section
            ink: section === "plug" ? "#151515" : "white"; portrait: ""
        }
    }
    component Charge: Rectangle {
        required property int percent
        anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
        visible: percent >= 0
        width: 35; height: 22; color: "#e9e9e9"; radius: 4
        Rectangle { x: -3; y: 7; width: 2; height: 8; radius: 1; color: parent.color }
        Rectangle {
            anchors.right: parent.right; height: parent.height; radius: 3
            width: parent.width * Math.min(100, Math.max(0,parent.percent))/100; color: "#17b239"
        }
        Caption { anchors.centerIn: parent; color: "#111111"; weight: 600; font.pixelSize: 10; text: parent.percent + "%" }
    }
    Component {
        id: wireless
        Column {
            id: devices
            readonly property bool wifi: panel.section === "wifi"
            readonly property bool ready: panel.known
            spacing: 16
            Repeater {
                model: devices.wifi ? [devices.ready ? panel.hw.connected : null] : panel.connections.length ? (panel.compact ? panel.connections : panel.connections.slice(0,2)) : [null]
                Rectangle {
                    id: device
                    required property var modelData
                    required property int index
                    readonly property bool rest: !panel.compact && index === 1 && panel.connections.length > 2
                    width: devices.width; height: 40; radius: 8; color: panel.host.chip
                    Disc {
                        section: panel.section; powered: devices.ready && panel.on
                        deviceIcon: device.rest ? "" : device.modelData?.icon ?? ""
                    }
                    Badge {
                        x: 48; width: parent.width - x - (disconnect.visible ? 108 : 60)
                        title: device.rest ? panel.connections.length-1 + " more devices" : device.modelData?.name
                            || (!devices.ready ? panel.summary : !panel.on ? panel.name + " is off"
                                : devices.wifi ? "Choose a network" : "No devices connected")
                        detail: !devices.ready ? panel.name : !panel.on ? "Turn on to connect" : device.rest ? "Manage Bluetooth"
                            : device.modelData ? "Connected" : devices.wifi ? "Not connected" : "Choose a device"
                    }
                    Charge { percent: device.rest || disconnect.visible ? -1 : device.modelData?.battery ?? -1 }
                    SettingsGlyph {
                        visible: devices.wifi && !!device.modelData?.secured
                        x: parent.width-30; y: 12; width: 16; height: 16; portrait: ""; ink: panel.host.ink; section: "lock"
                    }
                    AbstractButton {
                        visible: device.rest
                        anchors.fill: parent
                        Accessible.name: "Manage Bluetooth devices"
                        onClicked: panel.host.devices("bt")
                        background: Rectangle { radius: 8; color: parent.hovered || parent.visualFocus ? panel.host.hover : "transparent" }
                    }
                    HoverHandler { id: hovering }
                    Choice {
                        id: disconnect
                        anchors.right: parent.right; anchors.rightMargin: 6; y: 5; height: 30
                        text: "Disconnect"
                        visible: !devices.wifi && !device.rest && !!device.modelData && devices.ready && hovering.hovered
                        onClicked: panel.hw.device(device.modelData.id)
                    }
                }
            }
            AbstractButton {
                id: manage
                width: parent.width; height: 40
                visible: devices.wifi || panel.compact || panel.opened
                enabled: devices.ready && panel.on
                text: devices.wifi ? "Other networks" : "Manage devices"
                onClicked: panel.host.devices(panel.section)
                background: Rectangle { radius: 8; color: manage.hovered || manage.visualFocus ? panel.host.hover : panel.host.chip }
                contentItem: Caption {
                    leftPadding: 8; text: manage.text; color: manage.enabled ? panel.host.mid : panel.host.soft
                    Arrow { anchors.right: parent.right; anchors.rightMargin: 14; y: 14; rotation: -90 }
                }
            }
        }
    }
    Component {
        id: battery
        Rectangle {
            implicitHeight: 56; color: panel.host.chip; radius: 8
            Disc {
                section: panel.desktop.charging ? "plug" : "power"
                radius: 5; color: panel.desktop.charging ? "#cdd1cd" : panel.host.soft
            }
            Badge {
                x: 48; width: parent.width - 110
                title: panel.desktop.charge < 0 ? "Battery" : panel.desktop.charging ? "Connected to power" : panel.batteryState
                detail: panel.desktop.charge < 0 ? "Unavailable" : panel.desktop.charging ? panel.batteryState : "Battery level " + Math.round(panel.desktop.charge) + "%"
            }
            Charge { percent: Math.round(panel.desktop.charge) }
        }
    }
    Component {
        id: trackpad
        Column {
            spacing: 8
            bottomPadding: 14
            Item {
                height: 36; width: parent.width
                Caption { text: "Tap to click and drag"; color: panel.host.ink; height: 36 }
                Pill {
                    objectName: "tapping"
                    anchors.right: parent.right; value: panel.host.clickMode === "tapping"
                    enabled: !!panel.host.clickMode && !panel.host.updatingTrackpad
                    Accessible.name: "Tap to click and drag"
                    onRequested: panel.host.trackpad(value ? "physical" : "tapping")
                }
            }
            Caption { text: panel.host.clickMode ? "Applies at your next Spaces sign-in." : "Trackpad setting unavailable." }
        }
    }
    Component {
        id: about
        Rectangle {
            implicitHeight: 56; radius: 8; color: panel.host.chip
            Disc { section: "about"; color: "#171717" }
            Badge { x: 48; width: parent.width - 64; title: "Spaces OS"; detail: "Home · KWin" }
        }
    }
    component Selector: ComboBox {
        id: selector
        height: 32
        opacity: enabled ? 1 : 0.6
        font.family: panel.host.family; font.pixelSize: 13
        palette.button: panel.host.chip; palette.buttonText: panel.host.ink
        palette.base: panel.host.sheet; palette.text: panel.host.ink
        palette.window: panel.host.sheet; palette.windowText: panel.host.ink
        background: Rectangle {
            radius: 8; color: selector.hovered ? panel.host.ctrl : panel.host.chip
            border.width: selector.visualFocus ? 1 : 0; border.color: panel.host.mid
        }
        indicator: Arrow { x: selector.width-26; y: 10 }
        contentItem: Caption { text: selector.displayText; color: panel.host.ink; leftPadding: 6; rightPadding: 4 }
    }
    component Delay: Item {
        id: delay
        required property int slot
        required property string label
        property bool shortForm: false
        width: parent.width; height: 32
        Caption { visible: !delay.shortForm; text: delay.label; width: parent.width-126; height: 32 }
        Selector {
            id: minutes
            objectName: "minutes-" + delay.slot
            anchors.right: parent.right; width: delay.shortForm ? parent.width : 122
            enabled: !panel.saver.running && panel.saver.available
            Accessible.name: delay.label
            readonly property var values: panel.saver.options.filter(m => delay.slot === 0 ? m < panel.saver.minutes[1]
                : delay.slot === 1 ? m > panel.saver.minutes[0] : true)
            model: values.map(m => (delay.shortForm ? delay.label + " " : "") + Index.minutes(m))
            currentIndex: values.indexOf(panel.saver.minutes[delay.slot])
            onActivated: i => panel.saver.timing(delay.slot, values[i])
        }
    }
    Component {
        id: idle
        Column {
            id: idleBody
            spacing: 8
            readonly property bool art: panel.section === "saver"
            readonly property bool more: !art || (panel.compact ? panel.host.saverDetails : panel.opened)
            Row {
                visible: idleBody.art; width: parent.width; spacing: 16
                Sample {
                    width: 128; height: 72
                    artwork: visible && panel.on ? "assets/screensaver/" + panel.saver.current + ".png" : ""
                    HoverHandler { id: sampleHover }

                    AbstractButton {
                        id: sampleButton
                        anchors.fill: parent; enabled: panel.on && !panel.saver.running
                        Accessible.name: "Preview screensaver"
                        onClicked: panel.saver.request("preview")
                        background: Rectangle { color: sampleButton.hovered || sampleButton.visualFocus ? "#60000000" : "transparent" }
                        contentItem: Caption {
                            text: !panel.on ? "Off" : sampleButton.visualFocus ? "Preview" : ""
                            color: panel.on ? "white" : panel.host.mid
                            horizontalAlignment: Text.AlignHCenter
                        }
                    }
                    Rectangle {
                        y: 48; width: 128; height: 24; color: panel.host.ctrl
                        visible: panel.on && sampleHover.hovered
                        Row {
                            x: 4; y: 4; spacing: 4
                            Repeater {
                                model: ["range","drift"]
                                AbstractButton {
                                    id: shortcut
                                    required property string modelData
                                    width: 58; height: 16; enabled: !panel.saver.running
                                    text: modelData === "range" ? "Range II" : "Drift"
                                    onClicked: panel.saver.request(modelData)
                                    background: Rectangle { radius: 4; color: panel.saver.current === shortcut.modelData ? panel.host.sheet : "transparent" }
                                    contentItem: Caption { text: shortcut.text; font.pixelSize: 10; horizontalAlignment: Text.AlignHCenter }
                                }
                            }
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
            Rectangle { visible: !idleBody.art; width: parent.width; height: 1; color: panel.host.hover }
            AbstractButton {
                id: reveal
                visible: idleBody.art && panel.compact
                objectName: "showCorners"
                height: 24; width: parent.width
                text: "Hot Corners and display sleep"
                Accessible.checked: panel.host.saverDetails
                onClicked: panel.host.saverDetails = !panel.host.saverDetails
                contentItem: Caption {
                    text: reveal.text; font.pixelSize: 12
                    color: reveal.hovered || reveal.visualFocus ? panel.host.ink : panel.host.mid
                    Arrow { x: parent.contentWidth+6; y: 6; rotation: idleBody.more ? 180 : 0 }
                }
            }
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
                        objectName: "corner-" + index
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
