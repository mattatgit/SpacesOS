import QtQuick
import QtQuick.Controls.Basic

Rectangle {
    id: view
    required property LocalFolder files
    required property bool compact
    readonly property var row: files.preview
    readonly property string family: files.desktop.fontFamily
    readonly property bool favourite: files.starred(row)
    signal expand()
    MouseArea {
        anchors.fill: parent
        onWheel: wheel => wheel.accepted = true
    }
    color: compact ? "#fafafa" : "white"
    radius: 12
    component ControlButton: ManagerButton {
        family: view.family; centred: true; fill: "white"; height: 32
    }
    Rectangle {
        id: bar
        width: parent.width; height: 46; radius: 12; color: "#ededed"
        ControlButton {
            id: back
            x: 7; y: 7; width: 34; text: "×"; pixels: 20
            Accessible.name: qsTr("Close preview")
            onClicked: view.files.closePreview()
        }
        Text {
            x: 48
            width: buttons.x - x - 6; height: parent.height
            verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignHCenter
            text: view.row?.name ?? ""; textFormat: Text.PlainText; elide: Text.ElideMiddle
            font.family: view.family; font.pixelSize: 14; font.weight: Font.DemiBold; color: "#171717"
        }
        Row {
            id: buttons
            anchors.right: parent.right; anchors.rightMargin: 7; y: 7; spacing: 4
            ControlButton {
                width: 34
                Accessible.name: view.favourite ? qsTr("Remove favourite") : qsTr("Favourite")
                Image { anchors.centerIn: parent; source: view.favourite ? "assets/manager/starred.svg" : "assets/manager/star.svg" }
                onClicked: view.files.request("star",view.row)
            }
            ControlButton { text: qsTr("Open ↗"); visible: !view.files.desktop.kwin && view.files.desktop.personal && view.row?.space === "home"; onClicked: view.files.open(view.row) }
            ControlButton {
                visible: view.compact; width: 32; fill: "#171717"
                Accessible.name: qsTr("Expand into Files")
                Image { anchors.centerIn: parent; source: "assets/manager/expand.svg" }
                onClicked: view.expand()
            }
        }
    }
    Flickable {
        id: scroller
        anchors { top: bar.bottom; bottom: details.top; left: parent.left; right: parent.right; margins: 8 }
        clip: true; boundsBehavior: Flickable.StopAtBounds
        contentWidth: width
        contentHeight: view.row?.text ? Math.max(height, body.implicitHeight) : height
        ScrollBar.vertical: ScrollBar {}
        ScrollBar.horizontal: ScrollBar {}
        Image {
            anchors.centerIn: parent
            width: view.row?.image ? scroller.contentWidth : 64
            height: view.row?.image ? scroller.contentHeight : 64
            source: view.row?.image || view.files.artwork(view.row)
            sourceSize: Qt.size(2400,2400)
            asynchronous: true; cache: false; autoTransform: true
            visible: !view.row?.text && !view.row?.problem
            fillMode: Image.PreserveAspectFit
        }
        Text {
            anchors.centerIn: parent; visible: !!view.row?.problem
            text: view.row?.problem ?? ""; font.family: view.family; color: "#626662"
            width: scroller.width - 16; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter
        }
        Text {
            id: body
            text: view.row?.text ?? ""; textFormat: Text.PlainText
            width: scroller.width - 14; wrapMode: Text.WrapAnywhere
            font.family: view.family; font.pixelSize: 14; color: "#171717"
        }
    }
    Row {
        id: details
        anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter; bottomMargin: 5 }
        height: 32; spacing: 6
        Text {
            width: Math.max(30, view.width - 24 - (order.visible ? order.width + 8 : 0))
            height: 32; verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignHCenter
            text: !view.row ? "" : [view.row.space === "home" ? qsTr("Home") : qsTr("Ithos Studio"),
                view.row.detail, Qt.formatDateTime(new Date(view.row.modified*1000),"d MMM yyyy, h:mm ap")].join("  ·  ")
            textFormat: Text.PlainText; elide: Text.ElideRight
            font.family: view.family; font.pixelSize: 12; color: "#626662"
        }
        Row {
            id: order; spacing: 4
            visible: view.favourite && view.files.favourites.length > 1
            ControlButton { text: "←"; Accessible.name: qsTr("Earlier in Favourites"); onClicked: view.files.request("earlier",view.row) }
            ControlButton { text: "→"; Accessible.name: qsTr("Later in Favourites"); onClicked: view.files.request("later",view.row) }
        }
    }
}
