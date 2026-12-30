import QtQuick

Rectangle {
    id: map
    required property var camera
    required property var room
    width:128; height:88; radius:10; color:"#c129302f"
    border.color:"#55ffffff"
    Item {
        x:7; y:6; width:114; height:76; clip:true
        readonly property real unit: width/map.camera.worldWidth
        Repeater {
            model: map.room.keys
            Rectangle {
                required property string modelData
                readonly property var item: map.room.objects[modelData]
                readonly property var pose: map.room.holds[modelData] ?? item
                x: pose.x*parent.unit; y: pose.y*parent.unit
                width: item.w*parent.unit; height: item.h*parent.unit
                color:"#f3c248"
            }
        }
        Rectangle {
            x: -map.camera.left*parent.unit / map.camera.zoom
            y: (map.camera.topInset-map.camera.top)*parent.unit / map.camera.zoom
            width: map.camera.vw*parent.unit/map.camera.zoom
            height: map.camera.vh*parent.unit/map.camera.zoom
            border.color:"white"; color:"#22ffffff"
        }
    }
}
