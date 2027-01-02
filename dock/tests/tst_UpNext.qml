import QtQuick
import QtTest
import ".."
import "../IssueIndex.js" as Issues

Item {
    QtObject {
        id: prefs
        property var data: ({})
        function value(key,fallback) { return data[key] ?? fallback; }
        function setValue(key,value) { data[key]=value; }
        function sync() {}
    }
    WidgetPlacement {
        id: clock
        settings: prefs; widgetId:"clock"; spaceId:"home"; board: grid
        area: Qt.rect(0,48,1280,680)
    }
    WidgetPlacement {
        id: next
        settings: prefs; widgetId:"upNext"; spaceId:clock.spaceId; board:grid
        area: clock.area
        property int requestedRows: 1
    }
    WorldClocks { id: grid; local:clock; upNext:next; twentyFour:false }
    TestCase {
        name: "UpNext"
        function init() {
            prefs.data = {};
            clock.spaceId = "home";
            clock.area = Qt.rect(0,48,1280,680);
            clock.restore(); next.restore(); next.requestedRows = 1;
        }
        function test_grid() {
            clock.save(true,Qt.point(0,0));
            grid.toggleUpNext();
            compare(next.cell,Qt.point(0,1));
            compare(next.tileWidth,1080); compare(next.tileHeight,160);
            verify(!grid.accepts("clock",Qt.point(4,1)));
            next.beginKeyboard();
            next.handleKey({key:Qt.Key_Up});
            verify(!next.accepted);
            next.handleKey({key:Qt.Key_Escape});
            compare(next.cell,Qt.point(0,1));
            next.beginKeyboard();
            next.handleKey({key:Qt.Key_Down});
            next.handleKey({key:Qt.Key_Return});
            compare(next.cell,Qt.point(0,2));
            next.requestedRows = 2;
            compare(next.tileHeight,344); compare(next.cell,Qt.point(0,1));
            verify(!grid.accepts("clock", Qt.point(5,2)));
            clock.area = Qt.rect(0,48,640,420);
            compare(next.tileWidth,344);
            compare(clock.cell,Qt.point(0,0));
            clock.area = Qt.rect(0,48,1280,680);
            next.requestedRows = 1; next.restore();
            compare(next.cell,Qt.point(0,2));
            clock.spaceId = "";
            verify(!next.mapped);
            clock.spaceId = "home";
            verify(next.mapped);
            grid.toggleUpNext();
            verify(!next.mapped); verify(clock.mapped);
        }
        function test_headerGap() {
            clock.area = Qt.rect(0,48,1190,680);
            clock.save(true,Qt.point(1,2));
            next.requestedRows = 2;
            grid.toggleUpNext();
            compare(next.cell,Qt.point(0,0));
            const pos = next.position;
            const header = next.headerSpace();
            compare(header.extension,24);
            verify(header.below ? pos.y + next.tileHeight + header.extension <= clock.position.y
                                : pos.y - header.extension >= next.area.y);
            compare(next.position,pos);
            clock.save(false,Qt.point(1,2));
            compare(next.headerSpace().extension,40);
            verify(next.headerSpace().below);
            clock.save(true,Qt.point(1,0));
            compare(next.cell,Qt.point(0,1));
            verify(next.headerSpace().below);
        }
        function test_anchor() {
            const rows = [9,8,7,6,5,4,3].map(number => ({number}));
            compare(Issues.retainedPage(rows,[5,4],4,0),1);
            compare(Issues.retainedPage(rows,[12,7],4,1),0);
            compare(Issues.retainedPage([], [5,4],4,3),0);
        }
        function test_scopeSearch() {
            const row = Issues.describe({number:147,comments:2,title:"Settings",labels:[]});
            const opts = {query:"#147", scope:"Backlog", saved:[]};
            compare(Issues.filter([row],opts).length,0);
            opts.scope = "All open";
            compare(Issues.filter([row],opts)[0].number,147);
        }
        function test_metadata() {
            const data = [
                Issues.describe({number:123,comments:2,title:"Build handoff · Files · Search",labels:["in review"],updated:"2026"}),
                Issues.describe({number:12,comments:0,title:"Simple question",labels:[],updated:"2027"})
            ];
            const opts = {scope:"Backlog",query:"",saved:[123]};
            compare(data[1].to,"Unassigned");
            compare(data[0].name,"Search"); compare(data[0].area,"Files");
            compare(data[0].status,"in review"); compare(data[0].to,"Build");
            compare(Issues.filter(data,opts).map(r=>r.number),[12]);
            opts.scope = "All open"; opts.query = "#12";
            compare(Issues.filter(data,opts).map(r=>r.number),[12]);
            opts.query = "files review";
            compare(Issues.filter(data,opts).map(r=>r.number),[123]);
            opts.query = ""; opts.to = "Build"; opts.area = "Apps";
            compare(Issues.filter(data,opts).length,0);
            compare(Issues.filter(data,opts,"area").length,1);
            opts.area = ""; opts.to = ""; opts.order = "Least recent";
            compare(Issues.filter(data,opts).map(r=>r.number),[123,12]);
            opts.scope = "Saved";
            compare(Issues.filter(data,opts).map(r=>r.number),[123]);
        }
        function test_copy() {
            const link = "https://github.com/mattatgit/SpacesOS/issues/42";
            compare(Issues.request(42,"Link"),link);
            for (const recipient of ["Build","Architect","Core","Design","Install"]) {
                const text = Issues.request(42,recipient);
                verify(text.includes("#42")); verify(text.endsWith("\n"+link));
            }
        }
    }
}
