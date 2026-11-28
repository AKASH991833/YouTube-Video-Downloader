import QtQuick
import QtQuick.Layouts
import "../components"

Flickable {
    id: pg
    property var backend
    signal quickDownload(string url)
    signal goTo(int page)
    contentHeight: col.implicitHeight + 40
    clip: true
    property var d: ({ videos: 0, audio: 0, playlists: 0, bytes: 0, active: 0, pending: 0, failed: 0, speed: 0, free: 0, recent: [], activity: [] })
    function refresh() { d = JSON.parse(backend.dashboard()); chart.requestPaint() }
    Component.onCompleted: refresh()
    Connections { target: backend; function onStatsChanged() { pg.refresh() } }
    Timer { interval: 1500; running: pg.visible; repeat: true; onTriggered: pg.refresh() }

    ColumnLayout {
        id: col
        width: pg.width - 48
        x: 24; y: 20
        spacing: 16
        PageHeader { title: "Home"; subtitle: backend.t("msg.only_authorized") }
        Card {
            Layout.fillWidth: true
            content: RowLayout {
                width: parent.width
                Field { id: q; Layout.fillWidth: true; placeholderText: backend.t("msg.paste_hint"); onAccepted: go.clicked(); Accessible.name: "Quick download link" }
                Btn { text: backend.t("btn.paste"); onClicked: q.text = backend.clipboardText() }
                Btn { id: go; text: "Analyze"; primary: true; onClicked: if (q.text.trim() !== "") pg.quickDownload(q.text.trim()) }
            }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 10
            Repeater {
                model: [["mp3", "dj_mp3", "DJ Music MP3"], ["mp4", "full_hd", "Full HD"], ["4k", "4k", "4K UHD"], ["flac", "lossless", "Lossless audio"], ["mobile", "mobile", "Mobile friendly"]]
                Btn { text: modelData[2]; tip: "Open New Download with this preset"; onClicked: { pg.goTo(1); } }
            }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 12
            Stat { label: "Videos downloaded"; value: d.videos }
            Stat { label: "Audio files"; value: d.audio; tone: Theme.accent2 }
            Stat { label: "Playlists completed"; value: d.playlists }
            Stat { label: "Active"; value: d.active; tone: Theme.success }
            Stat { label: "Pending"; value: d.pending; tone: Theme.warning }
            Stat { label: "Failed"; value: d.failed; tone: Theme.error }
            Stat { label: "Total downloaded"; value: Theme.fmtBytes(d.bytes) }
            Stat { label: "Current speed"; value: Theme.fmtBytes(d.speed) + "/s"; tone: Theme.success }
            Stat { label: "Free disk space"; value: d.free ? Theme.fmtBytes(d.free) : "?" ; tone: Theme.accent2 }
        }
        Card {
            Layout.fillWidth: true
            implicitHeight: 230
            content: Column {
                spacing: 8
                width: parent.width
                Text { text: "Download activity (last 14 days)"; color: Theme.text; font.bold: true; font.family: Theme.font }
                Canvas {
                    id: chart
                    width: parent.width; height: 170
                    onPaint: {
                        var c = getContext("2d"); c.reset()
                        var a = pg.d.activity || []
                        if (a.length === 0) { c.fillStyle = Theme.muted; c.font = "13px sans-serif"; c.fillText("No downloads yet. Activity appears here after your first download.", 4, 80); return }
                        var mx = 1; for (var i = 0; i < a.length; i++) mx = Math.max(mx, a[i][1])
                        var bw = Math.min(40, (width - 10) / a.length - 6)
                        for (var j = 0; j < a.length; j++) {
                            var h = (a[j][1] / mx) * 130
                            var g = c.createLinearGradient(0, 150 - h, 0, 150); g.addColorStop(0, Theme.accent2); g.addColorStop(1, Theme.accent)
                            c.fillStyle = g; c.fillRect(6 + j * (bw + 6), 150 - h, bw, h)
                            c.fillStyle = Theme.muted; c.font = "10px sans-serif"; c.fillText(a[j][0].slice(5), 6 + j * (bw + 6), 166)
                        }
                    }
                }
            }
        }
        Card {
            Layout.fillWidth: true
            content: Column {
                spacing: 8; width: parent.width
                Text { text: "Recent downloads"; color: Theme.text; font.bold: true; font.family: Theme.font }
                Repeater { model: d.recent; Text { text: modelData.title + "  \u00B7  " + modelData.kind + "  \u00B7  " + modelData.date; color: Theme.muted; font.family: Theme.font; elide: Text.ElideRight; width: parent.width } }
                Empty { visible: d.recent.length === 0; width: parent.width; title: "Nothing downloaded yet"; hint: "Paste a link above to get started"; implicitHeight: 160 }
            }
        }
    }
}
