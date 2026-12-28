import QtQml

// A ticket is feedback only. Real windows and the Wormhole receiver remain
// the only sources of running marks, temporary entries and window actions.
QtObject {
    id: launches
    required property DockState dockState
    property int serial: 0
    property var active: []
    readonly property string space: dockState.navigation.activeSpace.id

    function pending(app: string): bool {
        return active.some(t => t.app === app && t.space === space);
    }
    function begin(app: string, owner = "") {
        if (!dockState.continuousDock || !dockState.personalTools || dockState.runningMark(app)
            || pending(app) || !dockState.applications.some(a => a.id === app)) return 0;
        const ticket = expiry.createObject(launches, {app, space, owner, serial: ++serial});
        active = active.concat([ticket]);
        return ticket.serial;
    }
    function finish(serial: int): void {
        const ticket = active.find(t => t.serial === serial);
        if (!ticket) return;
        active = active.filter(t => t !== ticket);
        ticket.stop();
        ticket.destroy();
    }
    function clear(owner = ""): void {
        for (const ticket of active)
            if (!owner || ticket.owner === owner) finish(ticket.serial);
    }
    // Allow the indicator to observe the running edge before retiring its
    // ticket. Re-check on return to a Space even if its window list is empty.
    function reconcile(): void {
        for (const ticket of active)
            if (ticket.space === space && dockState.runningMark(ticket.app)) finish(ticket.serial);
    }
    onSpaceChanged: Qt.callLater(reconcile)
    readonly property Connections marks: Connections {
        target: launches.dockState
        function onHomeWindowIdsChanged() { Qt.callLater(launches.reconcile); }
        function onLoginWindowIdsChanged() { Qt.callLater(launches.reconcile); }
        function onWormholeRunningChanged() { Qt.callLater(launches.reconcile); }
        function onStudioRunningChanged() { Qt.callLater(launches.reconcile); }
        function onChatRunningChanged() { Qt.callLater(launches.reconcile); }
        function onPersonalToolsChanged() { Qt.callLater(launches.reconcile); }
    }
    readonly property Component expiry: Component {
        Timer {
            required property string app
            required property string owner
            required property string space
            required property int serial
            running: true
            interval: 15000
            onTriggered: launches.finish(serial)
        }
    }
}
