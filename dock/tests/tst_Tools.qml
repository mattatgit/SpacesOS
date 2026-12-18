import QtQuick
import QtTest
import "../PersonalTools.js" as PersonalTools

TestCase {
    name: "PersonalTools"

    function test_installedApplications() {
        const browser = { id: "firefox", name: "Firefox", icon: "firefox" };
        const nativeClient = { id: "chatgpt", name: "ChatGPT", icon: "chatgpt" };
        const localSend = { id: "LocalSend", name: "LocalSend" };
        const wormhole = { id: "org.spacesos.filedrop", name: "Wormhole" };
        const installed = [browser, nativeClient, localSend, wormhole,
            { id: "org.gnome.Console", name: "Console" },
            { id: "org.centaur.Gtk4", name: "Centaur" },
            { id: "org.gnome.Nautilus", name: "Files" },
            { id: "com.example.Inkpad", name: "Inkpad" }];
        const tools = PersonalTools.catalogue(installed);
        compare(tools.map(app => app.name), ["ChatGPT", "Console", "Centaur", "Wormhole", "Files", "Inkpad"]);
        compare(tools[0].id, "firefox");
        compare(tools[0].icon, "chatgpt");
        compare(PersonalTools.catalogue([localSend])[0].id, "LocalSend");
        compare(PersonalTools.catalogue([nativeClient]).length, 0);
    }
}
