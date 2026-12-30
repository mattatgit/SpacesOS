import QtQuick
import QtTest
import "../PersonalTools.js" as PersonalTools
import "../WindowIdentity.js" as Identity

TestCase {
    name: "PersonalTools"

    function defaults(entries, login = false) {
        const rows = PersonalTools.installed(entries, login);
        return PersonalTools.pins(rows, PersonalTools.homeDefaults(rows, login), login);
    }

    function test_homeIdentity() {
        const apps = [{id:"browser",wmClass:"firefox"}, {id:"org.gnome.Console"},
            {id:"org.spacesos.filedrop"}];
        const id = (app, desktop = "") => Identity.identify({app,desktop}, Identity.catalogue(apps, "/test")).app;
        compare(id("org.gnome.Console", "org.gnome.Console.desktop"), "org.gnome.Console");
        compare(id("org.spacesos.Notes"), "org.spacesos.Notes");
        compare(id("Firefox"), "browser");
        compare(id("firefox", "org.gnome.Console"), "");
        compare(id("org.spacesos.filedrop"), "");
        compare(id("Console – test"), "");
        apps.push({id:"second",wmClass:"firefox"});
        compare(id("Firefox"), "");
    }

    function test_homeTarget() {
        const apps = Identity.catalogue([{id:"app.a", wmClass:"AliasA"}, {id:"app.b"}], "/test");
        const window = (id, desktop, app) => Identity.identify({id, pid:id, desktop, app, closeable:true}, apps);
        const a = window(1, "app.a", "Runtime");
        const b = window(2, "app.b", "Runtime");
        const selected = Identity.target([b, a], "app.a");
        compare(selected.id, 1);
        verify(selected.closeable);
        verify(!Identity.target([a, window(3, "", "AliasA")], "app.a").closeable);
        verify(!Identity.target([a, window(4, "app.b", "AliasA")], "app.a").closeable);
        verify(selected.closeable);
        compare(Identity.target([b], "app.a"), null);
    }

    function test_runningProjection() {
        const apps = [{id:"firefox"}, {id:"calculator"}, {id:"other"}];
        const saved = [apps[1]];
        const visible = PersonalTools.withRunning(saved, apps, id => id !== "other");
        compare(visible.map(a => a.id), ["calculator","firefox"]);
        verify(visible[1].temporary);
        compare(saved.length, 1);
        verify(!apps[0].temporary);
        compare(PersonalTools.withRunning(saved, apps, () => false), saved);
    }

    function test_installedApplications() {
        const browser = { id: "firefox", name: "Firefox", icon: "firefox" };
        const nativeClient = { id: "chatgpt", name: "ChatGPT", icon: "chatgpt" };
        const localSend = { id: "LocalSend", name: "LocalSend" };
        const wormhole = { id: "org.spacesos.filedrop", name: "Wormhole" };
        const installed = [browser, nativeClient, localSend, wormhole,
            { id: "org.gnome.Console", name: "Console" },
            { id: "org.centaur.Gtk4", name: "Centaur" },
            { id: "org.gnome.Nautilus", name: "Files" },
            { id: "com.example.Inkpad", name: "Inkpad", icon: "inkpad" }];
        const tools = defaults(installed, true);
        compare(tools.map(app => app.name), ["ChatGPT", "Console", "Centaur", "Wormhole", "Files", "Inkpad", "Materials Studio"]);
        compare(tools[0].id, "chatgpt");
        compare(tools[0].icon, "chatgpt");
        compare(defaults([localSend])[0].id, "LocalSend");
        compare(defaults([nativeClient], true)[0].id, "chatgpt");
        compare(defaults([browser]).length, 0);
        compare(defaults([browser], true)[0].id, "chatgpt");
        compare(defaults([], true)[0].name, "ChatGPT");
    }

    function test_catalogueAndPinsAreIndependent() {
        const rows = PersonalTools.installed([
            {id:"firefox", name:"Firefox", categories:["WebBrowser", "Network"]},
            {id:"chatgpt", name:"ChatGPT", categories:["Utility"]},
            {id:"unlisted", name:"Unpinned Calculator", categories:["Utility", "GTK"]}
        ], true);
        compare(PersonalTools.pins(rows, [], true), []);
        compare(PersonalTools.pins(rows, ["missing", "firefox", "firefox"], true).map(a=>a.id), ["firefox"]);
        compare(PersonalTools.filter(rows, " CALC ", "Utilities").map(a=>a.id), ["unlisted"]);
        compare(PersonalTools.filter(rows, "calc", "Browsers"), []);
        compare(PersonalTools.filter(rows, "", "Browsers").map(a=>a.id), ["firefox"]);
        compare(rows.map(a=>a.id), ["chatgpt", "firefox", "org.spacesos.Materials", "unlisted"]);
        compare(PersonalTools.installed([], false), []);
    }

    function test_windowIdentity() {
        verify(Identity.isClient("chatgpt", "/profile"));
        verify(Identity.isClient("chatgpt (/profile/Codex)", "/profile"));
        for (const id of ["firefox", "ChatGPT", "org.spacesos.ChatElsewhere",
                          "chatgpt (/other/Codex)", "chatgpt (/profile/Codex) preview"])
            verify(!Identity.isClient(id, "/profile"));
    }

    function test_deployedInkpad() {
        const app = { id: "org.centaur.App" + "a".repeat(32), name: "Inkpad Test", icon: "/app/icon.png" };
        compare(defaults([app])[0].id, app.id);
        verify(defaults([app])[0].inkpad);
        compare(defaults([Object.assign({}, app, { id: "unrelated" })]).length, 0);
        verify(defaults([Object.assign({}, app, { icon: "" })])[0].inkpad);
        compare(defaults([{ id: "", name: "Inkpad" }]).length, 0);
    }
}
