import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "."

// Shared by New Download and Playlist Manager: format, naming, folder, schedule.
Card {
    id: p
    property var backend
    property var info: ({})            // analyzed video info (qualities etc.); {} for playlist-level
    property var sampleItems: []       // for the filename preview
    property string playlistTitle: ""
    property alias kindIndex: kind.currentIndex

    readonly property var heights: {
        var h = []
        if (info && info.qualities) { for (var i = 0; i < info.qualities.length; i++) { if (h.indexOf(info.qualities[i].height) < 0) h.push(info.qualities[i].height) } }
        return h
    }
    readonly property bool isVideo: kind.currentIndex === 0
    readonly property var qualityLabels: {
        var out = ["Best available"]
        if (heights.length > 0) { for (var i = 0; i < heights.length; i++) out.push(heights[i] + "p") }
        else { out = out.concat(["4320p", "2160p", "1440p", "1080p", "720p", "480p", "360p", "240p", "144p"]) }
        return out
    }

    function applyPreset(name) {
        var all = JSON.parse(backend.presetList())
        var s = all.builtin[name] || all.custom[name]
        if (!s) return
        kind.currentIndex = s.kind === "audio" ? 1 : 0
        if (s.kind === "video") {
            container.currentIndex = Math.max(0, container.model.indexOf(s.container || "mp4"))
            var q = s.height ? s.height + "p" : "Best available"
            quality.currentIndex = Math.max(0, quality.model.indexOf(q))
        } else {
            afmt.currentIndex = Math.max(0, afmt.model.indexOf(s.audio_format || "mp3"))
            abr.currentIndex = Math.max(0, abr.model.indexOf(s.bitrate || "best"))
        }
    }
    function spec() {
        var q = quality.currentText
        var h = q === "Best available" ? null : parseInt(q)
        return {
            kind: isVideo ? "video" : "audio", height: h, container: container.currentText,
            audio_format: afmt.currentText, bitrate: abr.currentText,
            subtitles: subs.text.trim() === "" ? [] : subs.text.split(",").map(function (x) { return x.trim() }).filter(function (x) { return x !== "" }),
            sub_format: subFmt.currentText, embed_subs: embedSubs.checked,
            embed_thumbnail: embedThumb.checked, save_thumbnail: saveThumb.checked, embed_metadata: true,
            fallback_policy: fallback.currentText === "Next lower" ? "next_lower" : (fallback.currentText === "Best available" ? "best_available" : (fallback.currentText === "Skip" ? "skip" : "ask")),
            fps: fps.currentIndex === 0 ? null : parseInt(fps.currentText), hdr: hdr.checked,
            vcodec: vcodec.currentIndex === 0 ? null : vcodec.currentText.toLowerCase().replace(".", "")
        }
    }
    function naming() {
        return { template: tpl.text, numbering: numMode.currentValue, padding: pad.value, start: startNum.value, prefix: prefix.text, suffix: suffix.text }
    }
    function folder() {
        return { base: destField.text, playlist_folder: plFolder.checked, by_channel: byChannel.checked, by_format: byFormat.checked,
                 by_resolution: byRes.checked, by_date: byDate.checked, separate_av: sepAV.checked, custom: customDir.text }
    }
    function refreshPreview() {
        var items = sampleItems.length ? sampleItems : [{ title: "Sample Song", channel: "Channel", id: "abc123", index: 5 }, { title: "Another Song", channel: "Channel", id: "def456", index: 12 }]
        var r = JSON.parse(backend.previewNames(JSON.stringify({ template: tpl.text, numbering: numMode.currentValue, padding: pad.value, start: startNum.value,
            ext: isVideo ? container.currentText : afmt.currentText, items: items, playlist: playlistTitle, dir: destField.text,
            prefix: prefix.text, suffix: suffix.text, resolution: quality.currentText })))
        previewText.text = r.error !== "" ? r.error : r.names.join("\n")
        previewText.color = r.error !== "" ? Theme.error : Theme.muted
        audioNote.text = isVideo ? "" : backend.audioNote(info && info.source_abr ? info.source_abr : 0, afmt.currentText, abr.currentText)
    }
    Component.onCompleted: { destField.text = backend.downloadDir; refreshPreview() }
    onSampleItemsChanged: refreshPreview()
    Connections { target: backend; function onSettingsChanged() { if (destField.text === "") destField.text = backend.downloadDir } }

    implicitHeight: col.implicitHeight + 32
    content: ColumnLayout {
        id: col
        width: p.width - 32
        spacing: 10
        Text { text: "Format"; color: Theme.text; font.bold: true; font.pixelSize: 16; font.family: Theme.font }
        RowLayout {
            spacing: 10
            ComboBox { id: preset; model: ["Preset...", "best_video", "8k", "4k", "full_hd", "mobile", "small", "best_audio", "dj_mp3", "lossless", "original"]
                       onActivated: { if (currentIndex > 0) p.applyPreset(currentText) }
                       ToolTip.visible: hovered; ToolTip.text: "Quick presets" ; Accessible.name: "Preset" }
            ComboBox { id: kind; model: ["Video", "Audio only"]; onCurrentIndexChanged: p.refreshPreview(); Accessible.name: "Media type" }
            ComboBox { id: quality; visible: isVideo; model: p.qualityLabels; Accessible.name: "Video quality"; onCurrentIndexChanged: p.refreshPreview() }
            ComboBox { id: container; visible: isVideo; model: ["mp4", "mkv", "webm", "mov", "avi", "original"]; Accessible.name: "Container"; onCurrentIndexChanged: p.refreshPreview() }
            ComboBox { id: afmt; visible: !isVideo; model: ["mp3", "m4a", "aac", "wav", "flac", "opus", "ogg", "original"]; Accessible.name: "Audio format"; onCurrentIndexChanged: p.refreshPreview() }
            ComboBox { id: abr; visible: !isVideo; model: ["best", "vbr", "320", "256", "192", "160", "128", "96", "64"]; Accessible.name: "Audio bitrate"; onCurrentIndexChanged: p.refreshPreview() }
        }
        RowLayout {
            visible: isVideo
            spacing: 10
            Text { text: "FPS"; color: Theme.muted; font.family: Theme.font }
            ComboBox { id: fps; model: ["Any", "24", "25", "30", "50", "60"] }
            Text { text: "Codec"; color: Theme.muted; font.family: Theme.font }
            ComboBox { id: vcodec; model: ["Any", "H264", "H265", "VP9", "AV1"] }
            CheckBox { id: hdr; text: "HDR only"; enabled: info && info.hdr === true; palette.windowText: Theme.text }
            Text { text: "If quality missing"; color: Theme.muted; font.family: Theme.font }
            ComboBox { id: fallback; model: ["Next lower", "Best available", "Skip", "Ask"] }
        }
        Text { id: audioNote; Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.warning; font.pixelSize: 12; visible: text !== ""; font.family: Theme.font }
        RowLayout {
            spacing: 10
            Text { text: "Subtitles (e.g. en,hi)"; color: Theme.muted; font.family: Theme.font }
            Field { id: subs; Layout.preferredWidth: 150; placeholderText: info && info.subtitles && info.subtitles.length ? info.subtitles.slice(0, 4).join(",") : "none" }
            ComboBox { id: subFmt; model: ["srt", "vtt"] }
            CheckBox { id: embedSubs; text: "Embed"; palette.windowText: Theme.text }
            CheckBox { id: embedThumb; text: "Embed thumbnail"; checked: true; palette.windowText: Theme.text }
            CheckBox { id: saveThumb; text: "Save thumbnail file"; palette.windowText: Theme.text }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }
        Text { text: "File names"; color: Theme.text; font.bold: true; font.pixelSize: 16; font.family: Theme.font }
        RowLayout {
            spacing: 10
            ComboBox { id: tplPick; model: ["Title only", "Serial + Title", "Serial + Artist + Title", "Channel + Title", "Title + Resolution", "Title + Video ID", "Custom"]
                onActivated: {
                    var t = ["{title}", "{serial} - {title}", "{serial} - {artist} - {title}", "{channel} - {title}", "{title} - {resolution}", "{title} [{id}]"]
                    if (currentIndex < 6) { tpl.text = t[currentIndex]; if (currentIndex === 1 || currentIndex === 2) { if (numMode.currentIndex === 0) numMode.currentIndex = 2 } }
                    p.refreshPreview()
                }
                Accessible.name: "Name template" }
            Field { id: tpl; Layout.fillWidth: true; text: "{title}"; onTextChanged: p.refreshPreview(); placeholderText: "{title} {serial} {channel} {artist} {resolution} {id} {playlist} {date}" }
        }
        RowLayout {
            spacing: 10
            ComboBox { id: numMode; textRole: "label"; valueRole: "value"
                model: [{ label: "No numbering", value: "none" }, { label: "Original playlist numbers", value: "playlist" }, { label: "Continuous (selected only)", value: "continuous" }, { label: "Continue from existing files", value: "continue_existing" }]
                onCurrentIndexChanged: p.refreshPreview(); Accessible.name: "Numbering" }
            Text { text: "Digits"; color: Theme.muted; font.family: Theme.font }
            SpinBox { id: pad; from: 1; to: 8; value: 3; onValueChanged: p.refreshPreview() }
            Text { text: "Start"; color: Theme.muted; font.family: Theme.font }
            SpinBox { id: startNum; from: 0; to: 100000; value: 1; editable: true; onValueChanged: p.refreshPreview() }
            Field { id: prefix; Layout.preferredWidth: 90; placeholderText: "Prefix"; onTextChanged: p.refreshPreview() }
            Field { id: suffix; Layout.preferredWidth: 90; placeholderText: "Suffix"; onTextChanged: p.refreshPreview() }
        }
        Rectangle {
            Layout.fillWidth: true; implicitHeight: previewText.implicitHeight + 20; radius: 10; color: Theme.cardAlt
            Text { id: previewText; anchors.fill: parent; anchors.margins: 10; color: Theme.muted; font.family: "Consolas"; font.pixelSize: 12; wrapMode: Text.WrapAnywhere }
            Accessible.name: "Filename preview"
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }
        Text { text: "Folder"; color: Theme.text; font.bold: true; font.pixelSize: 16; font.family: Theme.font }
        RowLayout {
            Field { id: destField; Layout.fillWidth: true; placeholderText: "Download folder"; onTextChanged: p.refreshPreview() }
            Btn { text: "Browse"; onClicked: folderDlg.open() }
            Btn { text: "Open"; onClicked: backend.openFolder(destField.text) }
        }
        Flow {
            Layout.fillWidth: true
            spacing: 8
            CheckBox { id: plFolder; text: "Playlist-name folder"; checked: true; palette.windowText: Theme.text }
            CheckBox { id: sepAV; text: "Separate Audio / Video"; palette.windowText: Theme.text }
            CheckBox { id: byChannel; text: "By channel"; palette.windowText: Theme.text }
            CheckBox { id: byFormat; text: "By format"; palette.windowText: Theme.text }
            CheckBox { id: byRes; text: "By resolution"; palette.windowText: Theme.text }
            CheckBox { id: byDate; text: "By date"; palette.windowText: Theme.text }
            Field { id: customDir; width: 160; placeholderText: "Custom folder name" }
        }
    }
    property alias schedule: dummy
    QtObject { id: dummy }
    function openFolderDialog() { folderDlg.open() }
    FolderDialogShim { id: folderDlg; onPicked: function (path) { destField.text = path; backend.setDownloadDir(path) } }
}
