// This optional module can fail without taking down the backing or input.
import QtQuick
import SpacesLandscape 1.0

Landscape {
    opacity: live ? 1 : 0
    Behavior on opacity {
        enabled: live && !carried
        NumberAnimation { duration: 320; easing.type: Easing.OutCubic }
    }
}
