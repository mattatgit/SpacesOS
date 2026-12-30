import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import Quickshell

Rectangle {
    id: panel
    required property DesktopState desktop
    readonly property string family: desktop.fontFamily
    readonly property bool motion: !desktop.reducedMotion
    property string page: ""
    readonly property bool wifi: page === "wifi"
    readonly property bool audio: page === "audio"
    readonly property bool powered: wifi ? service.wifi : audio || service.bluetooth
    readonly property bool available: wifi ? service.wifiAvailable : audio || service.bluetoothAvailable
    property var joining: null
    readonly property var prompt: joining || service.prompt
    readonly property var surface: desktop.materials?.paint("quick") ?? null
    width: 232; height: 264; radius: surface?.radius ?? 8
    color: surface ? "transparent" : "#faffffff"; clip: true
    DockSurface { anchors.fill: parent; visible: !!panel.surface; material: panel.surface }
    readonly property SystemControls service: desktop.controls
    readonly property string listing: service.state(page)
    readonly property bool cached: listing === "refresh"
    readonly property bool fresh: listing === "ready" || (audio && listing === "unavailable")
    Connections {
        target: panel.service
        function onCurrentChanged(): void { panel.refreshRadio() }
        function onBluetoothChanged(): void { panel.refreshRadio() }
        function onWifiChanged(): void { panel.refreshRadio() }
    }
    Shortcut { enabled: panel.desktop.quickOpen; sequence: "Escape"; onActivated: panel.desktop.quickOpen = false }
    Shortcut { sequence: "Alt+Left"; enabled: !!panel.page && !panel.prompt; onActivated: panel.navigate("") }
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
    NumberAnimation on opacity { from: 0; to: 1; duration: panel.motion && !panel.desktop.kwin ? 50 : 0 }
    property bool requested: false
    function refreshRadio(): void {
        if (requested || !fresh || !powered || audio || !page) return;
        requested = true;
        if (wifi) service.scan();
        else service.discover(true);
    }
    // Landing here from a conversation is read-only. Discovery and other
    // radio actions still require a direct interaction in this panel.
    property bool landed: false
    function openFromArlo(name: string): void {
        landed = true;
        requested = true;
        page = name === "quick" ? "" : name;
        forceActiveFocus(Qt.OtherFocusReason);
    }
    function navigate(name: string): void {
        if (!landed && page === "bluetooth") service.discover(false);
        landed = false;
        service.status = "";
        page = name;
        requested = false;
        refreshRadio();
        directory.positionViewAtBeginning();
    }
    function advanced(name: string): void {
        if (desktop.kwinLogin && name === "displays") { service.status = qsTr("Display settings are unavailable in this login"); return; }
        if (desktop.simulatedControls) { service.status = qsTr("Unavailable in simulation"); return; }
        if (desktop.controlsAvailable && ["wifi","bluetooth","audio","displays"].includes(name)) {
            desktop.quickOpen = false;
            Quickshell.execDetached(["spaces-control", name]);
        }
    }
    function wireless(signal: int): string {
        return "status/network-wireless-signal-" + (signal > 75 ? "excellent" : signal > 50 ? "good" : signal > 25 ? "ok" : signal > 0 ? "weak" : "none");
    }
    function deviceIcon(icon: string): string {
        if (["input-keyboard","input-mouse","audio-headphones","audio-headset"].includes(icon)) return "devices/" + icon;
        return icon.startsWith("audio") ? "devices/audio-speakers" : "devices/bluetooth";
    }
    component LabelText: Text {
        font.family: panel.family; font.pixelSize: 12; font.weight: Font.DemiBold
        color: "#171717"; elide: Text.ElideRight; textFormat: Text.PlainText; verticalAlignment: Text.AlignVCenter
    }
    component Glyph: Rectangle {
        id: glyph
        required property string icon
        property bool active: false
        width: 24; height: 24; radius: 12; color: active ? "#171717" : "#ebebeb"
        Image {
            anchors.centerIn: parent; width: 16; height: 16
            source: "file://" + Quickshell.env("SPACES_CURSOR_PATH") + "/Adwaita/symbolic/" + parent.icon + "-symbolic.svg"
            layer.enabled: true
            layer.effect: MultiEffect { colorization: 1; colorizationColor: "white"; brightness: glyph.active ? 1 : -1 }
        }
    }
    component Choice: ManagerButton {
        id: choice
        family: panel.family; pixels: 12; ink: "#171717"; height: 32
        background: Rectangle {
            radius: 8; color: choice.hovered || choice.visualFocus ? "#18000000" : choice.fill
            Behavior on color { ColorAnimation { duration: panel.motion ? 50 : 0 } }
        }
    }
    // The main controls have pale tiles. The detail page sits directly on
    // the selected Quick Settings material, including its dark variant.
    readonly property color pageInk: surface?.ink ?? "#171717"
    component PageChoice: Choice {
        ink: panel.pageInk
        background: Rectangle {
            radius: 8
            color: parent.hovered || parent.visualFocus ? Qt.alpha(panel.pageInk, 0.12) : "transparent"
            border.width: parent.visualFocus ? 1 : 0
            border.color: panel.pageInk
        }
    }
    component PageLabel: LabelText { color: panel.pageInk }
    component RadioRow: Choice {
        id: radio
        required property string title
        required property string detail
        required property string symbol
        required property bool active
        width: 216; height: 56; fill: "#f3f3f3"
        Accessible.name: title + " " + detail
        background: Rectangle {
            radius: 16; color: radio.hovered || radio.visualFocus ? "#ebebeb" : "#f3f3f3"
            Behavior on color { ColorAnimation { duration: panel.motion ? 50 : 0 } }
        }
        contentItem: Item {
            Glyph { y: (parent.height-height)/2; icon: radio.symbol; active: radio.active }
            Column {
                x: 32; anchors.verticalCenter: parent.verticalCenter; width: parent.width-x
                LabelText { width: parent.width; text: radio.title; height: 15 }
                LabelText { width: parent.width; text: radio.detail; color: "#757d78"; font.weight: Font.Medium; height: 15 }
            }
        }
        padding: 8
    }
    component Level: Rectangle {
        id: level
        required property bool sound
        readonly property string channel: sound ? "audio" : "display"
        readonly property int reading: sound ? (service.state(channel) === "loading" && panel.desktop.volume >= 0
            ? panel.desktop.volume : service.volume) : service.brightness
        readonly property bool warm: service.state(channel) === "refresh" && reading >= 0
        readonly property bool ready: service.state(channel) === "ready" && reading >= 0
        property real displayed: slider.visualPosition
        Behavior on displayed {
            enabled: panel.motion && !slider.pressed
            NumberAnimation { duration: 95; easing.type: Easing.OutCubic }
        }
        function flush() {
            update.stop();
            if (pending < 0 || !ready || !sameOutput) return;
            if (sound) service.setVolume(pending);
            else service.setBrightness(pending);
            sent = sound ? service.lastAudio : service.lastDisplay;
        }
        property int pending: -1
        property int sent: 0
        readonly property int received: service.readings[channel + "Sequence"] ?? 0
        onReceivedChanged: if (received >= sent && !slider.pressed && !update.running) pending = -1
        onReadyChanged: if (!ready) pending = -1
        property string dragTarget: ""
        readonly property bool sameOutput: !sound || !dragTarget || dragTarget === service.outputId
        onSameOutputChanged: if (!sameOutput) { update.stop(); pending = -1; }
        width: 216; height: 56; radius: 16; color: "#f3f3f3"
        Choice {
            x: 7; width: 66; height: 24
            text: level.sound ? qsTr("Sound") : qsTr("Display")
            Accessible.name: level.sound ? qsTr("Audio outputs") : qsTr("Display settings")
            onClicked: level.sound ? panel.navigate("audio") : panel.advanced("displays")
        }
        LabelText {
            x: 68; height: 24; color: "#777f79"; font.weight: Font.Medium
            width: 82
            text: service.caption(level.channel, level.reading < 0 ? "" : (level.pending >= 0 ? level.pending : level.reading) + "%")
        }
        Choice {
            visible: level.sound
            enabled: level.ready
            anchors.right: parent.right; anchors.rightMargin: 8; width: 70; height: 24; centred: true
            text: service.muted ? qsTr("Unmute") : qsTr("Mute")
            onClicked: service.mute()
        }
        Timer {
            id: update; interval: level.sound ? 45 : 85
            onTriggered: level.flush()
        }
        Slider {
            id: slider
            x: 8; y: 24; width: 200; height: 24; padding: 0
            from: level.sound ? 0 : 1; to: 100; stepSize: 1
            enabled: level.ready
            value: level.pending >= 0 ? level.pending : Math.max(0, level.reading)
            Accessible.name: level.sound ? qsTr("Volume") : qsTr("Brightness")
            // Sample a drag at a bounded rate. Always commit the final value,
            // even when a change back to the starting point is still in flight.
            onMoved: {
                if (!level.sameOutput) return;
                level.pending = Math.round(value);
                if (!update.running) update.start();
            }
            onPressedChanged: {
                if (pressed) level.dragTarget = service.outputId;
                else { level.flush(); level.dragTarget = ""; }
            }
            background: Rectangle {
                color: "white"; radius: 12; height: 24; width: slider.width
                border.color: slider.visualFocus ? "#9ea39e" : "transparent"
                Rectangle {
                    x: 8; y: 8; width: 184; height: 8; radius: 4; color: "#fafafa"; border.color: "#ebebeb"
                    Rectangle { width: parent.width * level.displayed; height: 8; radius: 4; color: "#171717" }
                }
            }
            handle: Rectangle {
                width: 16; height: 16; radius: 8; y: 4; x: level.displayed * 184
                color: "white"; border.color: "#ebebeb"
                Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: slider.enabled || level.warm ? "#17b239" : "#9ea39e" }
            }
        }
    }
    Item {
        x: panel.page ? -232 : 0; width: 464; height: 264
        enabled: !panel.prompt
        Behavior on x { NumberAnimation { duration: panel.motion ? 100 : 0; easing.type: Easing.OutQuad } }
        Column {
            x: 8; y: 8; spacing: 8; enabled: !panel.page
            RadioRow {
                title: qsTr("Wi-Fi")
                detail: service.caption("wifi", service.wifiSummary)
                symbol: panel.wireless(service.connected?.signal ?? 0)
                active: !!service.connected
                onClicked: panel.navigate("wifi")
            }
            RadioRow {
                title: qsTr("Bluetooth")
                detail: service.caption("bluetooth", service.bluetoothSummary)
                symbol: "devices/bluetooth"; active: service.bluetooth
                onClicked: panel.navigate("bluetooth")
            }
            Level { sound: true }
            Level { sound: false }
        }
        Item {
            x: 232; width: 232; height: 264; enabled: !!panel.page
            PageChoice { x: 8; y: 4; width: 32; centred: true; text: "←"; Accessible.name: qsTr("Back"); onClicked: panel.navigate("") }
            PageLabel { x: 48; height: 40; text: panel.wifi ? qsTr("Wi-Fi") : panel.audio ? qsTr("Sound output") : qsTr("Bluetooth") }
            PageChoice {
                id: toggle
                visible: !panel.audio; enabled: panel.fresh && panel.available
                x: 184; y: 4; width: 40
                Accessible.name: panel.powered ? qsTr("Turn off") : qsTr("Turn on")
                onClicked: panel.wifi ? service.wifiPower(!panel.powered) : service.bluetoothPower(!panel.powered)
                contentItem: Item {
                    Rectangle {
                        anchors.centerIn: parent; width: 24; height: 16; radius: 8
                        color: panel.powered ? "#171717" : "#adb3ae"
                        Rectangle {
                            x: panel.powered ? 10 : 2; y: 2; width: 12; height: 12; radius: 6; color: "white"
                            Behavior on x { NumberAnimation { duration: panel.motion ? 100 : 0 } }
                        }
                    }
                }
            }
            Rectangle { x: 16; y: 39; width: 200; height: 1; color: Qt.alpha(panel.pageInk,0.18) }
            ListView {
                id: directory
                x: 8; y: 48; width: 216; height: 168; clip: true
                model: !panel.fresh && !panel.cached ? [] : panel.wifi ? service.networks : panel.audio ? service.outputs : service.devices
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { width: 3 }
                delegate: PageChoice {
                    id: entry
                    required property var modelData
                    readonly property var item: modelData
                    width: 216; height: 40; padding: 0
                    enabled: panel.fresh && !item.connecting
                    Accessible.name: item.name + " " + subtitle.text
                    contentItem: Item {
                        Glyph {
                            x: 8; y: 8; active: entry.item.active
                            icon: panel.wifi ? panel.wireless(entry.item.signal ?? 0) : panel.audio ? "devices/audio-speakers" : panel.deviceIcon(entry.item.icon ?? "")
                        }
                        Column {
                            x: 40; anchors.verticalCenter: parent.verticalCenter; width: 114
                            PageLabel { width: parent.width; text: entry.item.name; height: 15 }
                            PageLabel {
                                id: subtitle
                                width: parent.width; height: 15; font.weight: Font.Medium; color: Qt.alpha(panel.pageInk,0.74)
                                text: entry.item.active ? (panel.audio ? qsTr("Selected") : entry.hovered ? qsTr("Disconnect") : qsTr("Connected"))
                                    : panel.wifi ? entry.item.known ? qsTr("Known") : qsTr("Other")
                                    : panel.audio ? qsTr("Select") : entry.item.paired ? qsTr("Paired") : qsTr("Pair")
                            }
                        }
                        PageLabel {
                            anchors.right: parent.right; anchors.rightMargin: 8; height: 40; color: Qt.alpha(panel.pageInk,0.74)
                            text: panel.page === "bluetooth" && entry.item.battery >= 0 ? entry.item.battery + "%" : ""
                        }
                        Image {
                            x: 159; y: 14; width: 12; height: 12; opacity: 0.6
                            visible: panel.wifi && !!entry.item.secured
                            layer.enabled: panel.pageInk.r > 0.6
                            layer.effect: MultiEffect { brightness: 1 }
                            source: "file://" + Quickshell.env("SPACES_CURSOR_PATH") + "/Adwaita/symbolic/status/system-lock-screen-symbolic.svg"
                        }
                    }
                    onClicked: {
                        if (panel.audio) service.output(item.id);
                        else if (!panel.wifi) service.device(item.id);
                        else if (item.active) service.disconnectWifi(item.id);
                        else if (!item.supported) service.status = qsTr("Use Wi-Fi settings for this network.");
                        else if (item.secured && !item.known) panel.joining = item;
                        else service.join(item.id, "");
                    }
                }
            }
            PageLabel {
                visible: !directory.count; x: 16; y: 92; width: 200; horizontalAlignment: Text.AlignHCenter
                text: !panel.fresh ? service.caption(panel.page, "") : !panel.available ? qsTr("Unavailable") : !panel.powered ? qsTr("Off") : panel.wifi ? qsTr("No networks found")
                    : panel.audio ? qsTr("No outputs found") : service.discovering ? qsTr("Looking for devices…") : qsTr("No devices found")
            }
            Rectangle { x: 16; y: 223; width: 200; height: 1; color: Qt.alpha(panel.pageInk,0.18) }
            PageChoice {
                x: 8; y: 228; width: 148
                text: panel.wifi ? qsTr("Wi-Fi settings ↗") : panel.audio ? qsTr("Sound settings ↗") : qsTr("Bluetooth settings ↗")
                onClicked: panel.advanced(panel.page)
            }
            PageChoice {
                visible: panel.fresh && !panel.audio && panel.powered; x: 152; y: 228; width: 72; centred: true
                text: panel.wifi ? qsTr("Refresh") : service.discovering ? qsTr("Stop") : qsTr("Find")
                onClicked: { panel.landed = false; panel.wifi ? service.scan() : service.discover(!service.discovering); }
            }
        }
    }
    Rectangle {
        visible: service.routeFailed && !service.status && !panel.prompt
        x: 8; y: 8; width: 216; height: 52; radius: 12; color: "#252925"
        LabelText { x: 9; y: 6; width: 138; height: 40; color: "white"; wrapMode: Text.Wrap; text: qsTr("Headphone audio couldn’t start.") }
        Choice { x: 151; y: 10; width: 57; text: qsTr("Retry"); centred: true; fill: "white"; onClicked: service.retryAudio() }
    }
    Rectangle {
        visible: !!service.status; x: 8; y: 180; width: 216; height: 42; radius: 10; color: "#333333"
        LabelText { anchors.centerIn: parent; width: 194; color: "white"; wrapMode: Text.Wrap; text: service.status }
        MouseArea { anchors.fill: parent; onClicked: service.status = "" }
        Timer { running: parent.visible; interval: 4500; onTriggered: service.status = "" }
    }
    Loader {
        anchors.fill: parent; active: !!panel.prompt
        sourceComponent: Rectangle {
            id: auth
            readonly property string kind: panel.prompt?.kind ?? ""
            readonly property bool entry: !!panel.joining || kind === "RequestPasskey" || kind === "RequestPinCode"
            color: "white"
            function submit(allow: bool): void {
                if (panel.joining) {
                    if (allow) service.join(panel.joining.id, password.text);
                    password.clear();
                    panel.joining = null;
                } else { service.answer(allow,password.text); password.clear(); }
            }
            LabelText { x: 16; width: 200; y: 22; text: panel.prompt?.name ?? ""; font.pixelSize: 15 }
            LabelText {
                x: 16; y: 64; width: 200; wrapMode: Text.Wrap
                text: panel.joining ? qsTr("Enter the Wi-Fi password.") : auth.entry ? qsTr("Enter the pairing PIN.")
                    : auth.kind.startsWith("Display") ? qsTr("Enter this code on the device.") : panel.prompt?.code ? qsTr("Do the codes match?") : qsTr("Allow pairing with this device?")
            }
            LabelText { visible: !auth.entry; x: 16; y: 110; font.pixelSize: 24; text: panel.prompt?.code ?? "" }
            TextField {
                id: password; x: 16; y: 108; width: 200; height: 36
                visible: auth.entry; echoMode: TextInput.Password
                inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhHiddenText
                background: Rectangle { color: "#f3f3f3"; radius: 8 }
                color: "#171717"; font.family: panel.family
                Component.onCompleted: if (visible) forceActiveFocus()
                onAccepted: if (text.length) auth.submit(true)
            }
            Choice { x: 16; y: 210; text: qsTr("Cancel"); onClicked: auth.submit(false) }
            Choice {
                x: 124; width: 92; centred: true; y: 210; fill: "#ebebeb"
                enabled: !auth.entry || password.length > 0
                visible: !auth.kind.startsWith("Display")
                text: panel.joining ? qsTr("Join") : qsTr("Confirm")
                onClicked: auth.submit(true)
            }
        }
    }
}
