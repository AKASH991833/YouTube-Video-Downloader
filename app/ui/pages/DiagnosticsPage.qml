import QtQuick
import QtQuick.Layouts
import "../components"

Flickable {
    id: pg
    property var backend
    property var d: ({ tools: [], errors: [] })
    signal toast(string kind, string msg)
    contentHeight: col.implicitHeight + 40
    clip: true
    Connections { target: backend; function onDiagnosticsReady(js) { pg.d = JSON.parse(js) } }
    onVisibleChanged: if (visible) backend.runDiagnostics()
    ColumnLayout {
        id: col
        width: pg.width - 48; x: 24; y: 20; spacing: 12
        RowLayout {
            PageHeader { title: "Diagnostics"; subtitle: "App " + backend.version + (d.portable ? "  (portable mode)" : ""); Layout.fillWidth: true }
            Btn { text: "Run again"; onClicked: backend.runDiagnostics() }
            Btn { text: "Export report"; tip: "Privacy-safe: no links, titles or personal paths"; onClicked: exp.open() }
            Btn { text: "Open log folder"; onClicked: backend.openFolder(d.log_dir || "") }
        }
        Repeater {
            model: d.tools
            Card {
                Layout.fillWidth: true; implicitHeight: 70
                content: RowLayout { width: parent.width
                    Text { text: modelData.name; color: Theme.text; font.bold: true; Layout.preferredWidth: 100; font.family: Theme.font }
                    Text { text: modelData.found ? modelData.version : modelData.detail; color: modelData.ok ? Theme.muted : Theme.warning; Layout.fillWidth: true; elide: Text.ElideRight; font.family: Theme.font }
                    Chip { text: modelData.ok ? "OK" : (modelData.found ? "check" : "missing"); tone: modelData.ok ? Theme.success : Theme.warning } }
            }
        }
        Card {
            Layout.fillWidth: true; implicitHeight: 90
            content: Column { spacing: 4
                Text { text: "Free space in download folder: " + (d.free ? Theme.fmtBytes(d.free) : "unknown"); color: Theme.text; font.family: Theme.font }
                Text { text: "Database schema version: " + (d.db_version || "?"); color: Theme.muted; font.family: Theme.font }
                Text { text: "Missing tools: reinstall the app or run its installer again with Repair. Tools are never downloaded silently."; color: Theme.muted; font.pixelSize: 12; font.family: Theme.font } }
        }
        Card {
            Layout.fillWidth: true; implicitHeight: 150
            content: Column { spacing: 6; width: parent.width
                Text { text: "Thumbnails in Windows File Explorer"; color: Theme.text; font.bold: true; font.family: Theme.font }
                Text { text: "Cover art is embedded in the file and shows in VLC and most media players. Explorer previews depend on your Windows version and installed codecs, so they are not guaranteed. In Explorer you can check View > Large icons, and Folder Options > View > uncheck 'Always show icons, never thumbnails'. This app changes no Windows settings."; color: Theme.muted; wrapMode: Text.WordWrap; width: parent.width; font.pixelSize: 12; font.family: Theme.font } }
        }
        Text { text: "Recent errors"; color: Theme.text; font.bold: true; font.family: Theme.font }
        Repeater { model: d.errors; Text { text: modelData.created_at + "  " + modelData.scope + ": " + modelData.message; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.WrapAnywhere; Layout.fillWidth: true } }
        Empty { visible: d.errors.length === 0; Layout.fillWidth: true; title: "No errors logged"; hint: ""; glyph: "\u2714"; implicitHeight: 140 }
    }
    FileDialogShim { id: exp; save: true; saveName: "ytdp-diagnostics.json"; filters: ["JSON (*.json)"]; onPicked: function (p) { var e = backend.exportDiagnostics(p); pg.toast(e ? "error" : "success", e || "Report saved") } }
}
