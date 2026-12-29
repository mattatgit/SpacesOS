import QtQuick

// Original geometric print studies. Draw once in paper coordinates.
Rectangle {
    id: paper
    required property string edition
    property string title: "Afterlight"
    property color tone: "#ff643e"
    readonly property bool cover: edition === "sleeve"
    readonly property string heading: ({dawn:"Solstice",tide:"Low Tide",fold:"Tectonic",echo:"Signal",orbit:"Orbit",wave:"Folds"})[edition] ?? title
    readonly property color ink: edition === "tide" || edition === "orbit" ? "#ffedd0" : "#1c2120"
    color: cover ? tone : ({tide:"#163e9a",fold:"#b4d7bf",echo:"#ffc435",orbit:"#232824",wave:"#ffc4c3"})[edition] ?? "#f9edd8"
    clip: true
    Canvas {
        id: art
        anchors.fill: parent
        onPaint: {
            const c=getContext("2d");
            c.reset(); c.scale(width/200,height/200);
            function rect(x,y,w,h,color) { c.fillStyle=color; c.fillRect(x,y,w,h); }
            function circle(x,y,r,color) {
                c.beginPath(); c.arc(x,y,r,0,Math.PI*2); c.fillStyle=color; c.fill();
            }
            if (paper.cover) {
                for (let i=0;i<12;i++) {
                    c.save(); c.translate(101,112); c.rotate(i*Math.PI/12);
                    c.scale(1,.31); circle(0,0,66,"#1b2223"); c.restore();
                }
                circle(101,112,33,"#fff0d2"); circle(101,112,10,"#1b2223");
                circle(98,109,3,"#fff0d2");
            } else if (paper.edition==="dawn") {
                circle(100,99,72,"#fa532c");
                for(let i=0;i<11;i++) {
                    rect(0,99+i*7,200,3+i*.35,"#f9edd8");
                    rect(31,100+i*7,138,1.4,"#232624");
                }
            } else if (paper.edition==="tide" || paper.edition==="wave") {
                for(let j=0;j<13;j++) {
                    c.beginPath(); c.moveTo(-4,63+j*9);
                    c.bezierCurveTo(70,-3+j*9,100,162+j*4,209,66+j*7);
                    c.strokeStyle=paper.edition==="tide" ? "#c1d9ee" : "#f54427";
                    c.lineWidth=4; c.stroke();
                }
            } else if (paper.edition==="orbit") {
                for(let i=0;i<16;i++)
                    circle(100+58*Math.cos(i*.39),103+53*Math.sin(i*.39),18-i*.4,i%2 ? "#fbc944":"#ff7355");
            } else {
                c.translate(100,101); c.rotate(-.48);
                for(let i=-3;i<=3;i++) {
                    rect(i*20-9,-58,18,116,i%2 ? "#153d38":"#f5582d");
                    rect(i*20-9,-58,8,116,"#fff0d6");
                }
            }
        }
    }
    Text {
        x: parent.width*.065; y: parent.height*.032; width: parent.width*.87
        text: paper.heading; textFormat: Text.PlainText; color: paper.ink
        font.family:"Inter Tight"; font.pixelSize: paper.width*(paper.cover ? .112 : .13)
        font.weight: Font.DemiBold; font.letterSpacing: -0.4
        elide: Text.ElideRight; renderType: Text.CurveRendering
    }
    Text {
        x: parent.width*.07; y: parent.height*.91
        text: paper.cover ? "ITHOS RECORDS      /      01" : "ITHOS    —    PRINT SERIES"
        color: paper.ink; font.family: "Inter Tight"; font.pixelSize: parent.width*.043
        font.letterSpacing: 1; font.weight: Font.DemiBold; renderType: Text.CurveRendering
    }
    Text {
        anchors.right: parent.right; anchors.rightMargin: parent.width*.065; y: parent.height*.91
        text: paper.cover ? "LP" : "0"+(1+["dawn","tide","fold","echo","orbit","wave"].indexOf(paper.edition))
        font.family:"Inter Tight"; color:paper.ink; font.pixelSize:parent.width*.044; font.bold:true
    }
}
