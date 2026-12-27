import QtQuick
import QtQuick.Effects

FocusScope {
    id: card
    required property string family
    property url portrait
    property bool translucent: false
    property real textScale: 1
    property bool reducedMotion: false
    property string action: ""
    readonly property bool opened: action !== ""
    readonly property bool confirming: proceed.activeFocus
    property int armedKey: 0
    property bool keyboardCue: false
    signal confirmed(string command)
    signal cancelled()
    readonly property string label: action === "logout" ? qsTr("Log out")
        : action === "reboot" ? qsTr("Restart") : qsTr("Shut down")
    width: 320
    height: Math.max(320, reminder.y + reminder.height + 90)
    visible: opened
    Accessible.role: Accessible.Dialog
    Accessible.name: question.text

    function present(command: string): void {
        if (opened || !["logout", "reboot", "poweroff"].includes(command)) return;
        armedKey = 0;
        keyboardCue = false;
        action = command;
        cancel.forceActiveFocus(Qt.TabFocusReason);
    }
    function choose(approved: bool): void {
        if (!opened) return;
        const command = action;
        action = "";
        armedKey = 0;
        if (approved) confirmed(command);
        else cancelled();
    }
    Keys.onPressed: event => {
        event.accepted = true;
        if (event.isAutoRepeat) return;
        armedKey = 0;
        if (event.key === Qt.Key_Escape) choose(false);
        else if (event.key === Qt.Key_Tab || event.key === Qt.Key_Backtab) {
            keyboardCue = true;
            (confirming ? cancel : proceed).forceActiveFocus(Qt.TabFocusReason);
        }
        else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space)
            armedKey = event.key;
    }
    Keys.onReleased: event => {
        event.accepted = true;
        if (event.isAutoRepeat) return;
        if (armedKey && event.key === armedKey && (confirming || cancel.activeFocus))
            choose(confirming);
        armedKey = 0;
    }
    onActiveFocusChanged: if (!activeFocus) armedKey = 0

    DockSurface {
        anchors.fill: parent
        material: ({radius:24, tint:"#ffffff", opacity:card.translucent ? 60 : 100,
            shadow:"#000000", shadowOpacity:15, shadowBlur:25, dx:0, dy:0, edge:0})
    }

    Rectangle {
        id: artwork
        x: 16; y: 16; width: 104; height: 104; radius: 16
        color: "#dfdfdd"
        // Keep personal images local and clip the white backing on the clay exports.
        Rectangle {
            visible: !photo.visible
            anchors.horizontalCenter: parent.horizontalCenter
            y: 22; width: 28; height: 28; radius: 14; color: "#878887"
        }
        Rectangle {
            visible: !photo.visible
            anchors.horizontalCenter: parent.horizontalCenter
            y: 56; width: 58; height: 30; radius: 15; color: "#878887"
        }
        Image {
            id: photo
            anchors.fill: parent
            source: !card.opened ? "" : card.action === "logout" ? card.portrait
                : card.action === "reboot" ? "assets/restart.png" : "assets/poweroff.png"
            fillMode: Image.PreserveAspectCrop
            visible: status === Image.Ready
            mipmap: true
            layer.enabled: visible
            layer.effect: MultiEffect {
                maskEnabled: true
                maskSource: rounded
                maskThresholdMin: 0.5
                maskSpreadAtMin: 0.8
            }
        }
        Rectangle {
            id: rounded
            width: 104; height: 104; radius: 16
            visible: false; layer.enabled: true; layer.smooth: true
        }
    }
    Text {
        id: question
        objectName: "session-question"
        x: 16; y: 144; width: 280
        height: Math.max(40, implicitHeight)
        text: card.action === "logout" ? qsTr("Are you sure you want to quit all apps and log out now?")
            : card.action === "reboot" ? qsTr("Are you sure you want to restart your computer now?")
            : qsTr("Are you sure you want to shut your computer down?")
        textFormat: Text.PlainText; wrapMode: Text.WordWrap
        font.family: card.family; font.pixelSize: 16 * card.textScale
        font.weight: Font.DemiBold; font.variableAxes: ({wght:600})
        lineHeightMode: Text.FixedHeight; lineHeight: 20 * card.textScale
        color: "#171717"
    }
    Text {
        id: reminder
        objectName: "session-reminder"
        x: 16; y: question.y + question.height + 10; width: 280
        height: Math.max(36, implicitHeight)
        text: qsTr("Save your work before continuing. Unsaved changes may be lost.")
        textFormat: Text.PlainText; wrapMode: Text.WordWrap
        font.family: card.family; font.pixelSize: 13 * card.textScale
        font.weight: Font.Medium; font.variableAxes: ({wght:500})
        lineHeightMode: Text.FixedHeight; lineHeight: 18 * card.textScale
        color: "#171717"
    }
    FontLoader { id: inter; source: "assets/fonts/Inter-SemiBold.ttf" }
    component Choice: Item {
        id: choice
        required property bool primary
        width: 144; height: 56; y: card.height - 68
        Accessible.role: Accessible.Button
        Accessible.name: caption.text
        Accessible.onPressAction: card.choose(primary)
        Rectangle {
            anchors.fill: parent; anchors.margins: 4; radius: 16
            color: choice.primary ? "#171717" : "#ebebeb"
            scale: pointer.pressed ? 0.98 : pointer.containsMouse ? 1.04 : 1
            Behavior on scale {
                enabled: !card.reducedMotion
                NumberAnimation { duration: 95; easing.type: Easing.OutCubic }
            }
            Rectangle {
                anchors.fill: parent; anchors.margins: 4; radius: 12
                visible: card.keyboardCue && choice.activeFocus
                color: "transparent"
                border.width: 2
                border.color: choice.primary ? "#ffffff" : "#343434"
            }
            Text {
                id: caption
                anchors.centerIn: parent
                font.family: inter.name; font.weight: Font.DemiBold
                font.pixelSize: Math.min(20, 14 * card.textScale)
                color: choice.primary ? "#ebebeb" : "#323232"
                text: choice.primary ? card.label : qsTr("Cancel")
            }
        }
        MouseArea {
            id: pointer
            anchors.fill: parent; hoverEnabled: true
            onPressed: card.armedKey = 0
            onClicked: card.choose(choice.primary)
        }
    }
    Choice { id: cancel; objectName:"session-cancel"; primary: false; x: 12 }
    Choice { id: proceed; objectName:"session-confirm"; primary: true; x: 164 }
}
