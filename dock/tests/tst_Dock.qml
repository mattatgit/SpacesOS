import QtQuick
import QtTest
import ".."
import "../DockProfiles.js" as Profiles

Item {
    width: 928
    height: 160

    DockState { id: state }

    DockView {
        id: view
        dockState: state
        anchors.fill: parent
    }

    TestCase {
        name: "NativeDock"
        when: windowShown

        function init() {
            state.setProfile(64);
            state.binFull = true;
            state.applications = [];
            state.personalTools = true;
            state.homeWindowIds = [];
            state.toolsOpen = false;
            state.spacesOpen = false;
            state.navigation.restore("home");
            state.navigation.inside = true;
            view.forceActiveFocus(Qt.OtherFocusReason);
            mouseMove(view, 8, 8);
        }

        function cleanup() {
            state.launches.clear();
            state.reducedMotion = true;
            state.toolsOpen = state.spacesOpen = false;
            mouseMove(view, 8, 8);
            state.reducedMotion = false;
            state.continuousDock = false;
            view.visible = true;
        }

        function test_renderedProfileAndFallback() {
            state.continuousDock = true;
            const bot = view.arloMotion;
            const switches = view.settingsMotion;
            for (const icon of [bot, view.toolsMotionIcon, switches]) {
                tryCompare(icon, "ready", true);
                compare(icon.spec.intentMs, 60);
                compare(icon.dwellMs, 150);
            }
            compare(switches.spec.stepMs * switches.last, 170);
            compare(switches.spec.exitStepMs * switches.last, 130);
            compare(switches.entryStepMs * switches.last, 250);
            compare(switches.returnStepMs * switches.last, 200);
            const original = findChild(view, "bot-artwork");
            verify(!original.visible);
            for (const h of [56, 64, 67, 72, 79, 80]) {
                state.setProfile(h);
                for (const [item, name] of [[bot,"bot"], [switches,"settings"], [view.toolsMotionIcon,"tools"]]) {
                    const artwork = findChild(view, name + "-artwork");
                    compare(item.mapToItem(view, 0, 0), artwork.mapToItem(view, 0, 0));
                    compare(item.width, artwork.width);
                    compare(item.height, artwork.height);
                    const atlas = findChild(item, "motion-atlas");
                    verify(!atlas.mipmap && atlas.smooth && item.clip);
                    compare(atlas.width, item.spec.columns * item.width);
                }
            }
            bot.spec = Object.assign({}, bot.spec, {columns: 8});
            verify(!bot.ready && !original.visible);
            verify(findChild(bot, "motion-rest").visible);
            bot.spec = Object.assign({}, bot.spec, {fallback: ""});
            verify(!bot.available && original.visible);
            state.continuousDock = false;
            verify(!view.arloMotion && !view.settingsMotion && !view.toolsMotionIcon);
        }

        function test_renderedSequenceAndReversal() {
            state.continuousDock = true;
            const bot = view.arloMotion;
            tryCompare(bot, "ready", true);
            for (let i = 0; i <= 43; ++i) {
                bot.phase = i;
                compare(bot.frame, i <= 29 ? i : i <= 31 ? 29 : 60 - i);
            }
            bot.seek(false);
            compare(bot.phase, 17);
            tryVerify(() => bot.frame < 16 && bot.moving);
            const pose = bot.phase;
            bot.seek(true);
            compare(bot.phase, pose);
            verify(!bot.pending && bot.moving);
            tryVerify(() => bot.phase > pose);
            bot.cancel();
            compare(bot.frame, 0);
            verify(!bot.moving && !bot.pending);
        }

        function test_renderedHoverAndKeyboard() {
            state.continuousDock = true;
            const button = findChild(view, "settings");
            const switches = view.settingsMotion;
            tryCompare(switches, "ready", true);
            settings.clear();
            mouseMove(button, 8, 8);
            verify(switches.pending && button.tooltipVisible);
            mouseMove(view, 5, 5);
            wait(90);
            verify(!switches.pending && !switches.moving && !switches.frame);
            mouseMove(button, 8, 8);
            tryCompare(switches, "frame", 10);
            compare(findChild(view, "settings-artwork").scale, 1);
            mouseMove(view, 5, 5);
            tryVerify(() => switches.moving && switches.frame < 9);
            const turning = switches.phase;
            mouseMove(button, 8, 8);
            verify(!switches.pending && switches.moving);
            tryVerify(() => switches.phase > turning);
            mouseMove(view, 5, 5);
            button.forceActiveFocus(Qt.TabFocusReason);
            keyClick(Qt.Key_Return);
            compare(settings.count, 1);
            tryCompare(switches, "frame", 0);
            mouseMove(button, 8, 8);
            tryCompare(switches, "frame", 10);
            mouseClick(button, 8, 8);
            verify(switches.moving && switches.frame > 0);
            tryCompare(switches, "frame", 0);
            mouseMove(view, 5, 5);
            state.reducedMotion = true;
            mouseMove(button, 8, 8);
            tryCompare(switches, "frame", 10);
            verify(!switches.moving);
            mouseMove(view, 5, 5);
            compare(switches.frame, 0);
            verify(!switches.moving);
        }

        function test_cancelRenderedHover() {
            state.continuousDock = true;
            const bot = view.arloMotion;
            tryCompare(bot, "ready", true);
            const button = findChild(view, "bot");
            for (const action of [() => state.navigation.enter("ithos"),
                    () => state.activate("spaces"), () => { view.visible = false; }]) {
                mouseMove(button, 8, 8);
                tryVerify(() => bot.frame > 0);
                action();
                tryCompare(bot, "frame", 0);
                verify(!bot.moving && !bot.pending);
                mouseMove(view, 5, 5);
                state.spacesOpen = false;
            }
        }

        function test_singleNameAfterKeyboardReturn() {
            state.continuousDock = true;
            const tools = findChild(view, "tools");
            const settings = findChild(view, "settings");
            mouseMove(tools, 8, 8);
            mouseClick(tools, 8, 8);
            tryCompare(view, "changing", false);
            keyClick(Qt.Key_Escape);
            tryCompare(view, "changing", false);
            verify(tools.activeFocus && tools.tooltipVisible);
            mouseMove(settings, 8, 8);
            verify(settings.tooltipVisible && !tools.tooltipVisible);
            verify(tools.activeFocus);
            keyClick(Qt.Key_Right);
            const files = findChild(view, "files");
            verify(files.activeFocus && files.tooltipVisible && !settings.tooltipVisible);
        }

        function test_toolsMotion() {
            state.continuousDock = true;
            const icon = view.toolsMotionIcon;
            const button = findChild(view, "tools");
            tryCompare(icon, "ready", true);
            compare(icon.last, 24);
            fuzzyCompare(icon.entryStepMs * icon.last, 400, 0.01);
            fuzzyCompare(icon.returnStepMs * icon.last, 19000 / 60, 0.01);
            for (let i = 0; i <= icon.last; ++i) {
                icon.phase = i;
                compare(icon.frame, i);
            }
            icon.cancel();
            mouseMove(button, 10, 10);
            verify(button.tooltipVisible && icon.pending);
            mouseClick(button, 10, 10);
            verify(state.toolsOpen && !icon.pending && !icon.moving && !icon.frame);
            tryCompare(view, "changing", false);
            tryCompare(findChild(view.currentDock, "apps-grid"), "activeFocus", true);
            keyClick(Qt.Key_Escape);
            tryCompare(view, "changing", false);
            wait(250);
            verify(button.activeFocus && !icon.moving && !icon.pending && !icon.frame);
            mouseMove(view, 8, 8);
            mouseMove(button, 10, 10);
            tryVerify(() => icon.moving && icon.frame > 6);
            mouseMove(view, 8, 8);
            const phase = icon.phase;
            tryVerify(() => icon.phase < phase && icon.moving, 250);
            mouseMove(button, 10, 10);
            verify(!icon.pending && icon.moving);
            mouseClick(button, 10, 10);
            verify(state.toolsOpen && !icon.pending && !icon.moving && icon.frame > 0);
            tryCompare(icon, "frame", 0);
        }

        function test_motionWhileReturningToMain() {
            state.continuousDock = true;
            const icon = view.toolsMotionIcon;
            tryCompare(icon, "ready", true);
            const button = findChild(view, "tools");
            state.activate("spaces");
            tryCompare(view, "changing", false);
            mouseMove(button, 10, 10);
            view.closeSpaces(Qt.BacktabFocusReason);
            wait(500);
            verify(!icon.pending && !icon.moving && !icon.frame);
            mouseMove(view, 8, 8);
            mouseMove(button, 10, 10);
            tryCompare(icon, "frame", 24);
            state.activate("spaces");
            compare(icon.frame, 24);
            tryCompare(icon, "frame", 0);
        }

        function test_toolsHoldAndReverse() {
            state.continuousDock = true;
            const icon = view.toolsMotionIcon;
            const main = findChild(view, "mainDock");
            const button = findChild(view, "tools");
            tryCompare(icon, "ready", true);
            mouseMove(button, 10, 10);
            tryCompare(icon, "frame", 24);
            mouseClick(button, 10, 10);
            tryVerify(() => main.opacity > 0 && main.opacity < 1);
            compare(icon.frame, 24);
            state.toolsOpen = false;
            compare(icon.frame, 24);
            tryVerify(() => icon.frame > 0 && icon.frame < 24 && icon.moving);
            tryCompare(icon, "frame", 0);
            wait(250);
            verify(!icon.pending && !icon.moving && !icon.frame);
            mouseMove(view, 5, 5);
            mouseMove(button, 10, 10);
            tryCompare(icon, "frame", 24);
            button.forceActiveFocus(Qt.TabFocusReason);
            keyClick(Qt.Key_Return);
            verify(state.toolsOpen && !icon.moving && icon.frame === 24);
            // A fuzzy opacity comparison can pass on the penultimate frame.
            tryCompare(main, "visible", false);
            compare(main.opacity, 0);
            compare(icon.frame, 0);
            state.reducedMotion = true;
            state.toolsOpen = false;
            mouseMove(view, 5, 5);
            mouseMove(button, 10, 10);
            tryCompare(icon, "frame", 24);
            mouseClick(button, 10, 10);
            compare(main.opacity, 0);
            compare(icon.frame, 0);
        }

        function test_reverseWithoutDispatch() {
            state.continuousDock = true;
            state.applications = [{id: "sample", name: "Sample", icon: Qt.resolvedUrl("../assets/tools.png")}];
            launches.clear();
            const initial = view.glassTarget.width;
            const bottom = view.glassTarget.y + view.glassTarget.height;
            state.activate("tools");
            tryVerify(() => view.glassTarget.width < initial - 2 && view.changing);
            compare(view.glassTarget.y + view.glassTarget.height, bottom);
            const width = view.glassTarget.width;
            compare(view.returnTarget.x, view.glassTarget.x);
            compare(view.returnTarget.width, width);
            mouseClick(view, view.width / 2, view.height - 2);
            verify(!state.toolsOpen);
            verify(Math.abs(width - view.glassTarget.width) < 1);
            tryCompare(view, "changing", false);
            compare(view.glassTarget.width, initial);
            compare(launches.count, 0);
            state.reducedMotion = true;
            state.activate("spaces");
            verify(!view.changing);
            compare(view.glassTarget.width,view.currentDock.width);
            view.closeSpaces(Qt.MouseFocusReason);
            compare(view.glassTarget.width, initial);
        }

        function test_leaveAndReenter() {
            verify(state.navigation.enter("ithos"));
            state.navigation.leave();
            verify(!state.navigation.inside);
            compare(state.navigation.activeSpace.access, "Shared");
            verify(!state.navigation.enter("missing"));
            verify(!state.navigation.inside);
            state.activate("spaces");
            const home = findChild(view.currentDock, "space-home");
            mouseClick(home);
            verify(state.navigation.inside);
            compare(state.navigation.activeSpace.id, "home");
            verify(findChild(home, "space-home-indicator").visible);
        }

        SignalSpy { id: launches; target: state; signalName: "applicationRequested" }

        SignalSpy { id: gridRequests; target: state; signalName: "appsRequested" }
        SignalSpy { id: people; target: state; signalName: "peopleRequested" }
        SignalSpy { id: settings; target: state; signalName: "settingsRequested" }
        SignalSpy { id: selections; target: state.navigation; signalName: "entered" }

        function test_singleDispatch() {
            for (const [name, spy] of [["people", people], ["settings", settings]]) {
                const button = findChild(view.currentDock, name);
                spy.clear();
                for (const x of [1, button.width / 2, button.width - 1, button.width / 2])
                    mouseClick(button, x, button.height / 2);
                compare(spy.count, 4);
            }
        }

        function test_returnBand_data() { return test_profiles_data(); }
        function test_returnBand(profile) {
            state.setProfile(profile.height);
            state.applications = [{id: "sample", name: "Sample", icon: Qt.resolvedUrl("../assets/tools.png")}];
            for (const sub of ["tools", "spaces"]) {
                state.activate(sub);
                const top = view.height - view.edgeInset - profile.height + Math.ceil(profile.height * 52 / 64);
                const band = view.returnTarget;
                const glass = view.glassTarget;
                compare(band.x, glass.x);
                compare(band.width, glass.width);
                compare(band.y, top);
                const icon = sub === "tools" ? findChild(view.currentDock, "launch-sample")
                                             : findChild(view.currentDock, "space-ithos");
                const center = icon.mapToItem(view, icon.width / 2, 0).x;
                launches.clear();
                selections.clear();
                const left = Math.ceil(glass.x);
                const right = Math.ceil(glass.x + glass.width);
                for (const y of [top, view.height - 1]) {
                    for (const x of [0, left - 1, right, view.width - 1, left, center, view.width / 2, right - 1]) {
                        mouseMove(view, 8, 8);
                        if (!state.subDockOpen) state.activate(sub);
                        const inside = x >= left && x < right;
                        mouseMove(view, x, y);
                        compare(view.currentDock.returnHovered, inside, sub + " hover at " + x + "," + y);
                        compare(band.y, top);
                        mouseClick(view, x, y);
                        compare(state.subDockOpen, !inside, sub + " click at " + x + "," + y);
                        if (inside) compare(view.returnHeight, 0);
                        compare(launches.count, 0);
                        compare(selections.count, 0);
                    }
                }
                state.activate(sub);
                mouseClick(view, center, top - 1);
                compare(sub === "tools" ? launches.count : selections.count, 1);
                mouseClick(band);
            }
        }

        function test_returnFollowsResizingTools() {
            const apps = Array.from({length: 8}, (_, i) =>
                ({id: String(i), name: String(i), icon: Qt.resolvedUrl("../assets/tools.png")}));
            state.continuousDock = true;
            state.applications = apps.slice(0, 2);
            state.activate("tools");
            tryCompare(view, "changing", false);
            const glass = view.glassTarget;
            const band = view.returnTarget;
            const small = glass.width;
            const x = Math.floor(glass.x) - 12;
            const y = view.height - 1;
            for (const count of [8, 2]) {
                const large = count === 8;
                state.applications = apps.slice(0, count);
                const wide = Profiles.rowWidth(view.profile, 8);
                tryVerify(() => glass.width > small && glass.width < wide);
                compare(band.x, glass.x);
                compare(band.width, glass.width);
                tryCompare(glass, "width", large ? wide : small);
                mouseMove(view, x, y);
                compare(view.currentDock.returnHovered, large);
                compare(band.x, glass.x);
                compare(band.width, glass.width);
            }
            mouseClick(view, x, y);
            verify(state.toolsOpen);
            keyClick(Qt.Key_Escape);
            verify(!state.toolsOpen);
            tryCompare(view, "changing", false);
        }

        function test_appsOnlyInTools_data() { return test_profiles_data(); }
        function test_appsOnlyInTools(profile) {
            state.setProfile(profile.height);
            const icon = Qt.resolvedUrl("../assets/menu-spaces.svg");
            state.applications = [{ id: "ink", name: "Inkpad", icon, inkpad: true },
                                  { id: "chatgpt", name: "ChatGPT", icon },
                                  { id: "firefox", name: "Firefox", icon },
                                  { id: "org.spacesos.Materials", name: "Materials Studio", icon }];
            launches.clear();
            const dock = view.currentDock;
            compare(dock.width, profile.width);
            compare(dock.items.map(item => item.id), ["bot", "spaces", "people", "tools", "files", "settings", "bin"]);
            state.activate("tools");
            const app = findChild(view.currentDock, "launch-ink");
            const mark = findChild(app, "launch-ink-indicator");
            verify(!mark.visible);
            mouseClick(app);
            compare(launches.count, 1);
            compare(launches.signalArguments[0][0], "ink");
            state.homeWindowIds = ["ink", "firefox", "org.gnome.Nautilus"];
            verify(mark.visible);
            compare(mark.width, profile.height / 8);
            compare(mark.height, profile.height / 16);
            compare(mark.y, 0.875 * profile.height);
            verify(findChild(view.currentDock, "launch-firefox-indicator").visible);
            const chat = findChild(view.currentDock, "launch-chatgpt-indicator");
            const studio = findChild(view.currentDock, "launch-org.spacesos.Materials-indicator");
            verify(!chat.visible && !studio.visible);
            state.chatRunning = true;
            verify(chat.visible && !studio.visible);
            state.studioRunning = true;
            verify(studio.visible);
            state.chatRunning = state.studioRunning = false;
            state.homeWindowIds = [];
            verify(!mark.visible);
            state.homeWindowIds = ["ink"];
            const point = mark.mapToItem(view, mark.width/2, mark.height/2);
            mouseClick(view, point.x, point.y);
            compare(launches.count, 1);
            verify(!state.toolsOpen);
            compare(view.currentDock, dock);
            compare(dock.width, profile.width);
            verify(!findChild(dock, "inkpad"));
            verify(!findChild(dock, "files-indicator"));
        }

        function test_dropGeometry_data() { return test_profiles_data(); }
        function test_dropGeometry(profile) {
            state.setProfile(profile.height);
            state.activate("tools");
            const tools = view.currentDock;
            for (const count of [0, 6, 32]) {
                state.applications = Array.from({length:count}, (_, i) => ({
                    id: String(i), name: String(i), icon: Qt.resolvedUrl("../assets/tools.png")
                }));
                tools.external = true;
                tools.dragged = {id: "new"};
                verify(tools.slotWidth > 23);
                for (const i of [0, count]) {
                    tools.pointer = Qt.point(tools.pinBoundary(i) + tools.slotWidth / 2, 20);
                    compare(tools.destination, i);
                }
                tools.pointer = Qt.point(tools.width - 16, 20);
                verify(!tools.removing);
                compare(tools.destination, -1);
                tools.cancel();
            }
        }

        function test_launchFeedback() {
            state.continuousDock = true;
            state.applications = [{id:"sample", name:"Sample", icon:Qt.resolvedUrl("../assets/tools.png")}];
            state.toolsOpen = true;
            tryCompare(view, "toolsMix", 1);
            const indicator = findChild(view.currentDock, "launch-sample-indicator");
            const launches = state.launches;
            compare(launches.begin("not-pinned"), 0);
            const first = launches.begin("sample");
            verify(first > 0);
            verify(indicator.visible && !state.hasWindow("sample"));
            compare(indicator.width, 4);
            const center = indicator.x + indicator.width / 2;
            tryVerify(() => indicator.opacity < 0.93);
            compare(launches.begin("sample"), 0);
            verify(indicator.opacity >= 0.55 && indicator.opacity < 0.93);
            state.loginWindowIds = ["sample"];
            tryVerify(() => indicator.width > 4 && indicator.width < 8);
            compare(indicator.x + indicator.width / 2, center);
            tryCompare(indicator, "moving", false);
            compare(indicator.width, 8);
            compare(indicator.opacity, 1);
            compare(launches.active.length, 0);
            compare(launches.begin("sample"), 0);
            state.loginWindowIds = [];
            verify(!indicator.visible);
            const retry = launches.begin("sample");
            launches.finish(first);
            verify(launches.pending("sample"));
            state.toolsOpen = false;
            // A fuzzy comparison can pass on the last nonzero frame, while
            // the indicator is still presented and its pulse is still running.
            tryVerify(() => view.toolsMix === 0);
            verify(!indicator.moving && launches.pending("sample"));
            state.navigation.restore("ithos");
            verify(!launches.pending("sample"));
            state.navigation.restore("home");
            verify(launches.pending("sample"));
            state.reducedMotion = true;
            state.toolsOpen = true;
            verify(indicator.visible && !indicator.moving);
            compare(indicator.width, 4);
            launches.finish(retry);
            verify(!indicator.visible);
            launches.begin("sample");
            launches.active[0].interval = 40;
            tryCompare(indicator, "visible", false);
            state.homeWindowIds = ["sample"];
            compare(indicator.width, 8);
            verify(indicator.visible && !indicator.moving);
        }

        function test_sharedToolsProfiles() {
            state.continuousDock = true;
            const sample = Array.from({length: 8}, (_, i) =>
                ({id: String(i), name: String(i), icon: Qt.resolvedUrl("../assets/tools.png")}));
            for (const h of [56, 64, 72, 80]) {
                state.reducedMotion = true;
                state.toolsOpen = false;
                state.setProfile(h);
                const p = Profiles.atHeight(h);
                state.applications = sample.slice(0, 5);
                const bin = findChild(view, "bin-artwork");
                const left = findChild(view, "main-divider-0");
                const right = findChild(view, "main-divider-1");
                state.toolsOpen = true;
                compare(view.toolsMix, 1);
                const tools = view.currentDock;
                compare(view.glassTarget.width, p.width);
                compare(tools.row.icons, p.icons);
                compare(tools.row.dividers, p.dividers);
                for (const n of [0, 1, 3, 6, 8]) {
                    state.applications = sample.slice(0, n);
                    compare(tools.row.icons[0], p.icons[0]);
                    compare(tools.width - tools.row.icons[n+1][0], p.width - p.icons[6][0]);
                    compare(left.centerX, p.dividers[0]);
                    compare(tools.width - right.centerX, p.width - p.dividers[1]);
                    compare(findChild(view, "bin-artwork"), bin);
                }
            }
        }

        function test_temporaryCentres_data() {
            return [{tag:"compact", height:56, four:74.5, five:51},
                    {tag:"large", height:80, four:96, five:64}];
        }
        function test_temporaryCentres(data) {
            state.setProfile(data.height);
            const apps = ["a", "b", "c", "d", "e"].map(id =>
                ({id, name: id, icon: Qt.resolvedUrl("../assets/tools.png"), temporary: id >= "d"}));
            state.continuousDock = true;
            state.applications = apps.slice(0,4);
            state.homeWindowIds = ["d"];
            state.toolsOpen = true;
            tryCompare(view, "toolsMix", 1);
            const tools = view.currentDock;
            function center() {
                const button = findChild(tools, "launch-d");
                const art = findChild(button, "tool-art-" + button.index);
                const mark = findChild(button, "launch-d-indicator");
                const x = art.mapToItem(tools, art.width/2, 0).x;
                verify(mark.visible);
                fuzzyCompare(mark.mapToItem(tools, mark.width/2, 0).x, x, 0.01);
                return x - tools.width / 2;
            }
            compare(center(), data.four);
            state.applications = apps;
            compare(center(), data.four);
            tryVerify(() => center() < data.four && center() > data.five);
            const partial = center();
            state.applications = apps.slice(0,4);
            fuzzyCompare(center(), partial, 0.01);
            tryCompare(tools, "width", Profiles.rowWidth(view.profile, 4));
            compare(center(), data.four);
            state.applications = apps;
            tryCompare(tools, "width", view.profile.width);
            compare(center(), data.five);
            state.applications = apps.slice(0,4);
            compare(center(), data.five);
            state.reducedMotion = true;
            compare(center(), data.four);
            state.applications = apps;
            compare(center(), data.five);

            // A newly running app can sort ahead of another temporary app.
            state.applications = apps.slice(0,4);
            state.reducedMotion = false;
            state.applications = [apps[0], apps[1], apps[2], apps[4], apps[3]];
            compare(center(), data.four);
            tryCompare(tools, "width", view.profile.width);
            const last = view.profile.icons[5];
            const end = last[0] + last[2] / 2 - view.profile.width / 2;
            compare(center(), end);
            state.applications = apps.slice(0,4);
            compare(center(), end);
            tryCompare(tools, "width", Profiles.rowWidth(view.profile, 4));
            compare(center(), data.four);
        }

        function test_toolsReversal() {
            state.applications = Array.from({length: 5}, (_, i) =>
                ({id: String(i), name: String(i), icon: Qt.resolvedUrl("../assets/tools.png")}));
            state.continuousDock = true;
            const main = view.currentDock;
            state.toolsOpen = true;
            const tools = view.currentDock;
            tryVerify(() => view.toolsMix > 0 && view.toolsMix < 1);
            compare(main.opacity + tools.opacity, 1);
            compare(view.glassTarget.width, 424);
            const progress = view.toolsMix;
            state.toolsOpen = false;
            compare(view.toolsMix, progress);
            state.applications = state.applications.slice(0, 2);
            compare(view.glassTarget.width, 424);
            tryCompare(view, "toolsMix", 0);
            compare(view.glassTarget.width, 424);
        }

        function test_emptyTools_data() { return test_profiles_data(); }
        function test_emptyTools(profile) {
            state.setProfile(profile.height);
            gridRequests.clear();
            mouseClick(findChild(view.currentDock, "tools"));
            verify(state.toolsOpen);
            const grid = findChild(view.currentDock, "apps-grid");
            const bin = findChild(view.currentDock, "tools-bin");
            verify(grid.visible && bin.visible);
            mouseClick(grid);
            compare(gridRequests.count, 1);
            mouseClick(bin);
            verify(!state.binFull);
            mouseClick(view.returnTarget, 1, view.returnTarget.height - 1);
            verify(!state.toolsOpen);
            state.personalTools = false;
            mouseClick(findChild(view.currentDock, "tools"));
            verify(!state.toolsOpen);
        }

        function test_pointerToolsKeyboardRefresh() {
            const sample = {id: "sample", name: "Sample", icon: Qt.resolvedUrl("../assets/tools.png")};
            state.applications = [sample];
            launches.clear();
            for (let i = 0; i < 5; ++i) {
                mouseClick(findChild(view.currentDock, "tools"));
                const apps = findChild(view.currentDock, "apps-grid");
                tryVerify(() => apps.activeFocus);
                keyClick(Qt.Key_Right);
                state.applications = [Object.assign({}, sample)];
                wait(1);
                const app = findChild(view.currentDock, "launch-sample");
                verify(app.activeFocus && app.tooltipVisible);
                verify(!apps.tooltipVisible);
                keyClick(Qt.Key_Return);
                compare(launches.count, i + 1);
                compare(launches.signalArguments[i][0], "sample");
                keyClick(Qt.Key_Escape);
            }
        }

        function test_toolsKeyboardAndReturn() {
            state.applications = [{id: "sample", name: "Sample", icon: Qt.resolvedUrl("../assets/tools.png")}];
            const tools = findChild(view.currentDock, "tools");
            tools.forceActiveFocus(Qt.TabFocusReason);
            keyClick(Qt.Key_Return);
            verify(state.toolsOpen);
            const app = findChild(view.currentDock, "launch-sample");
            tryVerify(() => findChild(view.currentDock, "apps-grid").activeFocus);
            keyClick(Qt.Key_Right);
            tryVerify(() => app.activeFocus);
            launches.clear();
            keyClick(Qt.Key_Return);
            compare(launches.signalArguments[0][0], "sample");
            keyClick(Qt.Key_Escape);
            verify(tools.activeFocus);
            mouseClick(tools);
            mouseClick(view.returnTarget);
            verify(!state.subDockOpen);
        }

        function test_restoreUnknownId() {
            state.navigation.restore("ithos");
            compare(state.navigation.activeSpace.title, "Ithos Studio");
            state.navigation.restore("removed-space");
            compare(state.navigation.activeSpace.id, "home");
        }

        function test_profiles_data() {
            return [
                {tag: "compact", height: 56, width: 384, bot: 40, bin: 36},
                {tag: "standard", height: 64, width: 424, bot: 40, bin: 36},
                {tag: "interpolated", height: 72, width: 462, bot: 44, bin: 42},
                {tag: "large", height: 80, width: 500, bot: 48, bin: 48}
            ];
        }

        function test_profiles(profile) {
            const dock = findChild(view, "mainDock");
            const bot = findChild(dock, "bot-artwork");
            const bin = findChild(view, "bin-artwork");
            const bottom = dock.y + dock.height;
            verify(state.setProfile(profile.height));
            compare(dock.width, profile.width);
            compare(dock.height, profile.height);
            compare(bot.width, profile.bot);
            compare(bin.width, profile.bin);
            compare(dock.y + dock.height, bottom);
            verify(!state.setProfile(63));
            verify(!state.setProfile(81));
            compare(state.profile, profile.height);
        }

        function test_staticMainArtwork_data() {
            return test_profiles_data();
        }

        function test_staticMainArtwork(profile) {
            state.continuousDock = true;
            state.setProfile(profile.height);
            const dock = findChild(view, "mainDock");
            for (const id of ["spaces", "people", "files"]) {
                const button = findChild(dock, id);
                const art = findChild(button, id + "-artwork");
                tryCompare(art, "status", Image.Ready);
                verify(art.source.toString().endsWith("assets/" + id + ".png"));
                verify(art.visible && !button.motion);
                compare(art.width, dock.profile.icons[button.index][2]);
                compare(art.height, art.width);
                mouseMove(button, button.width / 2, button.height / 2);
                tryCompare(art, "scale", 0.96);
                verify(findChild(dock, "tooltip-" + id) !== null);
                mouseMove(view, 8, 8);
                tryCompare(art, "scale", 1);
                tryVerify(() => findChild(dock, "tooltip-" + id) === null);
            }
        }

        function test_mainDockHover_data() {
            return test_profiles_data();
        }

        function test_mainDockHover(profile) {
            state.applications = [{ id: "test", name: "Test", icon: "assets/files.png" }];
            state.setProfile(profile.height);
            const dock = findChild(view, "mainDock");
            const tools = findChild(dock, "tools");
            const artwork = findChild(tools, "tools-artwork");
            mouseMove(tools, tools.width / 2, tools.height / 2);
            tryCompare(artwork, "scale", 0.96);
            verify(!tools.background.visible);
            verify(findChild(dock, "tooltip-tools") !== null);
            mouseClick(tools);
            mouseMove(view, 8, 8);
            tryCompare(artwork, "scale", 1);
            tryVerify(() => findChild(dock, "tooltip-tools") === null);
        }

        function test_pointerAndBin() {
            const dock = findChild(view, "mainDock");
            const bin = findChild(dock, "bin");
            const full = findChild(view, "bin-artwork");
            const empty = findChild(view, "bin-empty-artwork");
            const position = bin.mapToItem(view, 0, 0);
            mouseMove(bin, bin.width / 2, bin.height / 2);
            tryVerify(() => findChild(dock, "tooltip-bin") !== null, 1000);
            mouseClick(bin);
            compare(state.binFull, false);
            compare(full.visible, false);
            compare(empty.visible, true);
            compare(bin.mapToItem(view, 0, 0), position);
            compare(empty.width, full.width);
            compare(empty.height, full.height);
            mouseClick(bin);
            compare(state.binFull, true);
        }

        function test_keyboardSpaces() {
            const main = findChild(view, "mainDock");
            const spaces = findChild(main, "spaces");
            findChild(main, "bot").forceActiveFocus(Qt.TabFocusReason);
            keyClick(Qt.Key_Right);
            verify(spaces.activeFocus);
            verify(!spaces.background.visible);
            tryVerify(() => findChild(main, "tooltip-spaces") !== null);
            keyClick(Qt.Key_Return);
            verify(state.spacesOpen);
            const subdock = findChild(view, "spacesDock");
            const first = findChild(subdock, "space-home");
            const second = findChild(subdock, "space-ithos");
            tryVerify(() => first.activeFocus);
            keyClick(Qt.Key_Right);
            verify(second.activeFocus);
            keyClick(Qt.Key_Space);
            compare(state.navigation.activeSpace.id, "ithos");
            verify(findChild(second, "space-ithos-indicator").visible);
            verify(!findChild(first, "space-home-indicator").visible);
            keyClick(Qt.Key_Escape);
            verify(!state.spacesOpen);
            verify(spaces.activeFocus);
        }

        function test_pointerSpaces() {
            const main = findChild(view, "mainDock");
            mouseClick(findChild(main, "spaces"));
            verify(state.spacesOpen);
            const subdock = findChild(view, "spacesDock");
            compare(subdock.width, 324);
            compare(subdock.height, 64);
            mouseClick(findChild(subdock, "space-ithos"));
            compare(state.navigation.activeSpace.id, "ithos");
            mouseClick(findChild(subdock, "spacesBin"));
            compare(state.binFull, false);
            const returnArea = findChild(view, "spacesReturn");
            const selected = findChild(subdock, "space-ithos");
            const artwork = findChild(selected, "space-ithos-artwork");
            const marker = findChild(selected, "space-ithos-indicator");
            const divider = findChild(subdock, "spaces-divider-0");
            const dividerPosition = divider.mapToItem(view, 0, 0);
            mouseMove(returnArea, returnArea.width / 2, returnArea.height / 2);
            tryCompare(artwork, "y", 8);
            compare(marker.y, 52);
            compare(divider.mapToItem(view, 0, 0), dividerPosition);
            verify(state.spacesOpen);
            mouseMove(view, 8, 8);
            tryCompare(artwork, "y", 12);
            mouseClick(returnArea);
            verify(!state.spacesOpen);
            verify(findChild(view, "bin-empty-artwork").visible);
        }

        function test_resizeFromDividers_data() {
            return [
                {tag: "main left", spaces: false, name: "main-divider-0"},
                {tag: "main right", spaces: false, name: "main-divider-1"},
                {tag: "Spaces left", spaces: true, name: "spaces-divider-0"},
                {tag: "Spaces right", spaces: true, name: "spaces-divider-1"}
            ];
        }

        function test_resizeFromDividers(data) {
            state.spacesOpen = data.spaces;
            const dock = view.currentDock;
            const bottom = dock.y + dock.height;
            const handle = findChild(view, data.name);
            const start = handle.mapToItem(view, handle.width / 2, handle.height / 2);
            mousePress(view, start.x, start.y);
            mouseMove(view, start.x, start.y - 8);
            compare(state.profile, 72);
            compare(dock.height, 72);
            compare(dock.y + dock.height, bottom);
            mouseMove(view, start.x, start.y - 30);
            compare(state.profile, 80);
            compare(dock.width, data.spaces ? 405 : 500);
            mouseMove(view, start.x, start.y + 12);
            compare(state.profile, 64);
            mouseRelease(view, start.x, start.y + 12);
            verify(state.spacesOpen === data.spaces);
        }
    }
}
