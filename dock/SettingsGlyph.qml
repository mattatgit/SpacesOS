import QtQuick

// Native line icons. No artwork or personal imagery from the study.
Item {
    required property string section
    required property color ink
    required property url portrait
    id: glyph
    Image {
        id: photo
        anchors.fill: parent
        visible: status === Image.Ready
        source: glyph.section === "user" ? glyph.portrait : ""
        fillMode: Image.PreserveAspectCrop
        smooth: true
    }
    Canvas {
        anchors.fill: parent
        visible: !photo.visible
        property color pen: glyph.ink
        onPenChanged: requestPaint()
        onPaint: {
            const c = getContext("2d");
            c.reset();
            c.scale(width/20,height/20);
            c.strokeStyle = pen; c.fillStyle = pen; c.lineWidth = 1.6;
            c.lineJoin = "round"; c.lineCap = "round";
            function line(...v) {
                c.beginPath(); c.moveTo(v[0],v[1]);
                for(let i=2;i<v.length;i+=2) c.lineTo(v[i],v[i+1]);
                c.stroke();
            }
            function arc(x,y,r,a=0,b=2) {
                c.beginPath(); c.arc(x,y,r,a*Math.PI,b*Math.PI); c.stroke();
            }
            function box(x,y,w,h) { c.beginPath(); c.roundedRect(x,y,w,h,2,2); c.stroke(); }
            switch(glyph.section) {
            case "user": arc(10,6,4); arc(10,18,7,1,2); break;
            case "wifi": for(let r of [3,7,11]) arc(10,16,r,1.24,1.76); c.fillRect(9,15,2,2); break;
            case "bt": line(5,5,15,14,10,18,10,2,15,6,5,15); break;
            case "lock": box(4,8,12,10); arc(10,7.5,4,1,2); line(10,12,10,14); break;
            case "power": box(1,5,16,10); c.fillRect(3,7,9,6); line(19,9,19,11); break;
            case "saver": case "display":
                box(1,3,18,12); line(7,18,13,18);
                if(glyph.section==="saver") line(2,12,7,7,11,11,14,8,18,12);
                break;
            case "sound": line(2,7,6,7,11,3,11,17,6,13,2,13,2,7); arc(11,10,4,-0.26,0.26); arc(11,10,7,-0.26,0.26); break;
            case "look": arc(10,10,8); arc(10,10,8,0.5,1.5); c.fill(); break;
            case "dock": box(1,6,18,9); for(let x of [4,9,14]) c.fillRect(x,9,2,3); break;
            case "pad": box(1,3,18,14); line(4,13,16,13); break;
            case "clock": arc(10,10,8); line(10,5,10,10,14,12); break;
            case "access": arc(10,4,2); line(3,7,10,9,17,7); line(10,9,10,12); line(6,18,10,12,14,18); break;
            default: arc(10,10,8); line(10,9,10,14); c.fillRect(9,5,2,2);
            }
        }
    }
}
