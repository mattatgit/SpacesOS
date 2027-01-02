import QtQml
import "DockProfiles.js" as DockProfiles

QtObject {
    id: state

    property var windowController: null
    property var arlo: null
    property var materials: null
    property string arloUnavailable: qsTr("Switch to Home to use Arlo")
    property string arloFamily: "sans-serif"
    property url portrait: ""
    property bool reducedMotion: false
    readonly property bool arloOpen: !!arlo?.opened && !!arlo?.personal
    property int profile: 64
    property bool binFull: true
    property bool spacesOpen: false
    property bool toolsOpen: false
    property bool continuousDock: false
    // Visibility, keyboard navigation and the compositor seat have distinct lifetimes.
    property bool toolsNavigating: false
    function yieldTools(): void {
        if (continuousDock) toolsNavigating = false;
    }
    property bool personalTools: true
    property bool canBrowseFiles: personalTools
    property var pinEditor: null
    property var applications: []
    property var homeWindowIds: []
    property var loginWindowIds: []
    property bool studioRunning: false
    property bool chatRunning: false
    property bool wormholeRunning: false
    readonly property DockLaunches launches: DockLaunches { dockState: state }
    function runningMark(id: string): bool {
        return hasWindow(id) || (personalTools && id === "org.spacesos.filedrop" && wormholeRunning);
    }
    function hasWindow(id: string): bool {
        if (personalTools && id && loginWindowIds.includes(id)) return true;
        if (id === "org.spacesos.Materials") return personalTools && studioRunning;
        if (id === "chatgpt") return personalTools && chatRunning;
        return personalTools && !!id && homeWindowIds.includes(id);
    }
    readonly property bool subDockOpen: spacesOpen || toolsOpen
    onSpacesOpenChanged: if (spacesOpen) toolsOpen = false
    onToolsOpenChanged: {
        toolsNavigating = toolsOpen;
        if (toolsOpen) spacesOpen = false;
    }
    readonly property SpaceNavigation navigation: SpaceNavigation {}

    signal applicationRequested(string desktopId)
    signal quitRequested(string desktopId)
    signal runningRequested(string desktopId)
    signal appsRequested()
    signal filesRequested()
    signal peopleRequested()
    signal settingsRequested()
    // Only a drag initiated by a live Overview card may remove a placement.
    property string overviewDrag: ""
    signal removePlacement(string section)
    signal createSpaceRequested()

    function setProfile(height: int): bool {
        if (!DockProfiles.supportsHeight(height))
            return false;

        if (state.arlo) return state.arlo.send("resize", {height}) !== 0;
        state.profile = height;
        return true;
    }

    function activate(id: string): void {
        switch (id) {
        case "bot":
            // Dismissal releases the keyboard. Only New changes the selected thread.
            if (arlo?.personal && !arlo.opened) arlo.opened = true;
            break;
        case "spaces":
            if (arlo) arlo.opened = false;
            state.spacesOpen = true;
            break;
        case "people":
            state.peopleRequested();
            break;
        case "settings":
            state.settingsRequested();
            break;
        case "tools":
            state.toolsOpen = state.personalTools;
            break;
        case "bin":
            state.binFull = !state.binFull;
            break;
        case "files":
            state.filesRequested();
            break;
        }
    }
}
