import QtQuick
import QtTest
import ".."

Item {
    width: 928; height: 528

    QtObject {
        id: service
        property bool personal: true
        property bool opened: false
        property bool online: true
        property bool cloud: false
        property bool connected: false
        property bool matching: true
        property bool stopped: false
        property int threadId: 7
        property string draft: ""
        property string error: ""
        property var tasks: []
        property var threads: []
        function selectConversation(id) {
            if (!id) { tasks = []; draft = ""; }
        }
        readonly property var latest: tasks.length ? tasks[tasks.length - 1] : null
        readonly property bool busy: latest?.state === "working"
        signal command(string action, int id)
        function edit(text) { draft = text; }
        function ask() {
            const request = draft;
            draft = "";
            tasks = tasks.concat([{id: tasks.length + 1, request, result: "", state: "working"}]);
        }
        function send(action, data) { command(action, data?.id ?? 0); }
    }
    DockState { id: state; arlo: service; reducedMotion: true }
    DockView { id: view; anchors.fill: parent; dockState: state }
    SignalSpy { id: events; target: service; signalName: "command" }

    TestCase {
        name: "ArloDock"
        when: windowShown
        function init() {
            service.opened = false;
            service.personal = true;
            service.online = true;
            service.stopped = false;
            service.error = "";
            service.tasks = [];
            service.draft = "";
            events.clear();
            state.profile = 80;
            state.reducedMotion = true;
            state.activate("bot");
            tryVerify(() => findChild(view, "arlo-field").activeFocus);
        }
        function test_primaryDockWrapAndEscape() {
            keyClick(Qt.Key_Escape);
            const full = state.binFull;
            view.step(-1);
            compare(view.stepId, "bin");
            compare(state.binFull, full);
            view.step(1);
            verify(state.arloOpen);
            view.step(1);
            verify(state.spacesOpen);
            view.step(1);
            compare(view.stepId, "people");
            verify(!state.subDockOpen);
            view.step(1);
            verify(state.toolsOpen);
            keyClick(Qt.Key_Escape);
            tryVerify(() => !state.subDockOpen && !view.stepping);
            view.step(1);
            view.step(-1);
            compare(view.stepId, "bin");
            compare(state.binFull, full);
            keyClick(Qt.Key_Escape);
            tryVerify(() => !view.stepping);
        }
        function cleanup() { state.continuousDock = false; }

        function test_motionDoesNotOwnInput() {
            keyClick(Qt.Key_Escape);
            const bot = findChild(view, "bot");
            state.reducedMotion = false;
            state.continuousDock = true;
            mouseClick(bot);
            tryVerify(() => findChild(view, "arlo-field").activeFocus);
            keyClick(Qt.Key_Escape);
            const icon = view.arloMotion;
            tryCompare(icon, "ready", true);
            mouseMove(view, 5, 5);
            mouseMove(bot, 10, 10);
            tryVerify(() => icon.frame > 0 && icon.moving);
            mouseClick(bot, 10, 10);
            verify(service.opened && !icon.moving && icon.frame > 0);
            const pose = icon.frame;
            wait(60);
            compare(icon.frame, pose);
            tryCompare(icon, "frame", 0);
            tryVerify(() => findChild(view, "arlo-field").activeFocus);
            keyClick(Qt.Key_Escape);
            service.personal = false;
            mouseMove(view, 5, 5);
            mouseMove(bot, 10, 10);
            wait(150);
            verify(!icon.frame && !icon.moving && !icon.pending);
            mouseClick(bot);
            verify(!service.opened);
        }

        function test_arloOutgoingPose() {
            keyClick(Qt.Key_Escape);
            state.continuousDock = true;
            state.reducedMotion = false;
            const bot = findChild(view, "bot");
            const main = findChild(view, "mainDock");
            const icon = view.arloMotion;
            tryCompare(icon, "ready", true);
            mouseMove(view, 5, 5);
            mouseMove(bot, 10, 10);
            tryVerify(() => icon.frame === 17 && !icon.moving);
            bot.forceActiveFocus(Qt.TabFocusReason);
            keyClick(Qt.Key_Return);
            verify(service.opened && !icon.moving && icon.frame === 17);
            tryVerify(() => main.opacity > 0 && main.opacity < 1);
            service.opened = false;
            compare(icon.frame, 17);
            tryVerify(() => icon.frame > 0 && icon.frame < 17);
            tryCompare(icon, "frame", 0);
            wait(240);
            verify(!icon.pending && !icon.moving && !icon.frame);
            mouseMove(view, 5, 5);
            mouseMove(bot, 10, 10);
            verify(icon.pending);
            mouseClick(bot, 10, 10);
            verify(service.opened && !icon.frame && !icon.pending);
            tryCompare(main, "opacity", 0);
            compare(icon.frame, 0);
        }
        function test_realClickAndHomeBoundary() {
            const fallback = findChild(view.currentDock, "arlo-fallback");
            verify(fallback.visible);
            verify(fallback.source.toString().endsWith("assets/bot.png"));
            tryCompare(fallback, "status", Image.Ready);
            compare(fallback.width, 48);
            keyClick(Qt.Key_Escape);
            const bot = findChild(view, "bot");
            service.personal = false;
            mouseClick(bot);
            verify(!service.opened);
            compare(bot.notice, state.arloUnavailable);
            service.personal = true;
            mouseClick(bot);
            tryVerify(() => findChild(view, "arlo-field").activeFocus);
            keyClick(Qt.Key_X);
            keyClick(Qt.Key_Escape);
            mouseClick(bot);
            tryVerify(() => findChild(view, "arlo-field").activeFocus);
            keyClick(Qt.Key_Y);
            compare(service.draft, "y");
        }
        function test_serviceRecovery() {
            service.online = false;
            service.stopped = true;
            service.error = "Reconnect";
            tryVerify(() => view.activityTarget !== null);
            service.stopped = false;
            service.online = true;
            service.draft = "restored";
            service.error = "";
            tryVerify(() => view.activityTarget === null);
            keyClick(Qt.Key_Z);
            compare(service.draft, "restoredz");
        }
        function test_resizeAndFollowup() {
            const field = findChild(view, "arlo-field");
            keyClick(Qt.Key_A);
            keyClick(Qt.Key_Return);
            compare(service.latest.request, "a");
            compare(view.requestTarget.y, -96);
            compare(view.replyTarget.y, 0);
            service.tasks = [{id: 1, request: "a", state: "completed", result: "Changed", canUndo: true}];
            compare(view.requestTarget.y, -192);
            compare(view.replyTarget.y, -96);
            keyClick(Qt.Key_B);
            for (const [height, width] of [[80,500],[72,462],[64,424],[56,384]]) {
                state.profile = height;
                for (const row of [view.currentDock, view.requestTarget, view.replyTarget]) {
                    compare(row.width, width);
                    compare(row.height, height);
                }
                compare(view.replyTarget.y, -height - 16);
                compare(field.text, "b");
                verify(field.activeFocus);
            }
            service.tasks = service.tasks.concat([{id: 2, request: "b", state: "completed", result: "Read"}]);
            const undo = findChild(view.replyTarget, "arlo-action");
            compare(undo.text, "Undo");
            mouseClick(undo);
            compare(events.signalArguments[0][0], "undo");
            compare(events.signalArguments[0][1], 1);
        }
        function test_escapeFromReply() {
            verify(!findChild(view, "arlo-mode").visible);
            service.tasks = [{id: 1, request: "Tools", result: "Apps", scope: "home/tools", state: "completed"}];
            const control = findChild(view.replyTarget, "arlo-secondary");
            control.forceActiveFocus(Qt.TabFocusReason);
            keyClick(Qt.Key_Escape);
            tryVerify(() => !service.opened);
            compare(service.tasks.length, 1);
            verify(!view.replyTarget);
        }
        function test_escapeAndLateResult() {
            state.reducedMotion = false;
            keyClick(Qt.Key_C);
            keyClick(Qt.Key_Escape);
            verify(!service.opened);
            compare(service.draft, "c");
            state.activate("bot");
            const field = findChild(view, "arlo-field");
            tryVerify(() => field.activeFocus);
            compare(field.text, "");
            keyClick(Qt.Key_C);
            keyClick(Qt.Key_Return);
            tryCompare(view.requestTarget, "y", -96);
            keyClick(Qt.Key_Escape);
            service.tasks = [{id: 1, request: "c", state: "failed", result: "No change"}];
            verify(!service.opened);
            verify(!field.activeFocus);
            compare(view.requestTarget, null);
            compare(view.activityTarget, null);
            state.activate("bot");
            compare(view.replyTarget, null);
            compare(field.text, "");
            keyClick(Qt.Key_H, Qt.ControlModifier);
            tryVerify(() => view.activityTarget !== null);
            service.personal = false;
            compare(view.activityTarget, null);
            compare(view.replyTarget, null);
        }
    }
}
