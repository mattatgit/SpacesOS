import QtTest
import "../SettingsIndex.js" as Index

TestCase {
    name: "Settings"

    function test_layout() {
        const original = Index.restore("invalid");
        const added = Index.place(original,"clock",true);
        compare(added[0].length,5);
        compare(Index.place(added,"clock",true),added);
        compare(Index.place(added,"clock",false),original);
        compare(Index.restore(JSON.stringify(added)),added);
        compare(Index.restore('[["clock"],["clock"]]'),original);
        compare(Index.restore('[[],["untrusted"]]'),original);
        compare(Index.restore('[[],[]]'),[[],[]]);
    }
    function test_search() {
        compare(Index.search("wi-fi",{}).matches,["wifi"]);
        compare(Index.search("hot corner",{}).matches,["saver"]);
        compare(Index.search("sleep",{}).matches,["saver","lock"]);
        for (const phrase of ["display sleep","display off","display off after lock"])
            compare(Index.search(phrase,{}).matches,["saver","lock"]);
        compare(Index.search("screen",{}).matches[0],"saver");
        compare(Index.search("volume",{}).related,["bt"]);
        compare(Index.search("Headphones",{}).related,[]);
        compare(Index.search("cafe",{wifi:["Café"]}).matches,["wifi"]);
        compare(Index.search("?",{}).matches,[]);
        compare(Index.search("x",{}).related,[]);
    }
}
