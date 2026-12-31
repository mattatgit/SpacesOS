import QtQuick
import QtTest
import ".."

Item {
    width: 240; height: 160
    QtObject {
        id: prefs
        property var values: ({})
        function value(key, fallback) { return values[key] ?? fallback; }
        function setValue(key, data) { values[key] = data; }
        function sync() {}
    }
    WidgetPlacement {
        id: localClock
        settings: prefs; widgetId: "clock"; spaceId: "home"
        area: Qt.rect(0,48,1280,680)
        board: world
    }
    WorldClocks { id: world; local: localClock; twentyFour: false }
    WorldScrubber {
        id: scrub
        width: 184; height: 40
        ink: "black"
        live: Date.UTC(2026,0,1,23,57)
    }
    TestCase {
        name: "WorldClocks"
        when: windowShown
        readonly property string mel: "Australia/Melbourne"
        readonly property string la: "America/Los_Angeles"
        readonly property string sapporo: "city:Sapporo"
        readonly property string chiang: "city:Chiang Mai"
        function init() {
            prefs.values = {};
            localClock.spaceId = "home";
            localClock.area = Qt.rect(0,48,1280,680);
            localClock.restore();
            world.restoreTiles();
            world.restoreList();
            world.twentyFour = false;
            scrub.reset();
        }
        function test_zonesAndDates() {
            const instant = Date.UTC(2026,0,1,14,30);
            const a = world.at(mel,instant);
            const b = world.at(la,instant);
            compare([a.hour,a.minute,a.offset], [1,30,660]);
            compare([b.hour,b.minute,b.offset], [6,30,-480]);
            compare(world.offset(world.at("Asia/Kathmandu",instant).offset),"UTC+5:45");
            compare(world.offset(world.at("Australia/Adelaide",instant).offset),"UTC+10:30");
            compare(world.relation(a,b.day),"Tomorrow");
            compare(world.relation(b,a.day),"Yesterday");
            compare(world.relation(a,a.day),"Today");
            compare(world.relation(a,b.day-1),a.date);
            compare(world.at(sapporo,instant).hour,23);
            compare(world.at(chiang,instant).hour,21);
            compare(world.at("Asia/Tokyo",instant).zone, world.at(sapporo,instant).zone);
            compare(world.timeText(a),"1:30");
            compare(world.suffix(a),"am");
            world.twentyFour = true;
            compare(world.timeText(a),"01:30");
            compare(world.suffix(a),"");
            compare(world.timeText(world.at("UTC",Date.UTC(2026,0,1))),"00:00");
            verify(world.at("clock",instant).zone.length > 0);
            for (const id of world.choices) verify(!!world.at(id,instant).zone,id);
        }
        function test_dst() {
            const pre = world.at(la,Date.UTC(2026,2,8,9,59));
            const post = world.at(la,Date.UTC(2026,2,8,10));
            compare([pre.hour,pre.minute,pre.offset],[1,59,-480]);
            compare([post.hour,post.minute,post.offset],[3,0,-420]);
            const fall = [8,9].map(h => world.at(la,Date.UTC(2026,10,1,h,15)));
            compare(fall.map(t=>t.hour),[1,1]);
            compare(fall.map(t=>t.offset),[-420,-480]);
        }
        function test_preview() {
            compare(scrub.instant,scrub.live);
            scrub.seek(.62);
            verify(scrub.reviewing);
            compare(scrub.instant%900000,0);
            const before = scrub.instant;
            scrub.nudge(-1);
            compare(scrub.instant,before-60000);
            scrub.seek(.50);
            verify(!scrub.reviewing);
            scrub.seek(1);
            scrub.nudge(15);
            compare(scrub.instant,scrub.live+43200000);
            scrub.seek(0);
            scrub.nudge(-15);
            compare(scrub.instant,scrub.live-43200000);
            scrub.reset();
            verify(!scrub.reviewing);
        }
        function test_scrubTrack() {
            // Exercise the full-width track, including the lower half of
            // the footer, without depending on the diameter of the head.
            mouseClick(scrub, 46, 30);
            compare(scrub.instant, Date.UTC(2026,0,1,18,0));
            mouseClick(scrub, 138, 10);
            compare(scrub.instant, Date.UTC(2026,0,2,6,0));
            mouseClick(scrub, 92, 20);
            verify(!scrub.reviewing);
        }
        function test_personalAndPerSpace() {
            localClock.save(true,Qt.point(2,1));
            const legacy = prefs.values[localClock.key];
            verify(world.search("Sapp").includes(sapporo));
            for (const id of [mel,la,sapporo,chiang,mel,"invalid"]) world.add(id);
            compare(world.rows,["clock",mel,la,sapporo,chiang]);
            world.edit(la,-1);
            world.restoreList();
            compare(world.rows,["clock",la,mel,sapporo,chiang]);
            world.saveTile(mel,true,Qt.point(0,0));
            world.edit(mel,0);
            verify(world.placed(mel));
            localClock.spaceId = "another";
            verify(!world.placed(mel));
            compare(world.rows,["clock",la,sapporo,chiang]);
            localClock.spaceId = "home";
            verify(world.placed(mel));
            compare(prefs.values[localClock.key],legacy);
        }
        function test_collisionAndReflow() {
            localClock.save(true,Qt.point(0,0));
            world.add(la);
            verify(world.start(la,true));
            compare(world.draft.pending,Qt.point(1,0));
            world.draft.handleKey({key: Qt.Key_Return});
            verify(world.start(mel,false));
            world.draft.pointAt(288,152);
            verify(!world.draft.accepted);
            world.draft.commit();
            verify(!world.placed(mel));
            localClock.drag(184,0);
            localClock.commit();
            compare(localClock.cell,Qt.point(0,0));
            verify(world.start(la,false));
            world.draft.pointAt(800,192);
            world.draft.cancel();
            world.draft.commit();
            compare(world.layout[la],Qt.point(1,0));
            verify(world.start(la,true));
            world.draft.handleKey({key:Qt.Key_Down});
            world.draft.commit();
            compare(world.layout[la],Qt.point(1,1));
            localClock.area = Qt.rect(0,48,216,216);
            verify(!world.layout[la]);
            verify(!world.start(mel,true));
            localClock.area = Qt.rect(0,48,1280,680);
            compare(world.layout[la],Qt.point(1,1));
            verify(world.start(la,true));
            world.draft.handleKey({key:Qt.Key_Delete});
            verify(!world.placed(la));
            compare(world.rows,["clock",la]);
        }
    }
}
