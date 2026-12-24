import QtQuick
import QtCore
import Quickshell
import "PersonalTools.js" as PersonalTools

DockState {
    id: desktop
    property var recentIds: []
    function remember(id: string): void {
        recentIds = [id].concat(recentIds.filter(old => old !== id));
        preferences.setValue("recents", JSON.stringify(recentIds));
    }
    property bool independent: false
    readonly property bool kwin: independent && Quickshell.env("SPACES_KWIN") === "1"
    readonly property KWinBridge compositor: KWinBridge { desktop: desktop }
    readonly property MaterialLibrary library: MaterialLibrary { desktop: desktop }
    materials: kwin ? library : null
    property bool initialized: false
    property bool workspaceConfirmed: false
    readonly property bool loginSession: independent && Quickshell.env("SPACES_SESSION_MODE") === "login"
    readonly property bool candidate: independent && Quickshell.env("SPACES_CANDIDATE") === "1"
    readonly property string returnLabel: candidate ? qsTr("Return to Spaces") : qsTr("Return to GNOME")
    applications: {
        if (!personal) return [];
        if (kwin) return [
            { id:"org.spacesos.Notes", name:"Notes", icon:"file://" + Quickshell.env("XCURSOR_PATH") + "/Adwaita/scalable/mimetypes/text-x-generic.svg" },
            { id:"terminal", name:"Terminal study", icon:"file://" + Quickshell.env("XCURSOR_PATH") + "/Adwaita/scalable/mimetypes/text-x-script.svg" },
            { id:"colour", name:"Colour study", icon:"file://" + Quickshell.env("XCURSOR_PATH") + "/Adwaita/scalable/mimetypes/image-x-generic.svg" }
        ];
        const installed = PersonalTools.catalogue(DesktopEntries.applications.values);
        return installed.map(entry => ({ id: entry.id, name: entry.name, inkpad: !!entry.inkpad,
            // Use the menu mark until Inkpad has its own artwork.
            icon: entry.inkpad ? Qt.resolvedUrl("assets/menu-spaces.svg")
                : entry.icon.startsWith("/") ? "file://" + entry.icon : Quickshell.iconPath(entry.icon) }));
    }
    onApplicationRequested: desktopId => {
        if (!personal || !applications.some(app => app.id === desktopId)) return;
        if (kwin) compositor.launch(desktopId);
        else if (desktopId === "firefox") Quickshell.execDetached(["firefox", "--new-window", "https://chatgpt.com/"]);
        else Quickshell.execDetached(["gtk-launch", desktopId]);
    }
    property bool sidebarOpen: false
    readonly property bool personal: (!independent || workspaceConfirmed) && navigation.inside && navigation.activeSpace.id === "home"
    readonly property FontLoader interMedium: FontLoader {
        source: "file://" + Quickshell.shellPath("../file-drop/app/assets/wormhole/Inter-Medium.ttf")
    }
    arloFamily: interMedium.status === FontLoader.Ready ? interMedium.name : fontFamily
    portrait: loginSession ? "file:///var/lib/AccountsService/icons/" + encodeURIComponent(Quickshell.env("USER")) : ""
    reducedMotion: Quickshell.env("SPACES_REDUCED_MOTION") === "1"
    readonly property string fontFamily: interTight.status === FontLoader.Ready ? interTight.name : "sans-serif"
    readonly property FontLoader interTight: FontLoader { source: "assets/fonts/InterTight-Variable.ttf" }
    readonly property Settings preferences: Settings {
        location: StandardPaths.writableLocation(StandardPaths.GenericConfigLocation) + "/SpacesOS/navigation.ini"
    }

    arloUnavailable: independent && !workspaceConfirmed && navigation.inside
        ? qsTr("Waiting for the desktop. Select Home to retry.") : qsTr("Switch to Home to use Arlo")
    arlo: ArloController {
        personal: desktop.personal
        onHeightConfirmed: height => desktop.profile = height
    }
    onPersonalChanged: {
        if (kwin && !personal) {
            library.editorOpen = false;
            library.samplePending = false;
            library.widget = false;
        }
        sidebarOpen = false;
        toolsOpen = false;
    }
    personalTools: personal
    onPeopleRequested: if (navigation.inside) sidebarOpen = !sidebarOpen
    onFilesRequested: {
        if (!personal || kwin) return;
        const folder = independent && Quickshell.env("SPACES_NESTED") === "1"
            ? Quickshell.env("XDG_DATA_HOME") : Quickshell.env("HOME");
        Quickshell.execDetached(independent ? ["nautilus", "--new-window", folder] : ["xdg-open", folder]);
    }
    readonly property Connections persistence: Connections {
        target: desktop.navigation
        function onEntered(spaceId: string): void {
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
        navigation.compositorManaged = independent;
        initialized = true;
        remember(navigation.activeSpace.id);
        binFull = Quickshell.env("SPACES_DOCK_START_BIN") !== "empty";
    }
    function showOverview(): void {
        spacesOpen = false;
        toolsOpen = false;
        sidebarOpen = false;
        if (independent) navigation.selectionRequested("overview");
        else navigation.leave();
    }
}
