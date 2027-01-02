import QtTest
import "../SettingsIndex.js" as Index

TestCase {
    name: "Settings"

    function test_durationLabels() {
        compare(Index.minutes(1), "1 minute");
        compare(Index.minutes(15), "15 minutes");
        compare(Index.minutes(60), "1 hour");
        compare(Index.minutes(90), "90 minutes");
        compare(Index.minutes(120), "2 hours");
    }

    function test_timerWarnings() {
        const saved = [2,5,3];
        compare(Index.timerWarning(saved,saved), "");
        verify(Index.timerWarning(saved,null).includes("unconfirmed"));
        compare(Index.timerWarning(saved,[1,5,3]), "Change pending. Screensaver still starts after 1 min.");
        compare(Index.timerWarning(saved,[2,5,10]), "Change pending. Display still sleeps 10 min after lock.");
        compare(Index.timerWarning(saved,[1,5,10]), "Screensaver and display sleep changes pending.");
        for (const active of [[2,10,3],[1,10,1]])
            compare(Index.timerWarning(saved,active), "Change pending. Lock is still set to 10 min.");
    }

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
