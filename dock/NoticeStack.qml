import QtQuick
import QtQuick.Controls.Basic
import Quickshell.Services.Notifications

Flickable {
    id: stack
    required property DesktopState desktop
    required property bool permitted
    required property int limit
    required property bool expanded
    // Keep local capture results out of the public notification service and
    // its history. There is only one passive slot, even for rapid presses.
    property string receipt: ""
    Timer { id: receiptLife; onTriggered: stack.receipt = "" }
    onPermittedChanged: if (!permitted) {
        receiptLife.stop();
        receipt = "";
    }
    Connections {
        target: stack.desktop.files
        function onScreenshot(result: string): void {
            if (!stack.permitted) return;
            stack.receipt = result;
            receiptLife.interval = result === "saved" ? 1650 : 3200;
            receiptLife.restart();
        }
    }
    function focusNewest(): void {
        if (count && expanded) cards[0].forceActiveFocus(Qt.TabFocusReason);
    }
    property var cards: []
    readonly property int count: permitted ? cards.length : 0
    readonly property real total: cards.reduce((sum, card) => sum + card.height + 8, 0)
    height: count ? Math.min(limit, expanded ? total - 8 : cards[0].height) : 0
    contentWidth: width
    contentHeight: expanded ? Math.max(0, total - 8) : height
    clip: true
    visible: count > 0
    interactive: expanded && contentHeight > height
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollBar { width: 5 }
    onExpandedChanged: contentY = 0
    function remove(card): void {
        if (!cards.includes(card)) return;
        cards = cards.filter(other => other !== card);
        card.destroy();
        returnToBounds();
    }
    function promote(card): void {
        if (cards[0] !== card) cards = [card, ...cards.filter(other => other !== card)];
        if (!dragging) contentY = 0;
    }
    function offset(card): real {
        let top = 0;
        for (const other of cards) {
            if (other === card) break;
            top += other.height + 8;
        }
        return top;
    }
    Component { id: template; NoticeCard {} }
    // Loaded only by the real Home session. The same delegates own expiry
    // across sidebar toggles. Replacing an ID refreshes just that delegate.
    NotificationServer {
        id: service
        keepOnReload: false
        bodySupported: true
        bodyMarkupSupported: false
        actionsSupported: true
        imageSupported: true
        persistenceSupported: true
        onNotification: notice => {
            // The session currently has exactly one Home. A notification
            // received outside that confirmed context has no safe destination.
            if (!desktop.personal || !desktop.approvedScreen) return;
            notice.tracked = true;
            const current = stack.cards.find(card => card.notice?.id === notice.id);
            const card = current || template.createObject(stack.contentItem, {stack,notice});
            if (current) card.notice = notice;
            card.renew();
        }
    }
}
