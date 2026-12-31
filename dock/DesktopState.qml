import QtQuick
import QtCore
import Quickshell

DockState {
    id: desktop
    property var recentIds: []
    function remember(id: string): void {
        recentIds = [id].concat(recentIds.filter(old => old !== id));
        preferences.setValue("recents", JSON.stringify(recentIds));
    }
    property bool independent: false
    readonly property bool kwin: independent && Quickshell.env("SPACES_KWIN") === "1"
    readonly property bool kwinLogin: kwin && loginSession
    // The login supervisor pins the internal connector before starting Qt.
    // An external-only replacement also has a screen count of one.
    readonly property var approvedScreen: {
        if (!kwin || Quickshell.screens.length !== 1) return null;
        const screen = Quickshell.screens[0];
        if (!screen?.name || (kwinLogin && screen.name !== Quickshell.env("SPACES_KWIN_PANEL"))) return null;
        return screen;
    }
    readonly property bool oneOutput: !kwinLogin || !!approvedScreen
    onOneOutputChanged: if (kwinLogin && initialized) {
        workspaceConfirmed = oneOutput && !!Quickshell.env("SPACES_KWIN_HOME");
        arlo.opened = sidebarOpen = quickOpen = displaysOpen = spacesOpen = toolsOpen = false;
        managerMode = "";
    }
    navigation.homeOnly: kwinLogin
    continuousDock: kwin
    windowController: kwinLogin ? loginFocus : null
    readonly property LoginFocus loginFocus: LoginFocus { desktop: desktop }
    readonly property KWinBridge compositor: KWinBridge { desktop: desktop }
    readonly property MaterialLibrary library: MaterialLibrary { desktop: desktop }
    materials: kwin ? library : null
    property bool initialized: false
    property bool workspaceConfirmed: false
    // Map the candidate's chrome only once both the original Home and its
    // material are known. Never unmap it for a routine refresh or switch.
    property bool presented: false
    readonly property bool firstFrameReady: kwin && workspaceConfirmed && !!library.draft
    onFirstFrameReadyChanged: if (firstFrameReady) presented = true
    readonly property Timer startupLimit: Timer {
        running: desktop.kwin && !desktop.presented
        interval: 2200
        onTriggered: desktop.presented = true
    }
    readonly property bool loginSession: independent && Quickshell.env("SPACES_SESSION_MODE") === "login"
    readonly property bool candidate: independent && Quickshell.env("SPACES_CANDIDATE") === "1"
    readonly property string returnLabel: candidate ? qsTr("Return to Spaces") : qsTr("Return to GNOME")
    readonly property StudioLauncher studio: StudioLauncher { desktop: desktop }
    loginWindowIds: loginFocus.windows.map(w => w.app)
    studioRunning: kwinLogin ? loginFocus.safe && oneOutput && library.editorOpen : studio.verified
    readonly property ChatClient chatClient: ChatClient { desktop: desktop }
    chatRunning: chatClient.available
    readonly property AppCatalogue catalogue: AppCatalogue { desktop: desktop }
    pinEditor: independent ? catalogue : null
    applications: catalogue.items.map(entry => Object.assign(toolIcon(entry), {temporary: !!entry.temporary}))
    readonly property bool filesAvailable: independent && workspaceConfirmed && navigation.inside
    readonly property LocalFolder files: LocalFolder { desktop: desktop }
    function expandFiles(section: string): void {
        if (!filesAvailable) return;
        files.section = section;
        managerMode = "files";
    }
    function dismissManager(): void {
        managerMode = "";
    }
    onFilesAvailableChanged: if (!filesAvailable) {
        managerMode = "";
        sidebarOpen = false;
    }
    property string managerMode: ""
    property string quitError: ""
    function ambiguousQuit(): void {
        quitError = qsTr("Use the app’s own Quit command or close its other windows first.");
        clearLaunchError.restart();
    }
    property bool launchError: false
    function launchFailed(): void {
        launchError = true;
        clearLaunchError.restart();
    }
    readonly property Timer clearLaunchError: Timer {
        interval: 5000
        onTriggered: { desktop.launchError = false; desktop.quitError = ""; }
    }
    function openManager(mode: string): void {
        if (!filesAvailable || (mode === "apps" && !personal)) return;
        spacesOpen = false;
        if (kwin && mode === "apps") yieldTools();
        else toolsOpen = false;
        if (!managerMode) {
            sidebarOpen = false;
        }
        managerMode = mode;
    }
    onAppsRequested: openManager("apps")
    onFilesRequested: openManager("files")
    function iconFor(entry) {
        const local = catalogue.snapshot.overrides?.[entry.id];
        if (typeof local === "string" && local.startsWith("file:")) return local;
        if (entry.id === "org.spacesos.Materials") return Qt.resolvedUrl("assets/materials.svg");
        if (entry.id === "org.spacesos.Notes") return Qt.resolvedUrl("assets/notes.png");
        if (entry.id === "org.spacesos.filedrop") return Qt.resolvedUrl("assets/wormhole.png");
        if (kwin && !kwinLogin) return "file://" + Quickshell.env("SPACES_CURSOR_PATH") + "/Adwaita/scalable/mimetypes/" + entry.icon + ".svg";
        if (entry.inkpad) return Qt.resolvedUrl("assets/menu-spaces.svg");
        if (entry.icon.startsWith("/")) return "file://" + entry.icon.split("/").map(encodeURIComponent).join("/");
        if (Quickshell.hasThemeIcon(entry.icon)) return Quickshell.iconPath(entry.icon);
        return "file://" + Quickshell.env("SPACES_CURSOR_PATH") + "/Adwaita/scalable/mimetypes/application-x-executable.svg";
    }
    function toolIcon(entry) {
        return { id: entry.id, name: entry.name, inkpad: !!entry.inkpad, icon: iconFor(entry) };
    }
    onApplicationRequested: desktopId => {
        if (!personal) return;
        if (!catalogue.installed.some(app => app.id === desktopId)
                && !(desktopId === "chatgpt" && loginSession)) return;
        managerMode = "";
        yieldTools();
        if (kwinLogin) {
            if (desktopId === "org.spacesos.Materials") {
                if (library.draft) launches.begin(desktopId);
                library.showEditor();
            } else if (desktopId === "chatgpt") chatClient.present();
            else if (loginFocus.windows.some(w => w.app === desktopId))
                loginFocus.perform("front", desktopId, loginFocus.target(desktopId));
            else catalogue.launch(desktopId);
        } else if (kwin) compositor.launch(desktopId);
        else if (desktopId === "org.spacesos.Materials") {
            toolsOpen = false;
            studio.present();
        } else if (desktopId === "chatgpt") chatClient.present();
        else catalogue.launch(desktopId);
    }
    property bool sidebarOpen: false
    property bool quickOpen: false
    property bool displaysOpen: false
    function showDisplays(): void {
        if (!kwinLogin || !oneOutput || !personal) return;
        arlo.opened = sidebarOpen = quickOpen = spacesOpen = false;
        yieldTools();
        displaysOpen = true;
    }
    property var requestedPage: null
    function finishPage(shown: bool): void {
        if (!requestedPage) return;
        const route = requestedPage;
        requestedPage = null;
        if (arlo.personal) arlo.send("navigated", {id:route.id, page:route.page, shown});
    }
    onQuickOpenChanged: if (!quickOpen) finishPage(false)
    readonly property bool simulatedControls: Quickshell.env("SPACES_CONTROLS_FIXTURE") === "1"
    property int sampleVolume: 48
    property bool sampleMuted: false
    readonly property Loader indicators: Loader {
        active: desktop.loginSession && !desktop.simulatedControls
        sourceComponent: HardwareStatus {}
    }
    readonly property int volume: simulatedControls ? sampleVolume : indicators.item?.volume ?? -1
    readonly property bool muted: simulatedControls ? sampleMuted : !!indicators.item?.muted
    readonly property bool fullyCharged: !simulatedControls && !!indicators.item?.full
    readonly property real charge: simulatedControls ? 74 : indicators.item?.charge ?? -1
    readonly property bool charging: simulatedControls || !!indicators.item?.charging
    readonly property bool controlsAvailable: personal && independent && (loginSession || simulatedControls)
    readonly property SystemControls controls: SystemControls {
        active: desktop.controlsAvailable && (desktop.quickOpen || (desktop.kwin && desktop.library.editorOpen && desktop.library.role === "quick"))
        home: desktop.controlsAvailable
        watchHeadphones: desktop.loginSession && !desktop.simulatedControls && desktop.controlsAvailable
        onVolumeChanged: if (desktop.simulatedControls && volume >= 0) desktop.sampleVolume = volume
        onMutedChanged: if (desktop.simulatedControls) desktop.sampleMuted = muted
    }
    onControlsAvailableChanged: if (!controlsAvailable) {
        quickOpen = displaysOpen = false;
        controls.forget();
    }
    function toggleControls(): void {
        if (!controlsAvailable) return;
        arlo.opened = false;
        sidebarOpen = spacesOpen = false;
        if (kwin) yieldTools();
        else toolsOpen = false;
        quickOpen = !quickOpen;
    }
    readonly property bool personal: (!independent || workspaceConfirmed) && navigation.inside && navigation.activeSpace.id === "home"
    readonly property FontLoader interMedium: FontLoader {
        source: "file://" + Quickshell.shellPath("../file-drop/app/assets/wormhole/Inter-Medium.ttf")
    }
    arloFamily: interMedium.status === FontLoader.Ready ? interMedium.name : fontFamily
    portrait: loginSession ? "file:///var/lib/AccountsService/icons/" + encodeURIComponent(Quickshell.env("USER")) : ""
    readonly property string motionOverride: Quickshell.env("SPACES_REDUCED_MOTION") || ""
    reducedMotion: motionOverride ? motionOverride === "1" : !!arlo?.reduceMotion
    readonly property string fontFamily: interTight.status === FontLoader.Ready ? interTight.name : "sans-serif"
    readonly property FontLoader interTight: FontLoader { source: "assets/fonts/InterTight-Variable.ttf" }
    readonly property Settings preferences: Settings {
        location: StandardPaths.writableLocation(StandardPaths.GenericConfigLocation) + "/SpacesOS/navigation.ini"
    }

    arloUnavailable: independent && !workspaceConfirmed && navigation.inside
        ? qsTr("Waiting for the desktop. Select Home to retry.") : qsTr("Switch to Home to use Arlo")
    arlo: ArloController {
        loginSession: desktop.loginSession && !desktop.kwinLogin
        kwinHome: desktop.kwinLogin
        personal: desktop.personal && (!desktop.kwinLogin || desktop.loginFocus.safe)
        onOpenPage: (page, task) => {
            desktop.requestedPage = {id: task, page};
            if (!desktop.kwinLogin || !desktop.controlsAvailable || desktop.quickOpen
                || !desktop.loginFocus.safe || !["audio","wifi","bluetooth","quick"].includes(page)) {
                desktop.finishPage(false);
                return;
            }
            desktop.toggleControls();
        }
        onHeightConfirmed: height => desktop.profile = height
    }
    onPersonalChanged: {
        managerMode = "";
        launchError = false;
        quitError = "";
        if (kwin && !personal) {
            library.editorOpen = false;
            library.samplePending = false;
            library.widget = false;
        }
        sidebarOpen = false;
        toolsOpen = false;
    }
    wormholeRunning: loginFocus.wormholeRunning
    personalTools: personal
    canBrowseFiles: filesAvailable
    onPeopleRequested: if (navigation.inside) sidebarOpen = !sidebarOpen
    readonly property Connections persistence: Connections {
        target: desktop.navigation
        function onEntered(spaceId: string): void {
            if (desktop.kwinLogin) return;
            desktop.remember(spaceId);
            desktop.preferences.setValue("activeSpace", spaceId);
            desktop.preferences.sync();
        }
    }
    Component.onCompleted: {
        navigation.restore(preferences.value("activeSpace", "home"));
        try {
            const ids = JSON.parse(preferences.value("recents", "[]"));
            if (Array.isArray(ids)) recentIds = ids.filter(id => navigation.spaces.some(space => space.id === id));
        } catch (_) { recentIds = []; }
        navigation.compositorManaged = independent && !kwinLogin;
        if (kwinLogin) {
            // The supervisor confirmed one desktop by compositor UUID before mapping.
            workspaceConfirmed = oneOutput && !!Quickshell.env("SPACES_KWIN_HOME");
            navigation.restore("home");
        }
        initialized = true;
        if (!kwinLogin) remember(navigation.activeSpace.id);
        else recentIds = ["home"];
        binFull = Quickshell.env("SPACES_DOCK_START_BIN") !== "empty";
    }
    function showOverview(): void {
        if (kwinLogin) return;
        spacesOpen = false;
        toolsOpen = false;
        sidebarOpen = false;
        if (independent) navigation.selectionRequested("overview");
        else navigation.leave();
    }
}
