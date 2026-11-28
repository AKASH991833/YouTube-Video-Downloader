import QtQuick
import QtQuick.Layouts
import "../components"

Item {
    id: pg
    property var backend
    property var items: []
    property bool busy: false
    Connections { target: backend; function onUpdatesReady(js) { pg.items = JSON.parse(js); pg.busy = false } }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 24; spacing: 12
        RowLayout {
            PageHeader { title: "Application Updates"; subtitle: "Checks GitHub Releases only. Nothing is installed without your OK, and downloads are verified against SHA-256 checksums."; Layout.fillWidth: true }
            Btn { text: pg.busy ? "Checking..." : "Check now"; primary: true; enabled: !pg.busy; onClicked: { pg.busy = true; backend.checkUpdates() } }
        }
        Repeater {
            model: pg.items
            Card {
                Layout.fillWidth: true; implicitHeight: 100
                content: ColumnLayout { width: parent.width; spacing: 4
                    RowLayout { Text { text: modelData.component; color: Theme.text; font.bold: true; Layout.fillWidth: true; font.family: Theme.font }
                        Chip { text: modelData.error ? "could not check" : (modelData.available ? "update available" : "up to date"); tone: modelData.error ? Theme.warning : (modelData.available ? Theme.accent : Theme.success) } }
                    Text { text: "Installed " + modelData.current + "   Latest " + (modelData.latest || "unknown"); color: Theme.muted; font.family: Theme.font }
                    Text { text: modelData.error ? modelData.error : (modelData.notes || "").substring(0, 220); color: Theme.muted; font.pixelSize: 12; wrapMode: Text.WordWrap; Layout.fillWidth: true; visible: text !== "" }
                    Text { text: modelData.available ? "Download the verified installer from the GitHub Releases page, then run it. Your settings are kept." : ""; color: Theme.accent; font.pixelSize: 12; visible: text !== "" }
                }
            }
        }
        Empty { visible: pg.items.length === 0 && !pg.busy; Layout.fillWidth: true; title: "No update check yet"; hint: "Press Check now"; glyph: "\u21BB" }
        Item { Layout.fillHeight: true }
    }
}
