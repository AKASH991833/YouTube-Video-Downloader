import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"

Item {
    id: pg
    property var backend
    property var sum: ({})
    signal toast(string kind, string msg)
    property var flt: ({ search: "", availability: "all", sort: "position", reverse: false })
    function act(op, value, extra) {
        var o = { op: op, value: value, filter: flt }
        if (extra) for (var k in extra) o[k] = extra[k]
        var err = backend.playlistAction(JSON.stringify(o))
        if (err) toast("warning", err)
        sum = JSON.parse(backend.playlistSummary())
    }
    function reload() { act("filter", "") }
    Component.onCompleted: reload()
    Connections { target: backend; function onPlaylistChanged() { pg.sum = JSON.parse(backend.playlistSummary()) } }
    onVisibleChanged: if (visible) reload()

    Flickable {
        anchors.fill: parent
        contentHeight: col.implicitHeight + 40
        clip: true
        ColumnLayout {
            id: col
            width: pg.width - 48
            x: 24; y: 20
            spacing: 12
            PageHeader { title: "Playlist Manager"; subtitle: sum.title ? sum.title : "Paste a playlist link in New Download to load it here." }
            Card {
                Layout.fillWidth: true
                visible: sum.total !== undefined && sum.total > 0
                implicitHeight: sumRow.implicitHeight + 32
                content: Flow {
                    id: sumRow
                    width: parent.width; spacing: 16
                    Text { text: "Total " + sum.total; color: Theme.text; font.family: Theme.font }
                    Text { text: "Selected " + sum.selected; color: Theme.accent; font.bold: true; font.family: Theme.font }
                    Text { text: "Duration " + (sum.selected_duration_text || "0:00"); color: Theme.muted; font.family: Theme.font }
                    Text { text: sum.est_size ? "Est. size " + (sum.est_size_complete ? "" : "\u2265 ") + Theme.fmtBytes(sum.est_size) : "Size unknown until analyzed"; color: Theme.muted; font.family: Theme.font }
                    Text { text: "Free space " + (sum.free_bytes ? Theme.fmtBytes(sum.free_bytes) : "?"); color: Theme.muted; font.family: Theme.font }
                    Text { text: "Unavailable " + sum.unavailable; color: sum.unavailable ? Theme.warning : Theme.muted; font.family: Theme.font }
                    Text { text: "Already downloaded " + sum.previously_downloaded; color: Theme.muted; font.family: Theme.font }
                    Text { text: sum.new_since_sync ? sum.new_since_sync + " new since last sync" : ""; color: Theme.success; font.family: Theme.font }
                }
            }
            Card {
                Layout.fillWidth: true
                implicitHeight: selCol.implicitHeight + 32
                content: ColumnLayout {
                    id: selCol
                    width: parent.width
                    Flow {
                        Layout.fillWidth: true; spacing: 6
                        Btn { text: "Select all"; onClicked: pg.act("all") }
                        Btn { text: "Deselect all"; onClicked: pg.act("none") }
                        Btn { text: "Invert"; onClicked: pg.act("invert") }
                        Btn { text: "Odd"; onClicked: pg.act("odd") }
                        Btn { text: "Even"; onClicked: pg.act("even") }
                        Btn { text: "Only available"; onClicked: pg.act("available") }
                        Btn { text: "Not yet downloaded"; onClicked: pg.act("new") }
                        Field { id: rangeF; width: 130; placeholderText: "e.g. 1-20, 50-100"; onAccepted: pg.act("range", text) }
                        Btn { text: "Select range"; onClicked: pg.act("range", rangeF.text) }
                        Field { id: nF; width: 60; placeholderText: "N"; validator: IntValidator { bottom: 1 } }
                        Btn { text: "First N"; onClicked: pg.act("first", nF.text) }
                        Btn { text: "Last N"; onClicked: pg.act("last", nF.text) }
                    }
                    RowLayout {
                        Field { Layout.fillWidth: true; placeholderText: "Search titles"; onTextChanged: { var f = pg.flt; f.search = text; pg.flt = f; pg.reload() } Accessible.name: "Search playlist" }
                        ComboBox { model: ["All", "Available", "Unavailable"]; onActivated: { var f = pg.flt; f.availability = ["all", "available", "unavailable"][currentIndex]; pg.flt = f; pg.reload() } }
                        ComboBox { model: ["Position", "Title", "Duration"]; onActivated: { var f = pg.flt; f.sort = ["position", "title", "duration"][currentIndex]; pg.flt = f; pg.reload() } }
                        Btn { text: "\u21C5"; tip: "Reverse order"; onClicked: { var f = pg.flt; f.reverse = !f.reverse; pg.flt = f; pg.reload() } }
                    }
                }
            }
            Rectangle {
                Layout.fillWidth: true; Layout.preferredHeight: 380; radius: Theme.radius; color: Theme.card; border.color: Theme.border; clip: true
                ListView {
                    id: lv
                    anchors.fill: parent; anchors.margins: 6
                    model: backend.playlist_model
                    reuseItems: true
                    cacheBuffer: 400
                    clip: true
                    ScrollBar.vertical: ScrollBar {}
                    delegate: Rectangle {
                        width: lv.width - 12; height: 56; radius: 8
                        color: selected ? Qt.rgba(0.36, 0.55, 1, 0.14) : "transparent"
                        RowLayout {
                            anchors.fill: parent; anchors.margins: 6; spacing: 10
                            CheckBox { checked: selected; enabled: available; onToggled: pg.act("toggle", checked, { index: index }); Accessible.name: "Select " + title }
                            Text { text: String(index).padStart(3, "0"); color: Theme.muted; Layout.preferredWidth: 34; font.family: "Consolas" }
                            Rectangle { Layout.preferredWidth: 64; Layout.preferredHeight: 40; radius: 6; color: Theme.cardAlt; clip: true
                                Image { anchors.fill: parent; source: thumbnail; asynchronous: true; fillMode: Image.PreserveAspectCrop; sourceSize.width: 128; cache: true } }
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 1
                                Text { text: title; color: available ? Theme.text : Theme.muted; elide: Text.ElideRight; Layout.fillWidth: true; font.family: Theme.font }
                                Text { text: channel; color: Theme.muted; font.pixelSize: 11; elide: Text.ElideRight; Layout.fillWidth: true }
                            }
                            Text { text: dur_text; color: Theme.muted; font.family: Theme.font }
                            Chip { text: !available ? (note || "unavailable") : (downloaded ? "downloaded" : "ready"); tone: !available ? Theme.error : (downloaded ? Theme.success : Theme.accent) }
                        }
                    }
                }
                Empty { anchors.centerIn: parent; visible: lv.count === 0; title: "No playlist loaded"; hint: "Analyze a playlist link in New Download"; glyph: "\u2630" }
            }
            FormatPanel { id: fp; Layout.fillWidth: true; backend: pg.backend; playlistTitle: sum.title || "" }
            RowLayout {
                spacing: 10
                Text { text: "Per-video overrides: use the Queue page after adding (change quality per task by re-adding that video with other settings)."; color: Theme.muted; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                Btn { text: backend.t("btn.add_queue"); primary: true; enabled: sum.selected > 0
                    onClicked: {
                        var items = JSON.parse(backend.selectedPlaylistItems())
                        var r = JSON.parse(backend.enqueue(JSON.stringify({ spec: fp.spec(), naming: fp.naming(), folder: fp.folder(), items: items, playlist: { id: backend.playlistId(), title: sum.title } })))
                        if (r.error) pg.toast("error", r.error)
                        else pg.toast(r.blocked && r.blocked.length ? "warning" : "success", r.added + " added to the queue" + (r.duplicates ? ", " + r.duplicates + " already there" : "") + (r.blocked && r.blocked.length ? ", " + r.blocked.length + " duplicate songs blocked" : ""))
                    } }
            }
        }
    }
}
