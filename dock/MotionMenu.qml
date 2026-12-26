import QtQuick

// Only instantiated by the nested icon review. The temporary home also
// isolates the existing dock-size command from everyday preferences.
SpacesMenu {
    id: menu
    required property DesktopState desktop
    width: 284
    separateFirst: false

    // Keep the model stable until the popup releases the pointer grab.
    entries: choices()
    onAboutToShow: entries = choices()
    function choice(label: string, value: string, selected: bool): var {
        return [(selected ? "✓  " : "     ") + label, value];
    }
    function choices(): var {
        return [
            choice(qsTr("A    Original icons"), "A", desktop.iconMode === "A"),
            choice(qsTr("B    Arlo + QML Settings"), "B", desktop.iconMode === "B"),
            choice(qsTr("C    Arlo + rendered Settings"), "C", desktop.iconMode === "C"),
            ...[56, 64, 72, 80].map(size => choice(qsTr("Dock   %1 px").arg(size),
                String(size), desktop.profile === size)),
            choice(qsTr("Wallpaper"), "", !desktop.reviewBackdrop),
            choice(qsTr("Light background"), "#ecebe7", desktop.reviewBackdrop === "#ecebe7"),
            choice(qsTr("Dark background"), "#21232a", desktop.reviewBackdrop === "#21232a")
        ];
    }
    onChosen: value => {
        menu.close();
        if (!desktop.motionReview) return;
        if (["A", "B", "C"].includes(value)) desktop.iconMode = value;
        else if (Number(value)) desktop.setProfile(Number(value));
        else desktop.reviewBackdrop = value;
    }
}
