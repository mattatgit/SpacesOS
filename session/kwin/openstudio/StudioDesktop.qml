import QtQuick
import Quickshell
import Quickshell.Io

Board {
    id: scene
    seat: "iris"
    desktop: true
    topInset: parent?.topInset ?? 48
    bottomInset: (parent?.edgeInset ?? 8) + (parent?.dockHeight ?? 64)
    stripInset: (parent?.edgeInset ?? 8) + ((parent?.dockHeight ?? 64) - 46) / 2
    rightInset: parent?.rightInset ?? 0
    reduced: parent?.reduce ?? false
    visible: link.ready

    Loader {
        active: Quickshell.env("SPACES_CHECK") === "--check-open-studio-desktop"
        sourceComponent: IpcHandler {
            target: "canvas"
            function inspect(): string {
                return JSON.stringify({ready:scene.link.ready, visible:scene.visible, peer:scene.link.peer,
                    camera:scene.camera.current(), travel:scene.camera.travelling, following:scene.camera.following,
                    marker:[scene.marker.x,scene.marker.y,scene.marker.visible,scene.marker.pinned],
                    strip:[scene.strip.x,scene.strip.y,scene.strip.width,scene.strip.height],
                    left:scene.camera.left,top:scene.camera.top,objects:scene.link.objects,
                    design:scene.link.design, drag:scene.dragId, person:scene.personOpen,
                    focus:scene.Window.activeFocusItem?.objectName ?? ""});
            }
        }
    }
}
