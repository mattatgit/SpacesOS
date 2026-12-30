import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Quickshell

FloatingWindow {
    id: editor
    required property MaterialLibrary studio
    title: qsTr("Materials Studio")
    color: "#f7f7f9"
    implicitWidth: 354; implicitHeight: 604
    minimumSize: Qt.size(350, 400)
    onClosed: {
        studio.editorOpen = false;
        if (Quickshell.env("SPACES_STUDIO") === "1") Qt.quit();
    }
    readonly property color ink: "#202026"
    readonly property color muted: "#646471"
    readonly property color accent: "#5234dc"
    readonly property string family: studio.desktop.fontFamily
    readonly property bool glass: studio.role === "dock" || studio.role === "arlo"
    readonly property bool editable: !studio.compare && !studio.pending
    readonly property bool overlayEnabled: studio.live && !(glass && studio.preview === "Olive") && studio.role !== "menu"
    readonly property bool validName: /^[a-zA-Z0-9][a-zA-Z0-9 _-]{0,39}$/.test(nameField.text.trim())

    component Caption: Text {
        font.family: editor.family; font.pixelSize: 13
        color: editor.ink
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }
    component Chip: Button {
        id: chip
        property bool chosen: false
        implicitHeight: 29
        implicitWidth: Math.max(44, contentItem.implicitWidth + 18)
        opacity: enabled ? 1 : 0.42
        background: Rectangle {
            radius: 7
            color: chip.chosen ? editor.accent : chip.hovered ? "#ece8ff" : "white"
            border.color: chip.visualFocus ? editor.accent : chip.chosen ? editor.accent : "#dcdce5"
        }
        contentItem: Caption {
            text: chip.text; font.weight: Font.Medium
            horizontalAlignment: Text.AlignHCenter
            color: chip.chosen ? "white" : editor.ink
        }
    }
    component Field: TextField {
        id: field
        implicitHeight: 28
        font.family: editor.family; font.pixelSize: 13
        color: editor.ink; selectByMouse: true
        leftPadding: 7; rightPadding: 7
        background: Rectangle {
            radius: 6; color: "white"
            border.color: field.activeFocus ? editor.accent : "#dcdce5"
        }
        onAccepted: focus = false
    }
    component Section: Caption {
        width: form.width; height: 32
        font.weight: Font.DemiBold; font.pixelSize: 14
        verticalAlignment: Text.AlignBottom
        bottomPadding: 4
    }
    component Hint: Caption {
        width: form.width
        font.pixelSize: 12; color: editor.muted; wrapMode: Text.WordWrap
    }
    component Adjustment: RowLayout {
        id: adj
        required property string label
        required property string field
        property bool global: false
        readonly property var bounds: studio.limits[field] ?? [0,100]
        readonly property real reading: (global ? studio.displayed.effect : studio.selected)[field] ?? 0
        width: form.width; height: 34; spacing: 9
        opacity: enabled ? 1 : 0.45
        Caption { text: adj.label; Layout.preferredWidth: 105 }
        Slider {
            id: slider
            Layout.fillWidth: true
            Accessible.name: adj.label
            from: adj.bounds[0]; to: adj.bounds[1]; stepSize: adj.field === "edge" ? 0.1 : 1
            value: adj.reading
            onMoved: studio.edit(adj.field, Math.round(value * 10) / 10)
            background: Rectangle {
                x: slider.leftPadding; y: (slider.height - height)/2
                width: slider.availableWidth; height: 4; radius: 2; color: "#dddde6"
                Rectangle { width: parent.width * slider.visualPosition; height: 4; radius: 2; color: editor.accent }
            }
            handle: Rectangle {
                x: slider.leftPadding + (slider.availableWidth - width) * slider.visualPosition
                y: (slider.height-height)/2
                implicitWidth: 15; implicitHeight: 15; radius: 8; color: "white"
                border.width: slider.pressed || slider.visualFocus ? 3 : 1.5; border.color: editor.accent
            }
        }
        Field {
            id: numberField
            Accessible.name: adj.label
            Layout.preferredWidth: 53; horizontalAlignment: Text.AlignRight
            inputMethodHints: Qt.ImhFormattedNumbersOnly
            text: String(adj.reading)
            onEditingFinished: {
                const n = Number(text);
                if (text.trim() && (!adj.global || Number.isInteger(n))) studio.edit(adj.field,n);
                text = Qt.binding(() => String(adj.reading));
            }
        }
    }
    component Colour: RowLayout {
        id: colour
        required property string label
        required property string field
        width: form.width; height: 34; spacing: 9
        opacity: enabled ? 1 : 0.45
        Caption { Layout.fillWidth: true; text: colour.label }
        Repeater {
            model: ["#000000","#FFFFFF","#939393","#6E7656"]
            delegate: AbstractButton {
                required property string modelData
                implicitWidth: 18; implicitHeight: 18
                Accessible.name: colour.label + " " + modelData
                onClicked: studio.edit(colour.field,modelData)
                background: Rectangle { radius: 9; color: parent.modelData; border.color: parent.visualFocus ? editor.accent : "#30000000" }
            }
        }
        Rectangle { width: 25; height: 22; radius: 5; color: studio.selected[colour.field]; border.color: "#20000000" }
        Field {
            Layout.preferredWidth: 78
            Accessible.name: colour.label + " hex"
            text: studio.selected[colour.field]; maximumLength: 7
            onEditingFinished: {
                studio.edit(colour.field, text.toUpperCase());
                text = Qt.binding(() => studio.selected[colour.field]);
            }
        }
    }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 14; spacing: 9
        enabled: !studio.replacement && !studio.pending
        RowLayout {
            spacing: 6
            ComboBox {
                id: roleChoice
                Layout.fillWidth: true; implicitHeight: 31
                font.family: editor.family; font.pixelSize: 14
                Accessible.name: qsTr("Material role")
                model: studio.labels; currentIndex: studio.roles.indexOf(studio.role)
                onActivated: index => { studio.choose(studio.roles[index]); scroll.contentY = 0; }
            }
            Repeater {
                model: ["Light", "Dark"]
                Chip {
                    required property string modelData
                    text: modelData
                    enabled: !editor.glass && studio.role !== "widget"
                    chosen: !editor.glass && (studio.role === "widget" ? modelData==="Light" : studio.appearance === modelData.toLowerCase())
                    onClicked: studio.appearance = modelData.toLowerCase()
                }
            }
        }
        RowLayout {
            spacing: 5
            Repeater {
                model: ["Live", "Opaque", "Olive"]
                Chip {
                    required property string modelData
                    text: modelData
                    chosen: studio.available ? studio.preview === modelData : modelData === "Opaque"
                    enabled: modelData === "Opaque" || (studio.available && (editor.glass || modelData !== "Olive"))
                    onClicked: studio.preview = modelData
                }
            }
            Item { Layout.fillWidth: true }
            Chip { text: studio.compare ? qsTr("View edits") : qsTr("View saved"); chosen: studio.compare; onClicked: studio.compare = !studio.compare }
        }
        RowLayout {
            Layout.fillWidth: true
            Caption {
                visible: !lighter.visible
                text: studio.optical[studio.roles.indexOf(studio.role)] + qsTr(" px reference")
                color: editor.muted; Layout.fillWidth: true
            }
            Chip {
                id: lighter
                text: qsTr("Lighter")
                Accessible.name: qsTr("Try lighter dock and menu bar")
                visible: studio.role === "dock" || studio.role === "bar"
                enabled: editor.editable && studio.available
                onClicked: studio.lighter()
            }
            Item { visible: lighter.visible; Layout.fillWidth: true }
            Chip {
                visible: !studio.desktop.kwinLogin
                text: qsTr("Scene…")
                onClicked: scenes.open()
                Menu {
                    id: scenes
                    popupType: Popup.Window
                    y: parent.height
                    font.family: editor.family; font.pixelSize: 13
                    MenuItem { text: qsTr("Colour study"); onTriggered: studio.desktop.compositor.launch("colour") }
                    MenuItem { text: qsTr("White document"); onTriggered: studio.desktop.compositor.launch("org.spacesos.Notes") }
                    MenuItem { text: qsTr("Scrolling terminal"); onTriggered: studio.desktop.compositor.launch("terminal") }
                    MenuSeparator {}
                    MenuItem { text: qsTr("56 px dock"); onTriggered: studio.desktop.setProfile(56) }
                    MenuItem { text: qsTr("64 px dock"); onTriggered: studio.desktop.setProfile(64) }
                    MenuItem { text: qsTr("80 px dock"); onTriggered: studio.desktop.setProfile(80) }
                }
            }
            Chip { visible: !studio.desktop.kwinLogin; text: qsTr("Sample reply"); onClicked: studio.sample() }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: "#dddde5" }
        Flickable {
            id: scroll
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: width; contentHeight: form.implicitHeight + 10
            clip: true; boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            Column {
                id: form
                width: scroll.width - 9
                enabled: editor.editable
                Hint {
                    text: !studio.available ? qsTr("Effects unavailable. Using opaque colours until the next launch.")
                        : studio.desktop.kwinLogin ? qsTr("Global blur is fixed in this login. Surface edits are live.")
                        : studio.role === "menu" ? qsTr("Native popups use an opaque backing. Open the Spaces menu to compare.")
                        : studio.role === "widget" ? qsTr("Light sample only. The dark design is pending.")
                        : qsTr("KWin applies one blur and saturation to all live regions.")
                }
                Section { text: qsTr("Compositor  ·  global") }
                Adjustment { label: qsTr("Blur step"); field: "strength"; global: true; enabled: studio.live && !studio.desktop.kwinLogin }
                Adjustment { label: qsTr("Saturation %"); field: "saturation"; global: true; enabled: studio.live && !studio.desktop.kwinLogin }
                Adjustment { label: qsTr("Luminosity"); field: "luminosity"; enabled: false }
                Hint { text: qsTr("KWin has no scene luminosity control. Blur steps are not pixels.") }
                Section { text: qsTr("Surface  ·  per region") }
                Colour { label: qsTr("Overlay"); field: "tint"; enabled: editor.overlayEnabled }
                Adjustment { label: qsTr("Opacity %"); field: "opacity"; enabled: editor.overlayEnabled }
                Adjustment { label: qsTr("Radius px"); field: "radius" }
                Adjustment { label: qsTr("Smoothing"); field: "smoothing"; enabled: false }
                Hint { text: qsTr("Round masks only. Continuous corner smoothing is unavailable.") }
                Section { text: qsTr("Outline") }
                Adjustment { label: qsTr("Width px"); field: "edge" }
                Adjustment { label: qsTr("Opacity %"); field: "edgeOpacity" }
                Colour { label: qsTr("Start"); field: "first" }
                CheckBox {
                    text: qsTr("Linear gradient"); font.family: editor.family; font.pixelSize: 13
                    checked: studio.selected.gradient; onToggled: studio.edit("gradient",checked)
                }
                Colour { label: qsTr("End"); field: "last"; enabled: studio.selected.gradient }
                Section { text: qsTr("Shadow") }
                Colour { label: qsTr("Colour"); field: "shadow" }
                Adjustment { label: qsTr("Opacity %"); field: "shadowOpacity" }
                Adjustment { label: qsTr("Blur px"); field: "shadowBlur" }
                Adjustment { label: qsTr("Horizontal px"); field: "dx" }
                Adjustment { label: qsTr("Vertical px"); field: "dy" }
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: "#dddde5" }
        RowLayout {
            spacing: 5
            Field {
                id: nameField
                Layout.fillWidth: true; maximumLength: 40
                placeholderText: qsTr("Preset name")
                Accessible.name: placeholderText
                text: studio.preset
                onTextEdited: studio.preset = text
            }
            ComboBox {
                Layout.preferredWidth: 107; implicitHeight: 28
                model: studio.names; currentIndex: -1
                font.family: editor.family; font.pixelSize: 12
                displayText: qsTr("Load…")
                enabled: count > 0 && !studio.pending
                popup.popupType: Popup.Item
                popup.height: Math.min(200, count * 32 + 2)
                popup.y: -popup.height
                popup.width: 200
                popup.x: width - popup.width
                delegate: ItemDelegate {
                    required property string modelData
                    width: 198; height: 32
                    font.family: editor.family; font.pixelSize: 13
                    text: modelData
                }
                onActivated: index => {
                    const selected = studio.names[index];
                    currentIndex = -1;
                    studio.request("load", selected);
                }
            }
        }
        RowLayout {
            spacing: 5
            Chip { text: qsTr("Save"); chosen: true; enabled: editor.validName && editor.editable; onClicked: studio.request("save",nameField.text.trim()) }
            Chip { text: qsTr("Export"); enabled: editor.validName && editor.editable; onClicked: studio.request("export",nameField.text.trim()) }
            Item { Layout.fillWidth: true }
            Chip { text: qsTr("Revert"); enabled: studio.dirty; onClicked: studio.revert() }
            Chip { text: qsTr("Reset role"); onClicked: studio.resetRole() }
        }
        Caption {
            Layout.fillWidth: true; color: editor.muted; font.pixelSize: 12; wrapMode: Text.WordWrap
            text: studio.notice || (studio.compare ? qsTr("Comparing with saved values") : studio.dirty ? qsTr("Unsaved edits") : qsTr("Local presets  ·  only material values are saved"))
        }
    }
    Rectangle {
        anchors.fill: parent
        visible: !!studio.replacement
        color: "#600e1020"
        MouseArea { anchors.fill: parent }
        Rectangle {
            anchors.centerIn: parent
            width: parent.width - 28; height: 202; radius: 14; color: "#f7f7f9"
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 16; spacing: 7
                enabled: !studio.pending
                Caption { text: qsTr("Save your edits first?"); font.pixelSize: 18; font.weight: Font.DemiBold }
                Caption {
                    Layout.fillWidth: true
                    text: qsTr("Loading %1 will replace this draft.").arg(studio.replacement?.name ?? "")
                    elide: Text.ElideRight
                }
                Field {
                    id: destination
                    Layout.fillWidth: true
                    maximumLength: 40
                    placeholderText: qsTr("Save current preset as…")
                    Connections {
                        target: studio
                        function onReplacementChanged(): void { destination.text = studio.preset; }
                    }
                }
                Caption {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    text: studio.notice || qsTr("Discard keeps the last saved version.")
                    font.pixelSize: 12; wrapMode: Text.WordWrap
                    color: studio.notice ? "#9c2a22" : editor.muted
                }
                RowLayout {
                    Layout.fillWidth: true
                    Chip { text: qsTr("Cancel"); onClicked: studio.decide("cancel") }
                    Item { Layout.fillWidth: true }
                    Chip { text: qsTr("Discard"); onClicked: studio.decide("discard") }
                    Chip {
                        text: qsTr("Save"); chosen: true
                        enabled: /^[a-zA-Z0-9][a-zA-Z0-9 _-]{0,39}$/.test(destination.text.trim())
                        onClicked: studio.decide("save", destination.text.trim())
                    }
                }
            }
        }
        Shortcut { sequence: "Escape"; enabled: !!studio.replacement; onActivated: studio.decide("cancel") }
    }
}
