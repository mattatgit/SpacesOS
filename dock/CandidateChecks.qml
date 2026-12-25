import QtQuick
import Quickshell
import Quickshell.Io

Item {
    required property DesktopState stateRef
    required property var barRef
    required property var menu
    required property var viewRef
    IpcHandler {
        target: "candidate"
        function call(line: string): string {
            const command = JSON.parse(line);
            const a = stateRef.arlo;
            const b = stateRef.compositor;
            switch (command.op) {
            case "status": break;
            case "launch": b.launch(command.app,command.delay || 0); break;
            case "switch": stateRef.navigation.select(command.space); break;
            case "timestamp": menu.invoke("timestamp"); break;
            case "height": stateRef.setProfile(command.value); break;
            case "compose": stateRef.activate("bot"); a.selectConversation(0,true); break;
            case "ask": a.edit("Describe the river."); a.ask(); break;
            case "cancel": if (a.busy) a.send("cancel",{id:a.latest.id}); break;
            case "dismiss": a.opened=false; break;
            default: b.dispatch(command);
            }
            return JSON.stringify({state:b.snapshot, marks:stateRef.homeWindowIds, mark:barRef.showingMenu, edit:barRef.editCentre, connected:a.connected,menus:menu.menus, personal:stateRef.personal, open:stateRef.arloOpen,
                thread:a.threadId, cloud:a.cloud, tasks:a.tasks.length, busy:a.busy, status:a.latest?.state || "",
                height:stateRef.profile, width:viewRef.width, sub:stateRef.subDockOpen});
        }
    }
}
