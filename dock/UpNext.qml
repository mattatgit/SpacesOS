import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import Quickshell
import Quickshell.Io
import "IssueIndex.js" as Issues

FocusScope {
    id: widget
    required property DesktopState desktop
    required property Item wallpaper
    required property WidgetPlacement placement
    signal dismissed()
    readonly property alias feed: source
    readonly property alias menu: popup
    readonly property alias style: rest
    readonly property alias field: query
    readonly property bool dark: desktop.library.appearance === "dark"
    readonly property string family: desktop.fontFamily
    readonly property bool motion: desktop.initialized && !desktop.reducedMotion
    readonly property color ink: dark ? "#f7f7f5" : "#171717"
    readonly property color meta: dark ? "#c9cbcc" : "#626468"
    readonly property color press: dark ? "#22ffffff" : "#12161616"
    readonly property color accent: dark ? "#ffb055" : "#cb7412"
    property bool keyboard: false
    property bool searching: false
    property bool pinned: desktop.initialized && Number(desktop.preferences.value("upNext/header",0)) === 1
    readonly property bool engaged: hover.hovered || placement.editing || popup.visible || query.activeFocus
        || (keyboard && activeFocus) || notice.running
    readonly property bool reveal: engaged || pinned
    readonly property var clearance: placement.headerSpace()
    readonly property bool below: clearance.below
    readonly property int extension: clearance.extension
    property real lift: reveal ? extension : 0
    Behavior on lift { NumberAnimation { duration: widget.motion ? 210 : 0; easing.type: Easing.OutCubic } }
    readonly property int columns: width >= 990 ? 4 : width >= 740 ? 3 : width >= 490 ? 2 : 1
    readonly property int perPage: columns * placement.spanY
    property string scope: "Backlog"
    property var previous: null
    property var filters: ({area:"", to:"", status:"", order:"Suggested"})
    readonly property var options: Object.assign({scope, saved:source.saved, query:query.text}, filters)
    readonly property var results: Issues.filter(source.rows,options)
    readonly property int pages: Math.max(1,Math.ceil(results.length/perPage))
    property int page: 0
    readonly property string status: source.state === "limited" ? qsTr("Rate limited")
        : source.state === "offline" ? qsTr("Offline") : ""
    readonly property string empty: source.state === "loading" ? qsTr("Checking GitHub…")
        : status && !source.rows.length ? status + qsTr(" · No cached issues")
        : scope === "Saved" && !source.openSaved ? qsTr("No open saved issues")
        : scope === "Saved" ? qsTr("No matches in Saved")
        : scope === "Backlog" ? qsTr("No matches in Backlog")
        : qsTr("No matching open issues")
    readonly property bool broaden: !!query.text.trim() && !!source.rows.length
        && (scope !== "All open" || !!filters.area || !!filters.status || !!filters.to)
    onPagesChanged: if (page >= pages) page = pages-1
    x: placement.face.x; y: placement.face.y
    width: placement.tileWidth; height: placement.tileHeight
    property bool settled: false
    Behavior on x { enabled: widget.settled && !widget.placement.dragging && widget.motion; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    Behavior on y { enabled: widget.settled && !widget.placement.dragging && widget.motion; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    Behavior on height { enabled: widget.settled && widget.motion; NumberAnimation { duration: 210; easing.type: Easing.OutCubic } }
    UpNextFeed {
        id: source
        active: widget.visible
        interacting: widget.engaged
        settings: widget.desktop.initialized ? widget.desktop.preferences : null
        onReplacing: snapshot => {
            const first = widget.page*widget.perPage;
            const numbers = widget.results.slice(first, first+widget.perPage).map(r => r.number);
            source.rows = snapshot;
            widget.page = Issues.retainedPage(widget.results,numbers,widget.perPage,widget.page);
        }
    }
    WidgetAppearance {
        id: rest; settings: widget.desktop.initialized ? widget.desktop.preferences : null; prefix: "upNext/"
        engaged: widget.engaged; reducedMotion: !widget.motion
        preview: popup.visible && popup.section === "rest"
    }
    function enter() {
        keyboard = true;
        if (results.length) cards.itemAt(0).forceActiveFocus(Qt.TabFocusReason);
        else selector.forceActiveFocus(Qt.TabFocusReason);
    }
    function filter(key, value) {
        filters = key ? Object.assign({},filters,{[key]:value}) : {area:"",to:"",status:"",order:"Suggested"};
        page = 0;
    }
    function selectScope(value) {
        if (value === "Saved") {
            if (scope === "Saved") {
                const old = previous;
                scope = old.scope; filters = old.filters;
                query.text = old.term; searching = old.search;
                page = Math.min(old.page,pages-1);
                return;
            }
            previous = {scope,filters,term:query.text,search:searching,page};
            endSearch();
        }
        scope = value;
        filter();
    }
    function turn(delta) {
        const target = Math.max(0, Math.min(pages-1,page+delta));
        if (target === page) return;
        page = target;
        if (motion) {
            slide.from = delta > 0 ? 24 : -24;
            slide.restart();
        }
    }
    function search() { searching = true; query.forceActiveFocus(); }
    function endSearch() { searching = false; query.clear(); widget.forceActiveFocus(); }
    function moveTile() {
        if (searching) endSearch();
        keyboard = true;
        widget.forceActiveFocus();
        placement.beginKeyboard();
    }
    function notify(message) { toast.text = message; notice.restart(); }
    function copyIssue(issue, to) {
        if (clipboard.running) return;
        clipboard.payload = Issues.request(issue.number,to);
        clipboard.success = to === "Link" ? qsTr("Link copied") : qsTr("Copied for ") + to;
        clipboard.running = true;
    }
    Process {
        id: clipboard
        property string payload
        property string success
        command: ["wl-copy","--type","text/plain"]
        stdinEnabled: true
        onStarted: { write(payload); stdinEnabled = false; }
        onExited: (code,status) => {
            stdinEnabled = true;
            widget.notify(!code && !status ? success : qsTr("Could not copy"));
        }
    }
    onVisibleChanged: {
        settled = false;
        if (visible) Qt.callLater(() => settled = visible);
        else { popup.close(); placement.cancel(); keyboard = false; notice.stop(); }
    }
    Keys.priority: Keys.BeforeItem
    Keys.onPressed: event => {
        keyboard = true;
        if (placement.keyboard) { placement.handleKey(event); return; }
        if (event.key === Qt.Key_Escape) {
            if (placement.dragging) placement.cancel();
            else if (searching) endSearch();
            else { keyboard = false; dismissed(); }
        } else if (event.matches(StandardKey.Find) || (event.key === Qt.Key_Slash && !query.activeFocus)) search();
        else if (query.activeFocus) return;
        else if (event.key === Qt.Key_M) moveTile();
        else if (event.key === Qt.Key_Right || event.key === Qt.Key_Left)
            turn(event.key === Qt.Key_Right ? 1 : -1);
        else return;
        event.accepted = true;
    }
    Keys.onShortcutOverride: event => {
        if (event.key === Qt.Key_Escape && activeFocus) event.accepted = true;
    }
    onActiveFocusChanged: if (!activeFocus && !popup.visible) {
        keyboard = false;
        if (placement.keyboard) placement.cancel();
    }
    // Hover includes the extension only while it is revealed. Sample the
    // wallpaper under the face, never another application's surface.
    Item {
        id: footprint
        width: widget.width; height: widget.height+widget.lift
        y: widget.below ? 0 : -widget.lift
        HoverHandler { id: hover }
        Loader {
            anchors.fill: parent
            active: widget.visible && !rest.solid
            sourceComponent: Item {
                ShaderEffectSource {
                    id: sample
                    anchors.fill: parent; visible: false
                    sourceItem: widget.wallpaper
                    sourceRect: Qt.rect(widget.x, widget.y+footprint.y, width, height)
                }
                Rectangle {
                    id: rounded
                    anchors.fill: parent; radius: 24; visible: false; layer.enabled: true
                }
                MultiEffect {
                    anchors.fill: parent; source: sample
                    maskEnabled: true; maskSource: rounded
                    blurEnabled: true; blurMax: 32; blur: widget.engaged ? 0.82 : 0.19
                    autoPaddingEnabled: false
                    Behavior on blur { NumberAnimation { duration: rest.duration } }
                }
            }
        }
        Item {
            anchors.fill: parent; anchors.margins: -26
            layer.enabled: widget.visible
            opacity: rest.fade
            Item {
                x: 26; y: 26-footprint.y; width: widget.width; height: widget.height
                Rectangle {
                    id: sheet
                    y: widget.below ? 0 : -widget.lift; width: widget.width; height: widget.height+widget.lift
                    radius: 24; color: widget.dark ? (rest.solid ? "#1b1c1c" : "#de1b1c1c")
                        : (rest.solid ? "#eeeeee" : "#daeeeeee")
                    border.width: widget.placement.keyboard ? 2 : 1
                    border.color: widget.placement.keyboard ? widget.ink : widget.dark ? "#26ffffff" : "#21000000"
                    layer.enabled: true
                    layer.effect: MultiEffect {
                        shadowEnabled: true; shadowColor: "#240b0d0f"; shadowBlur: 0.6
                        shadowVerticalOffset: 6; autoPaddingEnabled: true
                    }
                }
                Item {
                    id: rail
                    property real offset: 0
                    NumberAnimation on offset { id: slide; running: false; to: 0; duration: 185; easing.type: Easing.OutCubic }
                    anchors.fill: parent; anchors.margins: 8
                    clip: true
                    readonly property real gap: 40 / 3
                    readonly property real cell: (width - (widget.columns-1)*gap)/widget.columns
                    readonly property real track: widget.placement.spanY === 2 ? 158 : 144
                    Repeater {
                        id: cards
                        model: widget.perPage
                        IssueCard {
                            required property int index
                            host: widget
                            objectName: "card"+index
                            issue: widget.results[widget.page * widget.perPage + index] ?? null
                            x: rail.offset + (index % widget.columns) * (rail.cell+rail.gap)
                            y: Math.floor(index/widget.columns) * (rail.track+12)
                            width: rail.cell; height: rail.track
                            Behavior on height { NumberAnimation { duration: widget.motion ? 210 : 0; easing.type: Easing.OutCubic } }
                        }
                    }
                    Column {
                        anchors.centerIn: parent; width: parent.width-12; spacing: 8
                        visible: !widget.results.length
                        Text {
                            width: parent.width; text: widget.empty
                            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap
                            font.family: widget.family; font.pixelSize: 15; color: widget.ink
                        }
                        NextButton {
                            objectName: "broaden"
                            visible: widget.broaden; host: widget
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: qsTr("Search all open issues")
                            pixels: rail.width < 200 ? 11 : 13
                            paddingX: 6; normal: widget.press
                            onClicked: { widget.selectScope("All open"); widget.search(); }
                        }
                    }
                    WheelHandler {
                        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                        orientation: Qt.Horizontal
                        onWheel: event => {
                            if (!pause.running) {
                                widget.turn(event.angleDelta.x < 0 ? 1 : -1);
                                pause.start();
                            }
                        }
                    }
                    Timer { id: pause; interval: 340 }
                }
                Item {
                    id: header
                    objectName: "header"
                    x: 8; width: parent.width-16; height: Math.max(32,widget.extension+8)
                    y: widget.below ? widget.height-height+widget.lift : -widget.lift
                    opacity: widget.extension ? widget.lift/widget.extension : Number(widget.reveal)
                    visible: opacity > 0
                    enabled: widget.reveal
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                        property point start
                        id: dragHandle
                        property bool eligible
                        onPressed: event => {
                            widget.forceActiveFocus();
                            start = mapToItem(null,event.x,event.y); eligible = true;
                        }
                        onPositionChanged: event => {
                            if (!pressed || !eligible) return;
                            const pt = mapToItem(null,event.x,event.y), dx = pt.x-start.x, dy = pt.y-start.y;
                            if (!widget.placement.dragging && Math.hypot(dx,dy)<Qt.styleHints.startDragDistance) return;
                            widget.placement.drag(dx,dy);
                        }
                        onReleased: if (widget.placement.dragging) widget.placement.commit()
                        onCanceled: widget.placement.cancel()
                        Connections {
                            target: widget.placement
                            function onDraggingChanged() { if (!widget.placement.dragging) dragHandle.eligible = false; }
                        }
                    }
                    Row {
                        x: 16; anchors.verticalCenter: parent.verticalCenter; spacing: 13
                        visible: controls.x > width + 22
                        Text {
                            text: "Up Next"; font.family: widget.family; font.pixelSize: 18
                            font.variableAxes: ({"wght":600}); color: widget.ink
                            anchors.verticalCenter: parent.verticalCenter
                        }
                        Rectangle { width: 1; height: 16; anchors.verticalCenter: parent.verticalCenter; color: widget.dark ? "#26ffffff" : "#22181915" }
                        NextButton {
                            host: widget; symbol:"issue"; text: "SpacesOS"; arrow: true; pixels:14; weight:540
                            paddingX: 0; objectName: "source"
                            onClicked: popup.show(this,"source")
                        }
                        Text {
                            visible: !!text; text: widget.status; color: widget.meta; font.family: widget.family
                            font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter
                        }
                    }
                    Row {
                        id: controls
                        anchors.right: parent.right; anchors.rightMargin: 5; anchors.verticalCenter: parent.verticalCenter; spacing: 4
                        readonly property bool narrow: header.width < 580
                        readonly property bool tiny: header.width < 320
                        NextButton {
                            host: widget; objectName: "saved"; symbol:"star"
                            visible: !controls.tiny && (!controls.narrow || !widget.searching)
                            selected: widget.scope === "Saved"
                            text: controls.narrow ? "" : "Saved"
                            count: !controls.narrow && source.openSaved ? String(source.openSaved) : ""
                            Accessible.name: selected ? qsTr("Return to previous view") : qsTr("Saved")
                            onClicked: widget.selectScope("Saved")
                        }
                        NextButton {
                            id: selector
                            host: widget; objectName: "selector"; arrow: true
                            text: controls.narrow ? "" : widget.scope === "Saved" ? widget.previous.scope : widget.scope
                            symbol: controls.narrow ? "down" : ""
                            visible: !controls.tiny && !(controls.narrow && widget.searching)
                            selected: widget.scope !== "Saved"
                            count: selected && !controls.narrow ? String(widget.results.length) : ""
                            Accessible.name: qsTr("Choose issues")
                            onClicked: popup.show(this,"scope")
                        }
                        Row {
                            spacing: 2
                            Rectangle {
                                width: widget.searching ? Math.min(220,header.width-(controls.tiny ? 40 : controls.narrow ? 146 : 360)) : 31
                                height: 30; color: widget.searching ? (widget.dark ? "#393a3b" : "white") : "transparent"
                                radius: 8; clip: true
                                Behavior on width { NumberAnimation { duration: widget.motion ? 185 : 0; easing.type: Easing.OutCubic } }
                                NextButton {
                                    host: widget; symbol:"search"; objectName:"find"
                                    Accessible.name: qsTr("Search issues"); onClicked: widget.search()
                                }
                                TextField {
                                    id: query
                                    visible: widget.searching
                                    x: 30; width: Math.max(0,parent.width-54); height: 30
                                    font.family: widget.family; font.pixelSize: 14; color: widget.ink
                                    padding: 0; background: Item {}
                                    placeholderText: qsTr("Find issue"); placeholderTextColor: widget.meta
                                    onTextChanged: widget.page = 0
                                    Keys.onEscapePressed: widget.endSearch()
                                    onAccepted: if (widget.results.length) widget.enter()
                                }
                                NextButton {
                                    visible: widget.searching; width: 24; anchors.right: parent.right
                                    host: widget; symbol: "clear"; iconSize: 14
                                    Accessible.name: qsTr("Close search"); onClicked: widget.endSearch()
                                }
                            }
                            NextButton {
                                host: widget; symbol:"filter"; objectName:"filter"; visible: !controls.tiny
                                Accessible.name: qsTr("Filters"); onClicked: popup.show(this,"filter")
                                Rectangle {
                                    x: 23; y: 4; width: 6; height: 6; radius: 3; color: "#eb7829"
                                    visible: !!(widget.filters.area || widget.filters.to || widget.filters.status || widget.filters.order !== "Suggested")
                                }
                            }
                            NextButton {
                                host: widget; symbol:"layout"; objectName:"layout"
                                Accessible.name: qsTr("Widget layout"); onClicked: popup.show(this,"layout")
                            }
                        }
                        Row {
                            visible: !controls.tiny
                            Rectangle { width:1; height:16; anchors.verticalCenter: parent.verticalCenter; color:widget.dark ? "#26ffffff" : "#22181915" }
                            NextButton {
                                host: widget; symbol:"left"; enabled: widget.page>0; objectName:"prev"
                                Accessible.name: qsTr("Previous page"); onClicked: widget.turn(-1)
                            }
                            Text {
                                visible: !controls.narrow; width: 34; anchors.verticalCenter: parent.verticalCenter
                                text: (widget.page+1) + " / " + widget.pages; color: widget.meta; horizontalAlignment: Text.AlignHCenter
                                font.family: widget.family; font.pixelSize: 13; font.variableAxes: ({"wght":480})
                            }
                            NextButton {
                                host: widget; symbol:"right"; objectName:"next"; enabled: widget.page+1<widget.pages
                                Accessible.name: qsTr("Next page"); onClicked: widget.turn(1)
                            }
                        }
                    }
                }
            }
        }
    }
    NextMenu { id: popup; host: widget }
    Timer { id: notice; interval: 1400 }
    Rectangle {
        visible: notice.running; width: toast.implicitWidth+26; height: 30; radius: 15
        color: widget.dark ? "#fafafa" : "#242525"
        anchors.horizontalCenter: parent.horizontalCenter; y: widget.height-height-10
        Text { id: toast; anchors.centerIn: parent; font.family: widget.family; font.pixelSize: 13; color: widget.dark ? "#222222" : "white" }
    }
}
