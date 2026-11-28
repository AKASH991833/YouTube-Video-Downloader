import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"

Flickable {
    id: pg
    property var backend
    property var files: []
    signal toast(string kind, string msg)
    contentHeight: col.implicitHeight + 40
    clip: true
    property bool working: false
    function addFiles(list) {
        var f = files.slice()
        for (var i = 0; i < list.length; i++) { var p = list[i].toString().replace(/^file:\/\/\/(?=[A-Za-z]:)/, "").replace(/^file:\/\//, ""); if (f.indexOf(p) < 0) f.push(p) }
        files = f
        if (f.length) { var i2 = JSON.parse(backend.probeFile(f[0])); infoText.text = i2.ok ? ("First file: " + (i2.dur_text || "") + (i2.height ? ", " + i2.width + "x" + i2.height : ", audio only") + ", " + Theme.fmtBytes(i2.size)) : ("Cannot read: " + i2.error) }
    }
    Connections { target: backend; function onConverterDone(js) {
        working = false; var r = JSON.parse(js); var ok = 0, bad = 0
        for (var i = 0; i < r.length; i++) { if (r[i].dst) ok++; else bad++ }
        resultText.text = r.map(function (x) { return (x.dst ? "\u2714 " + x.dst : "\u2716 " + x.src + ": " + x.error) }).join("\n")
        pg.toast(bad ? "warning" : "success", ok + " converted" + (bad ? ", " + bad + " failed" : "")) } }
    ColumnLayout {
        id: col
        width: pg.width - 48; x: 24; y: 20; spacing: 12
        PageHeader { title: "Media Converter"; subtitle: "Works offline on files from your computer. Originals are never changed or deleted." }
        Card {
            Layout.fillWidth: true; implicitHeight: 110
            content: Rectangle {
                width: parent.width; height: 78; radius: 10; color: dz.containsDrag ? Theme.cardAlt : "transparent"; border.color: Theme.accent; border.width: 1
                DropArea { id: dz; anchors.fill: parent; onDropped: function (d) { if (d.hasUrls) pg.addFiles(d.urls) } }
                Column { anchors.centerIn: parent; spacing: 6
                    Text { text: pg.files.length ? pg.files.length + " file(s) selected" : "Drop audio or video files here"; color: Theme.text; anchors.horizontalCenter: parent.horizontalCenter; font.family: Theme.font }
                    Btn { text: "Choose files"; onClicked: pick.open(); anchors.horizontalCenter: parent.horizontalCenter } }
            }
        }
        Text { id: infoText; color: Theme.muted; font.family: Theme.font }
        Card {
            Layout.fillWidth: true; implicitHeight: opts.implicitHeight + 32
            content: ColumnLayout {
                id: opts; width: parent.width; spacing: 10
                RowLayout { spacing: 10
                    Text { text: "Convert to"; color: Theme.muted; font.family: Theme.font }
                    ComboBox { id: tgt; model: ["mp3", "m4a", "aac", "wav", "flac", "opus", "ogg", "mp4", "mkv", "webm", "mov", "avi"]; Accessible.name: "Target format" }
                    Text { text: "Audio kbps"; color: Theme.muted; font.family: Theme.font }
                    ComboBox { id: kb; model: ["auto", "320", "256", "192", "160", "128", "96", "64"] }
                    Text { text: "Height"; color: Theme.muted; font.family: Theme.font }
                    ComboBox { id: ht; model: ["same", "2160", "1440", "1080", "720", "480", "360", "240"] }
                    Text { text: "Compression (CRF)"; color: Theme.muted; font.family: Theme.font }
                    ComboBox { id: crf; model: ["none", "18", "23", "28", "32"] }
                }
                RowLayout { spacing: 10
                    Field { id: ts; Layout.preferredWidth: 130; placeholderText: "Trim start 00:00:10" }
                    Field { id: te; Layout.preferredWidth: 130; placeholderText: "Trim end 00:01:30" }
                    Field { id: vol; Layout.preferredWidth: 130; placeholderText: "Volume dB, e.g. -3 or 6" ; validator: DoubleValidator {} }
                    CheckBox { id: extract; text: "Extract audio only"; palette.windowText: Theme.text }
                    CheckBox { id: keepMeta; text: "Keep metadata"; checked: true; palette.windowText: Theme.text }
                }
            }
        }
        RowLayout {
            Btn { text: "Clear list"; onClicked: { pg.files = []; resultText.text = "" } }
            Item { Layout.fillWidth: true }
            BusyIndicator { running: pg.working; visible: pg.working }
            Btn { text: "Convert"; primary: true; enabled: pg.files.length > 0 && !pg.working
                onClicked: {
                    pg.working = true
                    backend.convertFiles(JSON.stringify({ files: pg.files, options: { target: tgt.currentText, audio_bitrate: kb.currentIndex === 0 ? null : kb.currentText,
                        height: ht.currentIndex === 0 ? null : parseInt(ht.currentText), crf: crf.currentIndex === 0 ? null : parseInt(crf.currentText),
                        trim_start: ts.text.trim() || null, trim_end: te.text.trim() || null, volume_db: vol.text === "" ? null : parseFloat(vol.text),
                        extract_audio: extract.checked, keep_metadata: keepMeta.checked } }))
                } }
        }
        Text { id: resultText; color: Theme.muted; wrapMode: Text.WrapAnywhere; Layout.fillWidth: true; font.pixelSize: 12 }
    }
    FileDialogShim { id: pick; filters: ["Media files (*.mp4 *.mkv *.webm *.mov *.avi *.mp3 *.m4a *.aac *.wav *.flac *.opus *.ogg)", "All files (*)"]; onPicked: function (p) { pg.addFiles([p]) } }
}
