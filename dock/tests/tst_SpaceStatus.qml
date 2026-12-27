import QtQuick
import QtTest
import ".."

Item {
    width: 640; height: 360
    SpaceStatus {
        id: button
        x: 500
        space: ({id:"home", title:"Home", access:"Personal"})
        surface: null
        confirmed: true
        heading: font
    }
    TestCase {
        name: "SpaceStatus"
        when: windowShown
        function test_confirmedTypes() {
            compare(button.label, "Home");
            button.space = {id:"private",title:"A very long private Space name ".repeat(4),access:"Private"};
            compare(button.label, "Space");
            verify(button.Accessible.name.includes(button.space.title));
            button.activated();
            tryVerify(() => button.managing);
            button.space = {id:"ithos",title:"Ithos Studio",access:"Shared"};
            tryVerify(() => !button.managing);
            compare(button.label, "Shared");
            button.activated();
            tryVerify(() => button.managing);
            button.confirmed = false;
            tryVerify(() => !button.managing);
            compare(button.label, "…");
            verify(!button.enabled);
        }
    }
}
