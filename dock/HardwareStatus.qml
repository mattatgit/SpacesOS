import QtQuick
import Quickshell.Services.Pipewire
import Quickshell.Services.UPower

// Instantiated only by the local login. No network/device lists or worker.
Item {
    id: status
    readonly property var sink: Pipewire.defaultAudioSink
    PwObjectTracker { objects: status.sink ? [status.sink] : [] }
    readonly property var battery: UPower.displayDevice
    readonly property int volume: sink?.audio && sink.ready ? Math.round(sink.audio.volume * 100) : -1
    readonly property bool muted: !!sink?.audio?.muted
    readonly property real charge: battery?.ready && battery.isPresent && Number.isFinite(battery.percentage)
        && battery.percentage >= 0 ? Math.min(100, battery.percentage * 100) : -1
    readonly property bool full: battery?.state === UPowerDeviceState.FullyCharged
    readonly property bool charging: battery?.state === UPowerDeviceState.Charging
}
