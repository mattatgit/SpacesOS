import QtQuick
import QtCore
import org.kde.plasma.plasmoid

WallpaperItem {
    id: backdrop

    // Paint an opaque base even on the first frame and on decode failure.
    Rectangle { anchors.fill: parent; color: "black" }
    Settings {
        id: selection
        location: StandardPaths.writableLocation(StandardPaths.ConfigLocation) + "/spaces-study.ini"
        property string study: "off"
    }
    readonly property string space: configuration?.Space ?? "plain"
    readonly property string study: selection.study
    readonly property bool landscape: ["range", "pulse", "drift"].includes(study)
    Image {
        id: still
        anchors.fill: parent
        source: backdrop.landscape ? backdrop.study + ".png"
            : ["home", "ithos"].includes(backdrop.space) ? backdrop.space + ".png" : ""
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
    }
    Loader {
        anchors.fill: parent
        asynchronous: true
        active: still.status === Image.Ready && ["range", "drift"].includes(backdrop.study)
            && GraphicsInfo.api !== GraphicsInfo.Software
        source: "Motion.qml"
    }
}
