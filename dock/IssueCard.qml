import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import "IssueIndex.js" as Issues

FocusScope {
    id: card
    required property var host
    required property var issue
    readonly property bool starred: !!issue && host.feed.saved.includes(issue.number)
    readonly property bool choosing: host.menu.visible && host.menu.card?.number === issue?.number
    readonly property bool hot: !!issue && !host.placement.editing && (hover.hovered || choosing || (activeFocus && host.keyboard))
    readonly property color action: host.dark ? "#525355" : "#ebebeb"
    readonly property color over: host.dark ? "#696b6e" : "#dcdcdc"
    visible: !!issue
    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    Rectangle {
        anchors.fill: parent; radius: 16
        color: card.host.dark ? (card.host.style.solid || card.hot ? "#393a3b" : "#f1393a3b") : "white"
        border.color: card.host.ink; border.width: open.visualFocus ? 1.5 : 0
    }
    AbstractButton {
        id: open
        objectName: "open"
        anchors.fill: parent
        focusPolicy: Qt.TabFocus
        focus: true
        Accessible.name: card.issue ? "Open issue #" + card.issue.number + " · " + card.issue.title : ""
        Accessible.description: card.issue ? card.issue.status + " · " + card.issue.area : ""
        hoverEnabled: true
        ToolTip.visible: hovered && hint.running === false && !card.choosing && !card.host.placement.editing
        ToolTip.text: Accessible.name
        Timer { id: hint; interval: 1500 }
        onHoveredChanged: if (hovered) hint.restart()
        Keys.onReturnPressed: click()
        Keys.onEnterPressed: click()
        onClicked: if (card.issue) Qt.openUrlExternally(Issues.url(card.issue.number))
        background: Item {}
        contentItem: Item {
            Image {
                x: 16; y: 16; width: card.width < 200 ? 30 : 40; height: width
                fillMode: Image.PreserveAspectFit; mipmap: true
                source: card.issue?.art ?? ""
                layer.enabled: true
                layer.effect: MultiEffect { saturation: card.host.style.saturation - 1 }
            }
            Text {
                x: 16; y: 56; width: parent.width-32; height: parent.height-y
                text: card.issue?.name ?? ""; textFormat: Text.PlainText
                verticalAlignment: Text.AlignVCenter
                wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight
                color: card.host.ink; font.family: card.host.family
                font.pixelSize: card.width < 225 ? 16 : 18
                font.variableAxes: ({"wght":600})
                lineHeightMode: Text.FixedHeight; lineHeight: 20
            }
        }
    }
    Rectangle {
        anchors.right: parent.right; anchors.rightMargin: 8; y: 8
        height: 24; radius: 6; width: Math.min(card.width-65,Math.max(88,badge.implicitWidth+20))
        color: card.host.dark ? "#444547" : "#f8f8f8"
        opacity: card.hot ? 0 : 1
        Behavior on opacity {
            enabled: card.host.motion
            SequentialAnimation {
                PauseAnimation { duration: card.hot ? 0 : 55 }
                NumberAnimation { duration: 70; easing.type: Easing.InOutQuad }
            }
        }
        Text {
            id: badge
            anchors.centerIn: parent; width: parent.width-8; horizontalAlignment: Text.AlignHCenter
            text: card.issue ? "#" + card.issue.number + " · " + card.issue.area : ""
            elide: Text.ElideRight; textFormat: Text.PlainText
            font.family: card.host.family; font.pixelSize: 12; font.weight: Font.Medium
            color: card.host.dark ? "#e0e2e0" : card.host.engaged ? "#565c56" : "#717771"
        }
    }
    Row {
        id: actions
        y: 8; x: card.width-width-8+(1-opacity)*6; spacing: 6
        opacity: card.hot ? 1 : 0
        Behavior on opacity {
            enabled: card.host.motion
            SequentialAnimation {
                PauseAnimation { duration: card.hot ? 50 : 0 }
                NumberAnimation { duration: 100; easing.type: Easing.InOutQuad }
            }
        }
        enabled: card.hot
        Rectangle {
            width: ask.width + more.width; height: 24; color: card.action; radius: 6
            NextButton {
                id: ask
                objectName: "ask"
                host: card.host; symbol: "copy"; iconSize: 12
                height: 24; highlight: card.over; pixels: 12; weight: 500; paddingX: 6
                text: card.width < 224 || card.issue?.to === "Unassigned" ? qsTr("Ask") : "Ask " + (card.issue?.to ?? "")
                Accessible.name: text + " · " + (card.issue?.number ?? "")
                onClicked: {
                    if (card.issue.to === "Unassigned") card.host.menu.show(ask,"ask",card.issue);
                    else card.host.copyIssue(card.issue,card.issue.to);
                }
            }
            NextButton {
                id: more
                objectName: "more"; host: card.host; symbol:"down"; x: ask.width
                height: 24; width: card.width < 224 ? 24 : 32; highlight: card.over
                Accessible.name: qsTr("Choose a handoff")
                onClicked: card.host.menu.show(more,"ask",card.issue)
            }
        }
        NextButton {
            objectName: "star"
            host: card.host; symbol: "star"; selected: card.starred
            width: 24; height: 24; normal: card.action; highlight: card.over
            Accessible.name: selected ? qsTr("Remove from Saved") : qsTr("Favourite")
            onClicked: card.host.feed.favourite(card.issue.number)
        }
    }
}
