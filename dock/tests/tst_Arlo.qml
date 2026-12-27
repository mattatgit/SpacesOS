import QtQuick
import QtTest
import ".."

Item {
    width: 928; height: 528

    QtObject {
        id: service
        property bool personal: true
        property bool immediate: false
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
            tasks = tasks.concat([{id: tasks.length + 1, request,
                result: immediate ? "Done" : "", state: immediate ? "completed" : "working"}]);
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
            service.immediate = false;
            service.cloud = false;
            service.matching = true;
            state.portrait = "";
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
            wait(240);
            compare(icon.frame, pose);
            verify(icon.visible && bot.opacity === 1);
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
            tryVerify(() => main.otherOpacity > 0 && main.otherOpacity < 1);
            compare(main.opacity, 1);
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
            tryCompare(main, "otherOpacity", 0);
            verify(icon.visible && bot.opacity === 1);
            compare(icon.frame, 0);
        }
        function test_realClickAndHomeBoundary() {
            const artwork = findChild(view, "bot-artwork");
            verify(artwork.visible);
            verify(artwork.source.toString().endsWith("assets/bot.png"));
            tryCompare(artwork, "status", Image.Ready);
            compare(artwork.width, 48);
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
            compare(service.draft, "xy");
        }
        function test_stationaryComposer_data() {
            const rows = [];
            for (const height of [56, 64, 72, 80])
                for (const photo of [false, true])
                    rows.push({tag: height + (photo ? "-photo" : "-fallback"), height, photo});
            return rows;
        }
        function test_stationaryComposer(data) {
            keyClick(Qt.Key_Escape);
            state.profile = data.height;
            state.continuousDock = true;
            if (data.photo) state.portrait = Qt.resolvedUrl("../assets/spaces.png");
            const icon = view.arloMotion;
            tryCompare(icon, "ready", true);
            const origin = icon.mapToItem(view, 0, 0);
            mouseClick(findChild(view, "bot"));
            const field = findChild(view, "arlo-field");
            tryVerify(() => field.activeFocus);
            const history = findChild(view, "arlo-history");
            compare(history.mapToItem(view, 0, 0), origin);
            compare(history.width, icon.width);
            compare(history.Accessible.name, "Arlo history and new conversation");
            compare(field.placeholderText, "Can Arlo help you?");
            compare(field.font.weight, Font.Normal);
            compare(field.placeholderTextColor, Qt.rgba(1, 1, 1, 0.6));
            const baseline = field.baselineOffset;
            keyClick(Qt.Key_A);
            compare(field.font.weight, Font.Medium);
            compare(field.color, Qt.rgba(1, 1, 1, 1));
            compare(field.baselineOffset, baseline);
            keyClick(Qt.Key_Return);
            const photo = findChild(view.requestTarget, "arlo-portrait");
            const fallback = findChild(photo, "arlo-user-fallback");
            tryCompare(fallback, "visible", !data.photo);
            compare(photo.mapToItem(view, photo.width / 2, 0).x, origin.x + icon.width / 2);
            let response = findChild(view.replyTarget, "arlo-reply-avatar");
            verify(photo.visible && !response.visible && history.visible);
            compare(view.requestTarget.dockY, -data.height - 16);
            service.tasks = [{id: 1, request: "a", state: "completed", result: "Done"}];
            response = findChild(view.replyTarget, "arlo-reply-avatar");
            verify(response.visible);
            compare(response.mapToItem(view, 0, 0).x, origin.x);
            compare(response.width, icon.width);
            compare(view.requestTarget.dockY, -2 * (data.height + 16));
            compare(view.arloMotion, icon);
            compare(icon.mapToItem(view, 0, 0), origin);
            mouseClick(history);
            tryVerify(() => !!view.activityTarget);
            keyClick(Qt.Key_H, Qt.ControlModifier);
            tryVerify(() => !view.activityTarget && field.activeFocus);
            keyClick(Qt.Key_N, Qt.ControlModifier);
            tryVerify(() => !view.requestTarget && field.activeFocus);
            keyClick(Qt.Key_Escape);
            compare(icon.mapToItem(view, 0, 0), origin);
        }

        function test_fastAndDelayed() {
            state.continuousDock = true;
            state.reducedMotion = false;
            const icon = view.arloMotion;
            const main = findChild(view, "mainDock");
            const bot = findChild(view, "bot");
            const origin = icon.mapToItem(view, 0, 0);
            service.immediate = true;
            keyClick(Qt.Key_A);
            keyClick(Qt.Key_Return);
            const thread = view.currentDock.conversation;
            tryVerify(() => thread.lift > 0);
            tryCompare(thread, "lift", 0);
            service.immediate = false;
            keyClick(Qt.Key_B);
            keyClick(Qt.Key_Return);
            tryCompare(thread, "lift", 0);
            compare(thread.rows.length, 3);
            verify(view.replyTarget.inlineStatus);
            service.tasks = [service.tasks[0], {id: 2, request: "b", state: "completed", result: "Done"}];
            tryVerify(() => thread.lift > 0);
            verify(!view.replyTarget.inlineStatus);
            verify(icon.visible && main.opacity === 1 && bot.opacity === 1);
            compare(icon.mapToItem(view, 0, 0), origin);
            state.reducedMotion = true;
            compare(thread.lift, 0);
        }

        function test_connectionHintsAndDraft() {
            const field = findChild(view, "arlo-field");
            service.online = false;
            compare(field.placeholderText, "Connecting to Arlo…");
            service.stopped = true;
            compare(field.placeholderText, "Arlo is offline");
            service.stopped = false;
            service.online = true;
            service.cloud = true;
            compare(field.placeholderText, "Ask Arlo");
            service.matching = false;
            compare(field.placeholderText, "Reconnect to reply");
            verify(field.readOnly && !field.localHint);
            service.cloud = false;
            keyClick(Qt.Key_Q);
            keyClick(Qt.Key_H, Qt.ControlModifier);
            keyClick(Qt.Key_H, Qt.ControlModifier);
            compare(field.text, "q");
            verify(field.activeFocus && !field.localHint);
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
            compare(view.requestTarget.dockY, -96);
            compare(view.replyTarget.dockY, 0);
            service.tasks = [{id: 1, request: "a", state: "completed", result: "Changed", canUndo: true}];
            compare(view.requestTarget.dockY, -192);
            compare(view.replyTarget.dockY, -96);
            keyClick(Qt.Key_B);
            for (const [height, width] of [[80,500],[72,462],[64,424],[56,384]]) {
                state.profile = height;
                for (const row of [view.currentDock, view.requestTarget, view.replyTarget]) {
                    compare(row.width, width);
                    compare(row.height, height);
                }
                compare(view.replyTarget.dockY, -height - 16);
                compare(field.text, "b");
                verify(field.activeFocus);
            }
            service.tasks = service.tasks.concat([{id: 2, request: "b", state: "completed", result: "Read"}]);
            verify(!findChild(view.replyTarget, "arlo-action").visible);
            const undo = findChild(view.currentDock.conversation.fromEnd(3), "arlo-action");
            compare(undo.text, "Undo");
            mouseClick(undo);
            compare(events.signalArguments[0][0], "undo");
            compare(events.signalArguments[0][1], 1);
        }
        function test_continuousConversation() {
            const thread = view.conversation;
            const turns = [];
            for (let i = 1; i <= 100; ++i)
                turns.push({id:i, request:"Question " + i, state:"completed", result:"Answer " + i});
            service.tasks = turns;
            compare(thread.rows.length, 200);
            verify(thread.delegates.count <= Math.ceil(thread.height / 96) + 2);
            compare(thread.scroll.contentY, thread.endY);
            compare(view.replyTarget.taskId, 100);
            keyClick(Qt.Key_PageUp);
            verify(!thread.following);
            const reading = thread.scroll.contentY;
            const index = thread.first;
            keyClick(Qt.Key_K);
            compare(thread.scroll.contentY, reading);
            compare(thread.first, index);
            keyClick(Qt.Key_Return);
            verify(thread.following && view.replyTarget.inlineStatus);
            compare(thread.rows.length, 201);
            keyClick(Qt.Key_Home, Qt.ControlModifier);
            compare(thread.scroll.contentY, 0);
            compare(thread.first, 0);
            const start = thread.delegates.itemAt(0);
            compare(start.message, "Question 1");
            const top = start.dockY;
            const part = {id:101, request:"k", state:"working", result:"First part"};
            service.tasks = turns.concat([part]);
            compare(thread.rows.length, 202);
            compare(start.dockY, top);
            service.tasks = turns.concat([Object.assign({}, part, {
                state:"completed", result:"A line of a long reply.\n".repeat(120)
            })]);
            compare(thread.rows.length, 202);
            compare(start.dockY, top);
            compare(thread.scroll.contentY, 0);
            verify(!thread.following && !view.replyTarget);
            keyClick(Qt.Key_End, Qt.ControlModifier);
            verify(thread.following);
            verify(view.replyTarget.height > thread.height);
            compare(view.replyTarget.dockY + view.replyTarget.height, -16);
            keyClick(Qt.Key_PageUp);
            verify(!thread.following);
            keyClick(Qt.Key_Escape);
            compare(thread.delegates.count, 0);
            state.activate("bot");
            compare(thread.lift, 0);
            compare(thread.scroll.contentY, thread.endY);
            compare(view.replyTarget.taskId, 101);
            service.personal = false;
            verify(!thread.visible && !thread.rows.length);
        }

        function test_readingAnchorAndHiddenRows() {
            const thread = view.conversation;
            const tasks = [];
            for (let i = 1; i <= 12; ++i)
                tasks.push({id:i, request:"Try " + i, state:"completed", result:"Done", canUndo:true});
            service.tasks = tasks;
            thread.seek(920);
            const at = thread.first;
            const slot = thread.delegates.itemAt(at % thread.delegates.count);
            const y = slot.dockY;
            const taskId = slot.taskId;
            service.tasks = [Object.assign({}, tasks[0], {
                result:"An earlier row changed height.\n".repeat(12)
            })].concat(tasks.slice(1), [{id:13, request:"Next", state:"working", result:""}]);
            compare(thread.first, at);
            compare(slot.taskId, taskId);
            compare(slot.dockY, y);
            compare(slot, thread.delegates.itemAt(at % thread.delegates.count));
            let clipped = 0;
            for (let i = 0; i < thread.delegates.count; ++i) {
                const row = thread.delegates.itemAt(i);
                if (!row.visible) {
                    verify(!row.enabled);
                    verify(!findChild(row, "arlo-action").enabled);
                    clipped++;
                }
            }
            verify(clipped > 0);
        }

        function test_preserveTaskActions() {
            const thread = view.conversation;
            const first = {id:41, request:"Adjust", state:"completed", result:"Adjusted", canUndo:true};
            const second = {id:44, request:"Check", state:"failed", result:"Unavailable"};
            service.tasks = [first, second];
            const earlier = thread.fromEnd(3);
            mouseClick(findChild(earlier, "arlo-action"));
            compare(Array.from(events.signalArguments[0]), ["undo", 41]);
            mouseClick(findChild(view.replyTarget, "arlo-action"));
            compare(Array.from(events.signalArguments[1]), ["retry", 44]);
            const button = findChild(earlier, "arlo-action");
            mousePress(button);
            service.tasks = [Object.assign({}, first, {id:51}), second];
            mouseRelease(button);
            compare(events.count, 2);
            service.tasks = [Object.assign({}, first, {canUndo:false}), second];
            thread.dispatch(41, false);
            compare(events.count, 2);
        }

        function test_singleRiseForStream() {
            state.reducedMotion = false;
            const thread = view.conversation;
            keyClick(Qt.Key_A);
            keyClick(Qt.Key_Return);
            tryCompare(thread, "lift", 0);
            const first = {id:1, request:"a", state:"working", result:"One"};
            service.tasks = [first];
            verify(thread.lift > 0);
            tryCompare(thread, "lift", 0);
            service.tasks = [Object.assign({}, first, {result:"One two"})];
            compare(thread.lift, 0);
            compare(view.replyTarget.message, "One two");
            service.tasks = [Object.assign({}, first, {result:"One two three", state:"completed"})];
            compare(thread.lift, 0);
            compare(thread.rows.length, 2);
            compare(view.requestTarget.dockY + view.requestTarget.height + thread.gap, view.replyTarget.dockY);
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
            compare(field.text, "c");
            keyClick(Qt.Key_Return);
            tryCompare(view.requestTarget, "dockY", -96);
            keyClick(Qt.Key_Escape);
            service.tasks = [{id: 1, request: "c", state: "failed", result: "No change"}];
            verify(!service.opened);
            verify(!field.activeFocus);
            compare(view.requestTarget, null);
            compare(view.activityTarget, null);
            state.activate("bot");
            compare(view.replyTarget.message, "No change");
            compare(field.text, "");
            keyClick(Qt.Key_H, Qt.ControlModifier);
            tryVerify(() => view.activityTarget !== null);
            service.personal = false;
            compare(view.activityTarget, null);
            compare(view.replyTarget, null);
        }
    }
}
