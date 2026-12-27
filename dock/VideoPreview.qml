import QtQuick
import QtQuick.Controls.Basic
import QtMultimedia
import Spaces.Transfer 1.0

Rectangle {
    id: viewer
    required property var files
    property bool compact: false
    readonly property var row: files.preview
    readonly property string family: files.desktop.fontFamily
    readonly property alias player: playback
    readonly property alias muted: sound.muted
    readonly property bool playing: playback.playbackState === MediaPlayer.PlayingState
    readonly property bool failed: !playback.source.toString() || playback.error !== MediaPlayer.NoError ||
        (playback.mediaStatus === MediaPlayer.LoadedMedia && !playback.hasVideo)
    readonly property bool tiny: height < 230
    property string still: ""
    color: "#181a19"; radius: compact ? 12 : 16
    objectName: "video-viewer"
    function stamp(ms: real): string {
        const seconds = Math.max(0, Math.floor(ms/1000));
        return Math.floor(seconds/60) + ":" + String(seconds%60).padStart(2, "0");
    }
    function toggle(): void {
        if (failed) return;
        if (playing) playback.pause();
        else {
            if (playback.mediaStatus === MediaPlayer.EndOfMedia) playback.position = 0;
            playback.play();
        }
    }
    function stop(): void { playback.stop(); playback.source = ""; }
    function load(): void {
        stop();
        if (!row?.video) return;
        still = files.posters.request(row);
        playback.source = handle.pin(row);
    }
    VideoHandle { id: handle }
    MediaPlayer {
        id: playback
        videoOutput: picture
        audioOutput: AudioOutput { id: sound }
    }
    property bool initialized: false
    Component.onCompleted: { initialized = true; load(); }
    Component.onDestruction: playback.stop()
    onVisibleChanged: if (initialized && !visible) playback.pause()
    onRowChanged: if (initialized) load()
    Connections {
        target: viewer.files.posters
        function onReady(key, url) { if (key === viewer.row?.poster) viewer.still = url; }
    }
    MouseArea { anchors.fill: parent; onWheel: event => event.accepted = true }
    component Control: ManagerButton {
        family: viewer.family
        width: 32; height: 32; centred: true; fill: "white"
        opacity: enabled ? 1 : 0.45
    }
    Rectangle {
        id: header
        width: parent.width; height: viewer.compact ? 40 : 48; radius: 12
        color: "#ededed"
        Control {
            x: 6; anchors.verticalCenter: parent.verticalCenter
            text: "×"; pixels: 20; Accessible.name: qsTr("Close video")
            onClicked: viewer.files.closePreview()
        }
        Text {
            x: 46; width: parent.width - 92; height: parent.height
            text: viewer.row?.name ?? ""; textFormat: Text.PlainText; elide: Text.ElideMiddle
            color: "#171717"; font.family: viewer.family; font.pixelSize: viewer.compact ? 13 : 16
            font.weight: Font.DemiBold; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        }
        Control {
            anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter
            vector: viewer.files.starred(viewer.row) ? "starred" : "star"
            Accessible.name: qsTr("Toggle favourite"); onClicked: viewer.files.request("star", viewer.row)
        }
    }
    Item {
        anchors { top: header.bottom; bottom: footer.top; left: parent.left; right: parent.right }
        VideoOutput { id: picture; anchors.fill: parent; fillMode: VideoOutput.PreserveAspectFit }
        Image {
            anchors.fill: parent; source: viewer.still; asynchronous: true; cache: false
            fillMode: Image.PreserveAspectFit; visible: !viewer.failed && playback.position === 0 && !viewer.playing
        }
        Text {
            anchors.centerIn: parent; width: parent.width - 32; horizontalAlignment: Text.AlignHCenter
            visible: viewer.failed; wrapMode: Text.Wrap; font.family: viewer.family; color: "white"
            text: qsTr("Can’t play this MP4. The file may be damaged or use an unsupported format.")
        }
        TapHandler { onTapped: viewer.toggle() }
        Control {
            visible: !viewer.tiny && !viewer.failed && !viewer.playing
            anchors.centerIn: parent
            width: 48; height: 48; text: "▶"; pixels: 19
            Accessible.name: qsTr("Play video")
            onClicked: viewer.toggle()
        }
    }
    Rectangle {
        id: footer
        anchors.bottom: parent.bottom; width: parent.width
        height: viewer.failed ? 0 : viewer.compact ? 40 : 48; visible: height > 0
        color: "#ededed"; radius: 12
        Control {
            objectName: "play-pause"
            x: 6; anchors.verticalCenter: parent.verticalCenter
            text: viewer.playing ? "Ⅱ" : "▶"; Accessible.name: viewer.playing ? qsTr("Pause") : qsTr("Play")
            onClicked: viewer.toggle()
        }
        Text {
            id: time
            x: 46; width: viewer.compact ? 40 : 98; height: parent.height
            verticalAlignment: Text.AlignVCenter; color: "#353736"; font.family: viewer.family; font.pixelSize: 13
            text: viewer.stamp(seek.pressed ? seek.value : playback.position) +
                (viewer.compact ? "" : "  /  " + viewer.stamp(playback.duration))
        }
        Slider {
            id: seek
            objectName: "scrub"
            x: time.x + time.width; width: Math.max(24, mute.x - x - 6); height: parent.height
            from: 0; to: Math.max(1, playback.duration)
            value: playback.position; enabled: playback.seekable
            Accessible.name: qsTr("Video position")
            onMoved: playback.position = Math.round(value)
            background: Rectangle {
                x: seek.leftPadding; y: (seek.height-height)/2; width: seek.availableWidth; height: 6
                radius: 3; color: "white"
                Rectangle { width: parent.width*seek.visualPosition; height: 6; radius: 3; color: "#727a73" }
            }
            handle: Rectangle {
                width: 18; height: 18; radius: 9; color: "white"; border.color: "#adb5ae"
                x: seek.leftPadding + (seek.availableWidth-width)*seek.visualPosition; y: (seek.height-height)/2
            }
        }
        Control {
            id: mute
            objectName: "mute"
            anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter
            width: 62; pixels: 12; enabled: playback.hasAudio
            text: !enabled ? qsTr("Silent") : sound.muted ? qsTr("Unmute") : qsTr("Mute")
            onClicked: sound.muted = !sound.muted
        }
    }
}
