// SPDX-License-Identifier: GPL-2.0-or-later
import QtQuick
import QtQuick.Effects

Item {
    id: card
    required property Item artwork
    required property string family
    required property bool reduced
    required property bool solid
    required property bool revealed
    required property bool blocked
    required property bool rejected
    required property bool caps
    readonly property bool hasText: field.length > 0
    signal accepted()
    signal dismissed()
    signal edited()
    signal revealRequested()
    width: 246; height: 208

    function focusField(): void { field.forceActiveFocus(); }
    function clear(): void {
        Qt.inputMethod.reset();
        field.clear();
    }
    function answer(worker): void {
        worker.respond(field.text);
        clear();
    }
    function reject(): void {
        if (reduced) neutral.restart();
        else shake.restart();
        field.Accessible.announce(qsTr("Incorrect password"), Accessible.Assertive);
    }

    Timer { id: neutral; interval: 450 }
    transform: Translate { id: offset }
    SequentialAnimation {
        id: shake
        NumberAnimation { target: offset; property: "x"; to: -5; duration: 50; easing.type: Easing.OutQuad }
        NumberAnimation { target: offset; property: "x"; to: 4; duration: 90; easing.type: Easing.InOutQuad }
        NumberAnimation { target: offset; property: "x"; to: 0; duration: 80; easing.type: Easing.OutQuad }
    }
    // Sample only the packaged image in the protected view. The greeter
    // never reads a client surface, screenshot, or compositor texture.
    Loader {
        anchors.fill: parent
        active: !card.solid
        sourceComponent: Item {
            ShaderEffectSource {
                id: sample
                anchors.fill: parent
                sourceItem: card.artwork
                sourceRect: Qt.rect(card.x + offset.x, card.y, card.width, card.height)
                visible: false
            }
            Rectangle {
                id: roundCard
                anchors.fill: parent
                radius: 16; layer.enabled: true; visible: false
            }
            MultiEffect {
                anchors.fill: parent
                source: sample
                autoPaddingEnabled: false
                blurEnabled: true; blurMax: 24; blur: 1
                maskEnabled: true; maskSource: roundCard
            }
        }
    }
    Rectangle {
        anchors.fill: parent
        radius: 16
        color: card.solid ? "#171717" : "#b3171717"
    }
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        y: 32; width: 64; height: 64; radius: 32
        color: "#3a3e3b"
        // Neutral avatar when the account has no (readable) face icon.
        Rectangle { x: 22; y: 13; width: 20; height: 20; radius: 10; color: "#c2c7c3" }
        Rectangle { x: 14; y: 37; width: 36; height: 15; radius: 8; color: "#c2c7c3" }
        Image {
            id: portrait
            anchors.fill: parent
            source: kscreenlocker_userImage ? "file://" + kscreenlocker_userImage : ""
            sourceSize: Qt.size(160, 160)
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            visible: false
            layer.enabled: true
        }
        Rectangle {
            id: circle
            anchors.fill: parent
            radius: 32; visible: false; layer.enabled: true
        }
        MultiEffect {
            anchors.fill: parent
            visible: portrait.status === Image.Ready
            source: portrait
            maskEnabled: true; maskSource: circle
        }
    }
    Text {
        x: 12; y: 113; width: 222; height: 17
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
        text: kscreenlocker_userName || qsTr("User")
        elide: Text.ElideRight
        font.family: card.family; font.pixelSize: 14; font.weight: Font.DemiBold
        font.variableAxes: ({ "wght": 600 })
        color: "white"
    }
    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        y: 172 - height / 2
        text: qsTr("Enter password")
        font.family: card.family; font.pixelSize: 12; font.weight: Font.Medium
        font.variableAxes: ({ "wght": 500 })
        color: "#9ea39e"
        opacity: 1 - box.opacity
        Accessible.ignored: card.revealed
    }
    Rectangle {
        id: box
        x: 15; y: 152; width: 216; height: 40; radius: 12
        color: "#1d1e1d"
        border.color: card.rejected && neutral.running ? "#858885" : "#323232"
        opacity: card.revealed ? 1 : 0
        Behavior on opacity {
            enabled: !card.reduced
            NumberAnimation { duration: 120; easing.type: Easing.OutQuad }
        }
        Text {
            x: 21; anchors.verticalCenter: parent.verticalCenter
            visible: !card.hasText && !field.preeditText
            text: qsTr("Enter password")
            font.family: card.family; font.pixelSize: 12; font.weight: Font.Medium
            font.variableAxes: ({ "wght": 500 })
            color: "#9ea39e"
        }
        // Keep one real editor focused at zero opacity. IME and first-key
        // input take the same path as later edits, without key forwarding.
        TextInput {
            id: field
            anchors.fill: parent
            leftPadding: 16; rightPadding: 16
            verticalAlignment: TextInput.AlignVCenter
            // Inter Tight's black circle advances 0.868 em. Keep its old
            // pitch when reducing the mask from 14 to 11 logical pixels.
            font.family: card.family; font.pixelSize: 11; font.letterSpacing: 2.6
            passwordCharacter: "\u25cf"
            color: "white"; clip: true
            focus: true
            readOnly: card.blocked
            echoMode: TextInput.Password
            passwordMaskDelay: 0
            // Keep the original 17 px insertion bar independent of dot size.
            // Qt positions the delegate and supplies the system blink rate.
            cursorDelegate: Item {
                width: 1
                visible: field.cursorVisible && !field.readOnly && field.selectionStart === field.selectionEnd
                Rectangle {
                    id: caret
                    anchors.centerIn: parent
                    anchors.verticalCenterOffset: 0.5
                    width: 1; height: 17; color: field.color
                }
                Timer {
                    id: blink
                    interval: Application.styleHints.cursorFlashTime / 2
                    repeat: true
                    running: parent.visible && card.revealed && interval > 0
                    onTriggered: caret.visible = !caret.visible
                    onRunningChanged: caret.visible = true
                }
                Connections {
                    target: field
                    function onCursorPositionChanged() {
                        caret.visible = true;
                        if (blink.running) blink.restart();
                    }
                }
            }
            inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
            Accessible.name: qsTr("Password")
            Accessible.description: card.caps ? feedback.text : ""
            // The initiating press owns only its own repeats. A later Space
            // (including the very first password character) goes to Qt.
            property bool revealSpace: false
            Keys.priority: Keys.BeforeItem
            Keys.onPressed: event => {
                if (event.key === Qt.Key_Space) {
                    if (!event.isAutoRepeat)
                        revealSpace = !card.revealed && event.modifiers === Qt.NoModifier
                            && !field.inputMethodComposing && !card.blocked;
                    if (revealSpace || (event.isAutoRepeat && !card.revealed)) {
                        event.accepted = true;
                        if (!event.isAutoRepeat) card.revealRequested();
                    }
                } else if (event.key === Qt.Key_Shift && !event.isAutoRepeat
                           && !card.revealed && !card.blocked) {
                    card.revealRequested();
                }
            }
            Keys.onReleased: event => {
                if (event.key === Qt.Key_Space && !event.isAutoRepeat)
                    revealSpace = false;
            }
            onInputMethodComposingChanged: if (inputMethodComposing && !card.revealed)
                card.revealRequested()
            onTextEdited: card.edited()
            onAccepted: card.accepted()
            Keys.onEscapePressed: card.dismissed()
        }
    }
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        y: 216; width: feedback.implicitWidth + 24; height: 26; radius: 10
        color: "#171717"
        visible: card.revealed && card.caps
        Text {
            id: feedback
            anchors.centerIn: parent
            font.family: card.family; font.pixelSize: 12; font.weight: Font.Medium
            color: "white"
            text: qsTr("Caps Lock")
        }
    }
}
