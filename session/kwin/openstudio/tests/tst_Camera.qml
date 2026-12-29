import QtQuick
import QtTest
import ".."

TestCase {
    name: "OpenStudioCamera"
    Camera { id: camera; vw: 680; vh: 570; startScale: 1; reduced: true }
    function init() {
        camera.reduced = true;
        camera.vw = 680;
        camera.vh = 570;
        camera.topInset = 0;
        camera.startScale = 1;
        camera.start();
        camera.history = [];
    }
    function test_framedDesktop() {
        camera.topInset = 48;
        camera.vw = 1280;
        camera.vh = 800-48-64-8;
        camera.go({all:true});
        compare(camera.left, 160);
        compare(camera.top, 68);
        compare(camera.worldWidth*camera.zoom, 960);
        compare(camera.worldHeight*camera.zoom, 640);
        // A narrower display must constrain the width instead.
        camera.vw = 880;
        compare(camera.left, 20);
        compare(camera.worldWidth*camera.zoom, 840);
        compare(camera.worldHeight*camera.zoom, 560);
    }
    function test_desktopControls() {
        camera.topInset = 48;
        camera.startScale = .39;
        camera.place(1650, 970, .55);
        const before = camera.logical(137,184);
        camera.zoomAt(137,184,1.25);
        const after = camera.logical(137,184);
        fuzzyCompare(before.x,after.x,.001);
        fuzzyCompare(before.y,after.y,.001);
        const here = camera.current();
        camera.actualSize();
        compare(camera.cx, here.x);
        compare(camera.cy, here.y);
        compare(camera.zoom, 1);
        camera.start();
        compare(camera.current(), {x:3600,y:2400,scale:1,all:false});
    }
    function test_pointerAnchor() {
        const before = camera.logical(123,301);
        camera.zoomAt(123,301,1.7);
        const after = camera.logical(123,301);
        fuzzyCompare(before.x,after.x,.001);
        fuzzyCompare(before.y,after.y,.001);
        camera.zoomAt(123,301,1.2);
        compare(camera.history.length,1);
        camera.back();
        compare(camera.zoom,1);
    }
    function test_visitReturnsToResizedAll() {
        camera.go({all:true});
        verify(camera.all && !camera.travelling);
        camera.focusAt(6920,4450);
        camera.vw = 512;
        camera.back();
        compare(camera.zoom,camera.fit);
        verify(camera.all && !camera.following);
        compare(camera.cx,3600);
    }
    function test_followBreaks() {
        camera.following = true;
        camera.track({x:7210,y:-1,scale:1.5});
        compare(camera.cx,7200);
        compare(camera.cy,0);
        camera.zoomAt(80,90,.9);
        verify(!camera.following);
        const stopped = camera.current();
        camera.track({x:1800,y:1900,scale:.3});
        compare(camera.current(),stopped);
    }
    function test_interrupt() {
        camera.reduced = false;
        camera.go({x:6990,y:4700,scale:.7});
        tryVerify(()=>camera.cx>3600 && camera.travelling);
        camera.manual(false);
        const stopped = camera.current();
        wait(390);
        compare(camera.current(),stopped);
    }
}
