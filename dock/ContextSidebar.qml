import QtQuick

Item {
    id: sidebar
    required property bool opened
    required property bool personal
    required property Component personalContent
    required property Component sharedContent
    implicitWidth: 408
    implicitHeight: 612
    clip: true
    visible: opened
    Loader {
        id: personalPage
        anchors.fill: parent
        // Retain the draft, retry and running transfer after first use.
        active: false
        visible: sidebar.personal
        sourceComponent: sidebar.personalContent
    }
    readonly property bool loadPersonal: opened && personal
    onLoadPersonalChanged: if (loadPersonal) personalPage.active = true
    Component.onCompleted: if (loadPersonal) personalPage.active = true
    Loader {
        anchors.fill: parent
        active: sidebar.opened && !sidebar.personal
        sourceComponent: sidebar.sharedContent
    }
}
