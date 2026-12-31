// SPDX-License-Identifier: GPL-2.0-or-later
import QtQuick
import QtCore
import org.kde.plasma.private.sessions
import org.kde.plasma.private.keyboardindicator as KeyboardIndicator

Item {
    id: screen
    // KScreenLocker sets both properties. It owns the black window underneath
    // the wallpaper and verifies authentication independently on Qt.quit().
    property bool locked: true
    property bool viewVisible: false
    readonly property bool spacesEscapeToCard: true
    readonly property bool reduced: appearance.reducedMotion
    readonly property bool solid: !wallpaper || wallpaper.space === "plain" || GraphicsInfo.api === GraphicsInfo.Software
    readonly property string family: tight.status === FontLoader.Ready ? tight.name : "sans-serif"
    property date now: new Date()
    property bool revealed: false
    property bool prompt: false
    property bool submitted: false
    property bool rejected: false

    FontLoader { id: tight; source: "InterTight.ttf" }
    Settings {
        id: appearance
        location: StandardPaths.writableLocation(StandardPaths.ConfigLocation) + "/spaces-appearance.ini"
        property bool reducedMotion: false
        property int clockFormat: 12
    }
    KeyboardIndicator.KeyState { id: caps; key: Qt.Key_CapsLock }
    SessionManagement { onAboutToSuspend: screen.dismiss() }

    function dismiss(): void {
        card.clear();
        rejected = false;
        revealed = false;
        card.focusField();
    }
    function reveal(): void {
        revealed = true;
        card.focusField();
    }
    function submit(): void {
        if (!revealed || !prompt || submitted || authenticator.busy
                || authenticator.inPasswordDelay || !card.hasText) return;
        submitted = true;
        rejected = false;
        prompt = false;
        card.answer(authenticator);
    }
    function reject(): void {
        if (!submitted || rejected || !revealed) return;
        card.clear();
        rejected = true;
        card.reject();
    }
    Connections {
        target: authenticator
        function onPromptForSecretChanged() {
            if (!authenticator.hadPrompt || authenticator.busy) return;
            screen.prompt = true;
            screen.submitted = false;
            card.focusField();
        }
        function onLoginFailedDelayStarted(kind) {
            if (kind === 0) screen.reject();
        }
        function onFailed(kind) {
            if (kind !== 0) return;
            screen.reject();
            screen.prompt = false;
            authenticator.startAuthenticating();
        }
        function onSucceeded() {
            if (!screen.submitted || !authenticator.unlocked || !authenticator.hadPrompt) return;
            card.clear();
            authenticator.stopAuthenticating();
            Qt.quit();
        }
    }
    // The worker can become ready after view creation. Only request a
    // conversation, never store or resubmit an answer on a later prompt.
    Timer {
        interval: 1000; repeat: true
        running: screen.viewVisible && !screen.prompt && !authenticator.unlocked
        onTriggered: if (!authenticator.busy && !authenticator.inPasswordDelay)
            authenticator.startAuthenticating()
    }
    Timer {
        interval: 1000; repeat: true; running: screen.viewVisible
        onTriggered: {
            const next = new Date();
            if (Math.floor(next.getTime() / 60000) !== Math.floor(screen.now.getTime() / 60000))
                screen.now = next;
        }
    }

    Rectangle {
        anchors.fill: parent
        visible: !!wallpaper?.landscape
        gradient: Gradient {
            GradientStop { position: 0; color: "transparent" }
            GradientStop { position: 0.16; color: "#9c000000" }
            GradientStop { position: 0.27; color: "#9c000000" }
            GradientStop { position: 0.38; color: "transparent" }
        }
    }
    Loader {
        x: parent.width - 56; y: 13
        width: 24; height: 24
        source: "LockBattery.qml"
    }
    Item {
        width: parent.width
        y: Math.round(parent.height * 0.25)
        scale: Math.min(1, screen.height / 760, screen.width / 360)
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: -Math.max(72, screen.height * 0.062)
            color: "white"; font.family: screen.family; font.pixelSize: 32
            text: Qt.formatDate(screen.now, "ddd d MMM")
        }
        Text {
            anchors.centerIn: parent
            color: "white"; font.family: screen.family; font.pixelSize: 96
            font.weight: Font.Medium
            font.variableAxes: ({ "wght": 500 })
            text: appearance.clockFormat === 24 ? Qt.formatTime(screen.now, "HH:mm")
                : (screen.now.getHours() % 12 || 12) + Qt.formatTime(screen.now, ":mm")
        }
    }
    PasswordCard {
        id: card
        anchors.horizontalCenter: parent.horizontalCenter
        y: Math.round(Math.max(parent.height * 0.52, parent.height * 0.25 + 166) - height / 2)
        family: screen.family
        revealed: screen.revealed
        reduced: screen.reduced
        solid: screen.solid
        caps: caps.locked
        blocked: screen.submitted
        rejected: screen.rejected
        artwork: wallpaper
        onEdited: {
            screen.rejected = false;
            screen.revealed = true;
        }
        onDismissed: screen.dismiss()
        onAccepted: screen.submit()
    }
    TapHandler {
        acceptedButtons: Qt.AllButtons
        onTapped: screen.reveal()
    }
    onViewVisibleChanged: {
        if (!viewVisible) return;
        // A replacement panel can miss the original prompt signal. Only
        // adopt a live request. The new field starts empty and still
        // requires an explicit submission.
        if (!submitted && !authenticator.unlocked && authenticator.hasPendingSecretPrompt())
            prompt = true;
        card.focusField();
    }
}
