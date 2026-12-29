import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: editor
    required property var board
    readonly property var room: board.link
    readonly property bool working: board.camera.zoom >= .6
    readonly property bool editing: titleField.activeFocus
    readonly property bool draft: titleField.text !== room.design.title
    property int base: 0
    property bool dirty: false
    color: "#fbfaf6"; radius: 12
    function reset() {
        dirty = false;
        titleField.text = room.design.title;
        base = room.design.revision;
    }
    function apply() {
        if (dirty && draft) {
            room.send("title",{value:titleField.text,revision:base});
            base = room.design.revision;
        }
        board.focusCanvas();
    }
    Component.onCompleted: reset()
    Connections {
        target: editor.room
        function onDesignChanged() { if (!editor.dirty) editor.reset(); }
        function onApplied() { editor.reset(); }
    }
    onWorkingChanged: if (!working && editing) board.focusCanvas()
    Text {
        visible: editor.working
        x: 17; y: 9; text: "Sleeve"; color: "#242827"
        font.family: "Inter Tight"; font.pixelSize: 14; font.bold: true
    }
    Text {
        anchors.right: parent.right; anchors.rightMargin: 17; y: 11
        visible: editor.working
        text: editor.dirty ? "Private draft" : "Shared"
        font.family: "Inter Tight"; font.pixelSize: 11; font.weight: Font.Medium
        color: editor.dirty ? "#a7452c" : "#69706b"
    }
    Print {
        x: 12; y: editor.working ? 36 : 12; width: 240; height: 240
        edition: "sleeve"
        title: editor.dirty ? titleField.text : editor.room.design.title
        tone: editor.room.palette[editor.board.previewTone >= 0 ? editor.board.previewTone : editor.room.design.tone] ?? "#ff643e"
    }
    Text {
        visible: !editor.working; x: 14; y: 273
        text: "Sleeve"; font.family:"Inter Tight"; font.pixelSize: 35; font.bold:true
    }
    Text {
        visible: editor.working && !editor.room.canEdit
        x: 18; y: 303; text: "View only"; color: "#69706b"
        font.family: "Inter Tight"; font.pixelSize: 14
    }
    TextField {
        id: titleField
        objectName: "sleeve-title"
        visible: editor.working && editor.room.canEdit
        x: 12; y: 290; width: 166; height: 43; leftPadding: 10
        font.family: "Inter Tight"; font.pixelSize: 15
        maximumLength: 32; color: "#242827"; selectByMouse: true
        background: Rectangle {
            radius: 7; color: "#edede8"
            border.width: titleField.activeFocus ? 1 : 0; border.color:"#555b5a"
        }
        onTextEdited: {
            if (!editor.dirty) editor.base = editor.room.design.revision;
            editor.dirty = editor.draft;
        }
        onAccepted: editor.apply()
        Keys.onEscapePressed: { editor.reset(); editor.board.focusCanvas(); }
    }
    Chip {
        visible: editor.working && editor.room.canEdit; x: 184; width: 68; height: 38; y: 292
        enabled: editor.draft && !!titleField.text.trim()
        chosen: enabled; text: "Apply"
        onClicked: editor.apply()
    }
}
