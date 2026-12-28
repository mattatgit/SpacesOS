// SPDX-License-Identifier: GPL-2.0-or-later
import QtQuick
import org.kde.plasma.private.battery

BatteryArtwork {
    readonly property BatteryControlModel power: BatteryControlModel {}
    visible: power.hasInternalBatteries
    level: power.percent
    charging: power.state === BatteryControlModel.Charging
    full: power.state === BatteryControlModel.FullyCharged
    Accessible.name: qsTr("Battery %1%").arg(power.percent)
}
