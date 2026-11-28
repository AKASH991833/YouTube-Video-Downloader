import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"

Flickable {
    id: pg
    property var backend
    property var info: ({})
    property bool busy: false
    property string errorText: ""
    signal openPlaylist()
    signal toast(string kind, string msg)
    contentHeight: col.implicitHeight + 40
    clip: true

    function analyzeUrl(u) { urlField.text = u; startAnalyze() }
    function startAnalyze() {
        var r = JSON.parse(backend.classifyInput(urlField.text))
        multi.model = r.valid
        notes.text = (r.duplicates.length ? r.duplicates.length + " duplicate link(s) ignored. " : "") + (r.invalid.length ? r.invalid.length + " invalid: " + r.invalid[0].error : "")
        if (r.valid.length === 0) { errorText = r.invalid.length ? "That does not look like a supported link." : ""; return }
        errorText = ""
        if (r.valid.length > 1) { info = ({}); return }
        var v = r.valid[0]
        if (v.needs_choice) { choice.pendingUrl = v.url; choice.open(); return }
        busy = true; backend.analyze(v.url, v.kind === "playlist")
    }
    function queueSingle(now) {
        var items = []
        if (multi.count > 1) {
            for (var i = 0; i < multi.count; i++) { var m = multi.model[i]; items.push({ url: m.url, video_id: m.video_id, title: m.video_id || m.url, channel: "", thumbnail: "" }) }
        } else if (info.id) {
            items.push({ url: info.url, video_id: info.id, title: info.title, channel: info.channel, thumbnail: info.thumbnail || "", duration: info.duration || 0 })
        }
        if (items.length === 0) { toast("warning", "Analyze a link first."); return }
        var r = JSON.parse(backend.enqueue(JSON.stringify({ spec: fp.spec(), naming: fp.naming(), folder: fp.folder(), items: items, playlist: {},
                           schedule: sched.text.trim() })))
        if (r.error) { toast("error", r.error); return }
        var nb = r.blocked ? r.blocked.length : 0
        toast(r.duplicates || nb ? "warning" : "success", r.added + " added" + (r.duplicates ? ", " + r.duplicates + " already queued" : "") + (nb ? ", " + nb + " duplicate blocked: " + r.blocked[0].title : ""))
        if (r.warnings && r.warnings.length) toast("warning", r.warnings[0])
    }
    Connections {
        target: backend
        function onAnalyzed(js) {
            busy = false; var o = JSON.parse(js)
            if (o.type === "playlist") { pg.openPlaylist(); return }
            info = o
        }
        function onAnalyzeFailed(js) { busy = false; var o = JSON.parse(js); errorText = o.message; retryBtn.visible = o.retryable }
    }
    Dialog {
        id: choice
        property string pendingUrl: ""
        title: "This link has a video and a playlist"
        modal: true; anchors.centerIn: Overlay.overlay; width: 440
        background: Rectangle { color: Theme.card; radius: 14; border.color: Theme.border }
        header: Text { text: choice.title; color: Theme.text; font.bold: true; font.pixelSize: 17; padding: 16 }
        contentItem: Column {
            spacing: 10; padding: 6
            Text { text: "What do you want to download?"; color: Theme.muted; width: 400; wrapMode: Text.WordWrap }
            Btn { text: "Only this video"; width: 400; onClicked: { choice.close(); pg.busy = true; backend.analyze(choice.pendingUrl, false) } }
            Btn { text: "The complete playlist"; width: 400; primary: true; onClicked: { choice.close(); pg.busy = true; backend.analyze(choice.pendingUrl, true) } }
            Btn { text: "Select videos from the playlist"; width: 400; onClicked: { choice.close(); pg.busy = true; backend.analyze(choice.pendingUrl, true) } }
        }
    }

    ColumnLayout {
        id: col
        width: pg.width - 48
        x: 24; y: 20
        spacing: 14
        PageHeader { title: "New Download"; subtitle: "Paste one or more links. Playlists open in the Playlist Manager." }
        Card {
            Layout.fillWidth: true
            implicitHeight: urlCol.implicitHeight + 32
            content: ColumnLayout {
                id: urlCol
                width: parent.width
                RowLayout {
                    Field { id: urlField; Layout.fillWidth: true; placeholderText: backend.t("msg.paste_hint"); onAccepted: pg.startAnalyze(); Accessible.name: "Link"
                            DropArea { anchors.fill: parent; onDropped: function (d) { if (d.hasText) urlField.text = d.text; else if (d.hasUrls) urlField.text = d.urls[0].toString(); pg.startAnalyze() } } }
                    Btn { text: backend.t("btn.paste"); onClicked: { urlField.text = backend.clipboardText(); pg.startAnalyze() } }
                    Btn { text: "Import file"; tip: "Import URLs from a TXT or CSV file"; onClicked: importDlg.open() }
                    Btn { text: backend.t("btn.clear"); onClicked: { urlField.text = ""; pg.info = ({}); notes.text = ""; errorText = "" } }
                    Btn { text: backend.t("btn.analyze"); primary: true; enabled: !pg.busy; onClicked: pg.startAnalyze() }
                }
                Text { id: notes; color: Theme.muted; font.pixelSize: 12; visible: text !== ""; font.family: Theme.font }
                RowLayout {
                    visible: pg.errorText !== ""
                    Text { text: pg.errorText; color: Theme.error; Layout.fillWidth: true; wrapMode: Text.WordWrap; font.family: Theme.font }
                    Btn { id: retryBtn; text: "Retry"; visible: false; onClicked: pg.startAnalyze() }
                }
                Repeater { id: multi; delegate: Text { text: "\u2022 " + modelData.url + (modelData.previously_downloaded ? "   (already downloaded before)" : ""); color: Theme.muted; font.pixelSize: 12; elide: Text.ElideMiddle; Layout.fillWidth: true } }
                BusyIndicator { running: pg.busy; visible: pg.busy; Layout.alignment: Qt.AlignHCenter }
                // loading skeleton
                Rectangle { visible: pg.busy; Layout.fillWidth: true; height: 90; radius: 10; color: Theme.cardAlt
                    SequentialAnimation on opacity { running: pg.busy; loops: Animation.Infinite; NumberAnimation { to: 0.4; duration: 700 } NumberAnimation { to: 1; duration: 700 } } }
            }
        }
        Card {
            Layout.fillWidth: true
            visible: info.id !== undefined
            implicitHeight: infoRow.implicitHeight + 32
            content: RowLayout {
                id: infoRow
                width: parent.width
                spacing: 16
                Rectangle { Layout.preferredWidth: 220; Layout.preferredHeight: 124; radius: 10; color: Theme.cardAlt; clip: true
                    Image { anchors.fill: parent; source: info.thumbnail || ""; fillMode: Image.PreserveAspectCrop; asynchronous: true } }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 5
                    Text { text: info.title || ""; color: Theme.text; font.bold: true; font.pixelSize: 17; wrapMode: Text.WordWrap; Layout.fillWidth: true; font.family: Theme.font }
                    Text { text: (info.channel || "") + "  \u00B7  " + (info.dur_text || "") + "  \u00B7  " + (info.upload_date || ""); color: Theme.muted; font.family: Theme.font }
                    Flow {
                        Layout.fillWidth: true; spacing: 6
                        Repeater { model: info.qualities || []; Chip { text: modelData.label + (modelData.est_size ? " \u00B7 ~" + Theme.fmtBytes(modelData.est_size) : ""); tone: modelData.hdr ? Theme.accent2 : Theme.accent } }
                    }
                    Text { text: "Video codecs: " + (info.qualities && info.qualities.length ? info.qualities[0].vcodecs.join(", ") : "") + "   Subtitles: " + ((info.subtitles || []).length) + " manual, " + ((info.auto_subtitles || []).length) + " auto"
                           + "   Audio tracks: " + ((info.audio || []).length) + (info.hdr ? "   HDR available" : ""); color: Theme.muted; font.pixelSize: 12; wrapMode: Text.WordWrap; Layout.fillWidth: true; font.family: Theme.font }
                    Text { text: "Status: " + (info.availability || ""); color: Theme.muted; font.pixelSize: 12 }
                }
            }
        }
        FormatPanel { id: fp; Layout.fillWidth: true; backend: pg.backend; info: pg.info
            sampleItems: info.id ? [{ title: info.title, channel: info.channel, id: info.id, index: 1 }] : [] }
        RowLayout {
            spacing: 10
            Field { id: sched; Layout.preferredWidth: 220; placeholderText: "Schedule (HH:MM or YYYY-MM-DD HH:MM)"; Accessible.name: "Schedule" }
            Item { Layout.fillWidth: true }
            Btn { text: backend.t("btn.add_queue"); onClicked: pg.queueSingle(false) }
            Btn { text: backend.t("btn.download"); primary: true; onClicked: pg.queueSingle(true) }
        }
    }
    FileDialogShim { id: importDlg; onPicked: function (t) { urlField.text = backend.importUrlFile(t); pg.startAnalyze() } }
}
