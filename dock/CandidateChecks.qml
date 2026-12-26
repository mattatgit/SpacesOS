import QtQuick
import Quickshell
import Quickshell.Io

Item {
    property string backdrop: ""
    required property DesktopState stateRef
    required property var barRef
    required property var menu
    required property var viewRef
    readonly property var study: viewRef.settingsMotion
    readonly property var bot: viewRef.arloMotion
    property var poses: []
    property int swaps: 0
    property bool sampling: false
    Connections {
        target: bot
        function onFrameChanged(): void {
            if (sampling && poses.length < 512) poses.push([Date.now(), bot.frame]);
        }
    }
    Connections {
        target: sampling && stateRef.motionReview ? viewRef.Window.window : null
        function onFrameSwapped(): void { swaps++; }
    }
    property var samples: []
    Connections {
        target: study
        function onTravelChanged(): void {
            if (sampling && samples.length < 512) samples.push([Date.now(), study.travel]);
        }
    }
    IpcHandler {
        target: "candidate"
        function call(line: string): string {
            const command = JSON.parse(line);
            const a = stateRef.arlo;
            const b = stateRef.compositor;
            const m = stateRef.library;
            switch (command.op) {
            case "backdrop": backdrop = command.color; break;
            case "editor": m.editorOpen = !m.editorOpen; break;
            case "choose": m.choose(command.role); break;
            case "edit": m.edit(command.field,command.value); break;
            case "preview": m.preview = command.mode; break;
            case "lighter": m.lighter(); break;
            case "compare": m.compare = !m.compare; break;
            case "appearance": m.appearance = command.value; break;
            case "revert": m.revert(); break;
            case "reset": m.resetRole(); break;
            case "name": m.preset = command.name; break;
            case "preset": m.request(command.action,command.name); break;
            case "status": break;
            case "running": stateRef.runningRequested(command.app); break;
            case "sample": samples = []; poses = []; swaps = 0; sampling = true; break;
            case "iconSamples":
                sampling = false;
                return JSON.stringify({arlo:poses, settings:samples, swaps:swaps});
            case "samples": sampling = false; return JSON.stringify(samples);
            case "reduced": stateRef.reducedMotion = command.value; break;
            case "launch": b.launch(command.app,command.delay || 0); break;
            case "switch": stateRef.navigation.select(command.space); break;
            case "timestamp": menu.invoke("timestamp"); break;
            case "height": stateRef.setProfile(command.value); break;
            case "resume": m.role="arlo"; a.opened=true; break;
            case "compose": stateRef.activate("bot"); a.selectConversation(0,true); break;
            case "ask": a.edit(command.follow ? "What crossed the bridge?" : "Describe the river."); a.ask(); break;
            case "cancel": if (a.busy) a.send("cancel",{id:a.latest.id}); break;
            case "dismiss": a.opened=false; break;
            default: b.dispatch(command);
            }
            return JSON.stringify({state:b.snapshot,
                keyTarget:viewRef.Window.window?.activeFocusItem?.objectName ?? "", manager:stateRef.managerMode, preview:!!stateRef.files.preview, count:stateRef.files.snapshot.entries?.length ?? 0,
                recent:stateRef.files.snapshot.recent?.length ?? 0,
                shared:stateRef.files.snapshot.shared?.length ?? 0,
                places:stateRef.files.places.length,
                settingsMenu:barRef.showingSettings,
                mode:stateRef.iconMode, comparing:barRef.comparing, compareX:barRef.compareX,
                background:stateRef.reviewBackdrop,
                botFrame:bot?.frame ?? -1, botReady:!!bot?.ready, botMoving:!!bot?.moving,
                switchFrame:study?.frame ?? -1,
                studyReady:!!study?.ready, travel:study?.travel ?? -1, gliding:!!study?.moving,
                navigating:stateRef.toolsNavigating, moving:viewRef.changing,
                glass:viewRef.glassTarget.width, anchor:viewRef.height-viewRef.glassTarget.y-viewRef.glassTarget.height,
                tools:stateRef.toolsOpen, pins:stateRef.applications.map(x => x.id), step:viewRef.stepId,
                sidebar:stateRef.sidebarOpen, controls:stateRef.quickOpen,
                reading:stateRef.controls.volume, marks:stateRef.homeWindowIds, editor:m.editorOpen, ready:!!m.draft, key:m.key,
                edited:m.dirty, opacity:m.selected?.opacity, live:m.live, radius:m.selected?.radius,
                waiting:m.pending, preset:m.preset, replacement:m.replacement?.name ?? "", saved:m.saved?.roles[m.key]?.opacity, notice:m.notice, names:m.names, compare:m.compare, mark:barRef.showingMenu, edit:barRef.editCentre, connected:a.connected,menus:menu.menus, personal:stateRef.personal, open:stateRef.arloOpen,
                last:a.latest?.id ?? 0, thread:a.threadId, cloud:a.cloud, tasks:a.tasks.length, busy:a.busy, status:a.latest?.state || "",
                height:stateRef.profile, width:viewRef.width, sub:stateRef.subDockOpen});
        }
    }
}
