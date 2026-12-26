import QtQuick
import org.kde.plasma.plasmoid

WallpaperItem {
    id: backdrop

    // Paint an opaque base even on the first frame and on decode failure.
    Rectangle { anchors.fill: parent; color: "#242725" }
    Image {
        anchors.fill: parent
        readonly property string space: backdrop.configuration?.Space ?? "plain"
        source: space === "home" || space === "ithos" ? space + ".png" : ""
        fillMode: Image.PreserveAspectCrop
        asynchronous: false
    }
}
