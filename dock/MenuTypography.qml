import QtQuick

QtObject {
    required property string tightFamily
    required property string interFamily

    // Set both the semantic weight and the variable font's actual axis.
    property font label
    label.family: tightFamily
    label.pixelSize: 14
    label.weight: Font.Medium
    label.variableAxes: ({ "wght": 500 })

    property font heading
    heading.family: tightFamily
    heading.pixelSize: 14
    heading.weight: Font.DemiBold
    heading.variableAxes: ({ "wght": 600 })

    property font appName
    appName.family: tightFamily
    appName.pixelSize: 14
    appName.weight: Font.Bold
    appName.variableAxes: ({ "wght": 700 })

    property font row
    row.family: tightFamily
    row.pixelSize: 12
    row.weight: Font.Medium
    row.variableAxes: ({ "wght": 500 })

    property font privacy
    privacy.family: interFamily
    privacy.pixelSize: 14
    privacy.weight: Font.Medium
}
