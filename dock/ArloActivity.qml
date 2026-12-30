import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: card
    required property var controller
    required property string family
    property real maximumListHeight: 202
    signal closed()
    readonly property real titleHeight: 38
    implicitHeight: header.height + scope.height + list.height + errorRow.height + 13
    radius: 16
    color: "#f2fafafa"
    border.color: "#66ffffff"; border.width: 1
    function status(state: string): string {
        return ({working:"Working…",completed:"Completed",undone:"Undone",failed:"Failed",
                 cancelled:"Cancelled",interrupted:"Interrupted"})[state] || state;
    }
    onVisibleChanged: if (!visible) history?.close()
    component Link: Button {
        id: link
        font.family: card.family; font.pixelSize: 12; font.weight: Font.Medium
        leftPadding: 7; rightPadding: 7; topPadding: 2; bottomPadding: 2
        implicitHeight: 28
        contentItem: Text { text: link.text; font: link.font; color: link.enabled ? "#323232" : "#777f78"; verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignHCenter }
        background: Rectangle { radius: 6; color: link.hovered ? "#e4e8e4" : "transparent"; border.color: "#777f78"; border.width: link.visualFocus ? 1 : 0 }
    }
    Column {
        x: 12; width: parent.width - 24; y: 5
        RowLayout {
            id: header
            width: parent.width; height: card.titleHeight; spacing: 0
            Text { text: qsTr("History"); Layout.leftMargin: 4; Layout.fillWidth: true; font.family: card.family; font.pixelSize: 16; font.bold: true; color: "#171717" }
            Link {
                text: qsTr("Conversations"); visible: (card.controller?.threads.length || 0) > 0
                onClicked: history.open()
                Menu {
                    id: history
                    popupType: Popup.Window
                    y: -height
                    Instantiator {
                        model: card.visible ? card.controller?.threads || [] : []
                        MenuItem {
                            required property var modelData
                            text: modelData.title.replace(/[\r\n]/g, " ").replace(/&/g, "&&").replace(/</g, "‹")
                            onTriggered: { card.controller.selectConversation(modelData.id); card.closed(); }
                        }
                        onObjectAdded: (i,obj) => history.insertItem(i,obj)
                        onObjectRemoved: (i,obj) => history.removeItem(obj)
                    }
                }
            }
            Link { text: qsTr("New"); enabled: !!card.controller?.threadId; onClicked: { card.controller.selectConversation(0, card.controller.cloud && card.controller.connected); card.closed(); } }
            Link { text: qsTr("Done"); onClicked: card.closed() }
        }
        Column {
            id: scope
            width: parent.width; bottomPadding: 8
            Row {
                Link {
                    text: qsTr("Local settings")
                    onClicked: { card.controller.selectConversation(0); card.closed(); }
                }
                Link {
                    text: card.controller?.connected ? qsTr("New ChatGPT chat") : qsTr("Continue with ChatGPT")
                    enabled: !!card.controller?.online && !card.controller?.connecting
                    onClicked: {
                        if (card.controller.connected) { card.controller.selectConversation(0, true); card.closed(); }
                        else card.controller.send("connect");
                    }
                }
                Link {
                    visible: !!card.controller?.registered
                    enabled: !card.controller?.connecting
                    text: card.controller?.connected ? qsTr("Disconnect") : qsTr("Add account")
                    onClicked: card.controller.send(card.controller.connected ? "disconnect" : "register")
                }
            }
            Text {
                x: 4; width: parent.width - 8
                text: qsTr("ChatGPT uses your selected plan for eligible requests. Sends your question and up to four prior turns in this chat. Settings stay local.")
                font.family: card.family; font.pixelSize: 12; color: "#525b53"; wrapMode: Text.WordWrap
            }
            Text {
                x: 4; width: parent.width - 8
                text: card.controller?.connecting ? qsTr("Waiting for ChatGPT…") : card.controller?.notice || ""
                visible: !!text; textFormat: Text.PlainText
                font.family: card.family; font.pixelSize: 12; color: "#30583a"; wrapMode: Text.WordWrap
            }
        }
        ListView {
            id: list
            width: parent.width; height: Math.min(contentHeight, card.maximumListHeight)
            clip: true; spacing: 4; model: card.visible ? card.controller?.tasks || [] : []
            onCountChanged: Qt.callLater(positionViewAtEnd)
            onContentHeightChanged: if (atYEnd || count <= 2) Qt.callLater(positionViewAtEnd)
            ScrollBar.vertical: ScrollBar {}
            delegate: Rectangle {
                id: row
                required property var modelData
                width: list.width; height: body.implicitHeight + 12; radius: 8; color: "#e9ede9"
                Column {
                    id: body
                    x: 10; y: 6; width: parent.width - 20; spacing: 3
                    Text { width: parent.width; text: row.modelData.request; textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere; font.family: card.family; font.weight: Font.DemiBold; font.pixelSize: 14; color: "#171717" }
                    Text { width: parent.width; visible: text.length > 0; text: row.modelData.result; textFormat: Text.PlainText; wrapMode: Text.WordWrap; font.family: card.family; font.pixelSize: 14; color: "#323232" }
                    RowLayout {
                        width: parent.width; height: 26
                        Text { Layout.fillWidth: true; text: card.status(row.modelData.state) + (row.modelData.model ? " · " + row.modelData.model : ""); textFormat: Text.PlainText; elide: Text.ElideRight; font.family: card.family; font.pixelSize: 12; color: "#596159" }
                        Link { text: qsTr("Undo"); visible: !!row.modelData.canUndo; onClicked: card.controller.send("undo",{id:row.modelData.id}) }
                        Link { text: qsTr("Retry"); visible: ["failed","cancelled","interrupted"].includes(row.modelData.state); enabled: !card.controller?.busy; onClicked: card.controller.send("retry",{id:row.modelData.id}) }
                        Link { text: qsTr("Cancel"); visible: row.modelData.state === "working"; onClicked: card.controller.send("cancel",{id:row.modelData.id}) }
                    }
                }
            }
        }
        RowLayout {
            id: errorRow
            width: parent.width; height: visible ? implicitHeight : 0; visible: !!card.controller?.error
            Text { Layout.fillWidth: true; text: card.controller?.error || ""; wrapMode: Text.WordWrap; textFormat: Text.PlainText; font.family: card.family; font.pixelSize: 12; color: "#80382c" }
            Link { visible: !card.controller?.online; text: qsTr("Reconnect"); onClicked: card.controller.reconnect() }
        }
    }
}
