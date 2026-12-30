import QtQuick
import Quickshell
import Quickshell.Io

Board {
    id: scene
    seat: Quickshell.env("SPACES_CORE_SEAT") || "iris"
    desktop: true
    topInset: parent?.topInset ?? 48
    bottomInset: (parent?.edgeInset ?? 8) + (parent?.dockHeight ?? 64)
    stripInset: (parent?.edgeInset ?? 8) + ((parent?.dockHeight ?? 64) - 46) / 2
    reduced: parent?.reduce ?? false
    visible: link.ready || link.core
    enabled: link.ready

    Timer {
        id: connecting
        interval: 250
        running: scene.link.core && !scene.link.ready
        onTriggered: statusBox.waited = true
    }
    Rectangle {
        id: statusBox
        property bool waited: false
        anchors.centerIn: parent
        visible: scene.link.core && !scene.link.ready && scene.link.reason !== "home"
            && (waited || scene.link.reason === "membership_ended")
        width: status.width + 48; height: 54; radius: 18
        color: "#ec1d2222"
        z: 30
        Text {
            id: status
            anchors.centerIn: parent
            text: ["membership_ended", "device_revoked"].includes(scene.link.reason)
                ? "Access to Ithos Studio has ended. Choose Home in the dock."
                : "Connecting to Ithos Studio…"
            color: "white"; font.family: "Inter Tight"; font.pixelSize: 16
        }
    }

    Loader {
        active: ["--check-open-studio-desktop", "--check-open-studio-core", "--check-open-studio-network"].includes(Quickshell.env("SPACES_CHECK"))
        sourceComponent: IpcHandler {
            target: "canvas"
            function inspect(): string {
                return JSON.stringify({ready:scene.link.ready, visible:scene.visible, peer:scene.link.peer,
                    role:scene.link.role, reason:scene.link.reason, seat:scene.seat, holds:scene.link.holds,
                    preview:scene.previewTone, peerName:scene.peerName, presence:scene.link.presenceId,
                    identity:scene.link.personId, name:scene.link.personName, peerIdentity:scene.link.peerPersonId,
                    draft:scene.Window.activeFocusItem?.objectName === "sleeve-title" ? scene.Window.activeFocusItem.text : "",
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
