import QtQuick
import QtQuick.Controls.Basic

Flickable {
    id: nav
    required property LocalFolder files
    clip: true; contentHeight: column.implicitHeight; boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollBar { width: 5 }
    component Entry: ManagerButton {
        family: nav.files.desktop.fontFamily
        width: nav.width - 6; height: 38
    }
    Column {
        id: column
        width: parent.width; spacing: 5
        Repeater {
            model: ["Overview","Recent","Shared","Favourites","All files","Spaces"]
            Entry {
                required property string modelData
                text: modelData === "Recent" ? qsTr("Recents") : modelData
                selected: nav.files.section === modelData && !nav.files.searching
                vector: ({Overview:"overview", Recent:"recents", Shared:"shared", Favourites:"favourites"})[modelData] || ""
                glyph: modelData === "All files" ? "all-files" : ""
                onClicked: nav.files.select(modelData)
            }
        }
        Entry { text: qsTr("Locations"); enabled: false; selected: true; fill: "transparent" }
        Repeater {
            model: nav.files.places
            Entry {
                required property var modelData
                text: modelData.name
                selected: nav.files.section === "All files" && nav.files.location === "home" && nav.files.path === modelData.id
                onClicked: nav.files.visit(modelData.id,"home")
            }
        }
        Entry { text: qsTr("Favourites"); visible: nav.files.favourites.length > 0; enabled: false; selected: true; fill: "transparent" }
        Repeater {
            model: nav.files.favourites
            Entry {
                required property var modelData
                text: modelData.name
                itemArt: modelData.image || nav.files.artwork(modelData)
                onClicked: nav.files.choose(modelData, "Favourites")
            }
        }
    }
}
