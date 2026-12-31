import QtTest
import Spaces.Time 1.0
import Spaces.Transfer 1.0

TestCase {
    name: "OpenStudioPlugins"
    ZoneRules { id: zones }
    FileTransfer { id: transfer }

    function test_time() {
        verify(zones.locations().length > 0)
        compare(zones.at("UTC", 0).offset, 0)
    }

    function test_transfer() {
        // A missing source must be rejected before a native drag begins.
        verify(!transfer.start(null, null, "", "", ""))
    }
}
