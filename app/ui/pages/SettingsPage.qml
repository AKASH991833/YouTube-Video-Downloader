import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"

Item {
    id: pg
    property var backend
    signal toast(string kind, string msg)
    property int cat: 0
    property int rev: 0
    readonly property var cats: [
        { name: "General", items: [
            { key: "language", label: "Language", type: "combo", opts: ["en", "hi"], names: ["English", "\u0939\u093F\u0928\u094D\u0926\u0940"] },
            { key: "tray_enabled", label: "Keep running in the system tray when closed", type: "bool" },
            { key: "post_action", label: "When all downloads finish", type: "combo", opts: ["none", "notify", "open_folder", "sound", "exit", "sleep", "shutdown"], names: ["Do nothing", "Show notification", "Open download folder", "Play sound", "Exit app", "Sleep computer", "Shut down (with 60 s cancel countdown)"] } ] },
        { name: "Appearance", items: [
            { key: "theme", label: "Theme", type: "combo", opts: ["system", "dark", "light"], names: ["Follow system", "Dark", "Light"] } ] },
        { name: "Downloads", items: [
            { key: "max_concurrent", label: "Simultaneous downloads", type: "spin", from: 1, to: 8 },
            { key: "fragments", label: "Parallel fragments per download", type: "spin", from: 1, to: 16 },
            { key: "retry_limit", label: "Automatic retries", type: "spin", from: 0, to: 20 },
            { key: "default_preset", label: "Default preset", type: "combo", opts: ["best_video", "8k", "4k", "full_hd", "mobile", "small", "best_audio", "dj_mp3", "lossless", "original"] },
            { key: "quality_fallback", label: "If the chosen quality is missing", type: "combo", opts: ["next_lower", "best_available", "skip", "ask"], names: ["Next lower", "Best available", "Skip", "Ask"] } ] },
        { name: "Network", items: [
            { key: "speed_limit_kbps", label: "Speed limit in KB/s (0 = unlimited)", type: "spin", from: 0, to: 1000000 } ] },
        { name: "File Naming", items: [
            { key: "name_template", label: "Default name template", type: "text" },
            { key: "numbering", label: "Default numbering", type: "combo", opts: ["none", "playlist", "continuous", "continue_existing"], names: ["None", "Original playlist numbers", "Continuous", "Continue from existing"] },
            { key: "number_padding", label: "Number digits", type: "spin", from: 1, to: 8 } ] },
        { name: "Storage", items: [
            { key: "download_dir", label: "Default download folder", type: "text" },
            { key: "audio_dir", label: "Default audio folder (optional)", type: "text" },
            { key: "video_dir", label: "Default video folder (optional)", type: "text" },
            { key: "separate_av_folders", label: "Separate Audio and Video folders", type: "bool" } ] },
        { name: "Audio & Video", items: [
            { key: "default_container", label: "Default video format", type: "combo", opts: ["mp4", "mkv", "webm", "mov", "original"] },
            { key: "default_audio_format", label: "Default audio format", type: "combo", opts: ["mp3", "m4a", "aac", "wav", "flac", "opus", "ogg", "original"] } ] },
        { name: "Duplicates", items: [
            { key: "block_duplicates", label: "Block duplicate songs/videos (same video, or same title and length)", type: "bool" } ] },
        { name: "Playlist", items: [
            { key: "playlist_folder", label: "Create a folder named after the playlist", type: "bool" } ] },
        { name: "Notifications", items: [
            { key: "notifications", label: "Show notifications", type: "bool" } ] },
        { name: "Privacy", items: [
            { key: "clipboard_monitor", label: "Offer to download links copied to the clipboard (off by default)", type: "bool" } ] },
        { name: "Updates", items: [
            { key: "auto_update_engine", label: "Install engine updates automatically (otherwise ask first)", type: "bool" } ] }
    ]
    RowLayout {
        anchors.fill: parent; anchors.margins: 24; spacing: 16
        ColumnLayout {
            Layout.preferredWidth: 190; Layout.maximumWidth: 190; Layout.fillHeight: true; spacing: 4
            PageHeader { title: "Settings" }
            Repeater {
                model: pg.cats
                Btn { text: modelData.name; Layout.fillWidth: true; primary: pg.cat === index; onClicked: pg.cat = index }
            }
            Item { Layout.fillHeight: true }
            Btn { text: "Export settings"; Layout.fillWidth: true; onClicked: exp.open() }
            Btn { text: "Import settings"; Layout.fillWidth: true; onClicked: imp.open() }
            Btn { text: "Reset all"; Layout.fillWidth: true; danger: true; onClicked: rst.open() }
        }
        Flickable {
            id: flick
            Layout.fillWidth: true; Layout.fillHeight: true; clip: true; contentHeight: sc.implicitHeight + 20; contentWidth: width
            Column {
                id: sc
                width: flick.width; spacing: 10
                Repeater {
                    model: pg.cats[pg.cat].items
                    delegate: Card {
                        width: sc.width; implicitHeight: 64
                        content: RowLayout {
                            width: parent.width; height: 32
                            Text { text: modelData.label; color: Theme.text; Layout.fillWidth: true; wrapMode: Text.WordWrap; font.family: Theme.font }
                            Loader {
                                sourceComponent: modelData.type === "bool" ? sw : (modelData.type === "combo" ? cb : (modelData.type === "spin" ? sp : tx))
                                property var it: modelData
                                property int r: pg.rev
                            }
                        }
                    }
                }
            }
        }
    }
    Component { id: sw; Switch { checked: backend.getSetting(it.key) === "true"; onToggled: backend.setSetting(it.key, checked ? "true" : "false"); Accessible.name: it.label } }
    Component { id: cb; ComboBox { model: it.names ? it.names : it.opts; currentIndex: Math.max(0, it.opts.indexOf(backend.getSetting(it.key))); implicitWidth: 260
        onActivated: { backend.setSetting(it.key, it.opts[currentIndex]); if (it.key === "theme") pg.themeChanged() } Accessible.name: it.label } }
    Component { id: sp; SpinBox { from: it.from; to: it.to; editable: true; value: parseInt(backend.getSetting(it.key)) || 0; onValueModified: backend.setSetting(it.key, value); Accessible.name: it.label } }
    Component { id: tx; Field { implicitWidth: 300; text: backend.getSetting(it.key); onEditingFinished: backend.setSetting(it.key, text); Accessible.name: it.label } }
    signal themeChanged()
    FileDialogShim { id: exp; save: true; saveName: "ytdp-settings.json"; filters: ["JSON (*.json)"]; onPicked: function (p) { var e = backend.exportSettings(p); pg.toast(e ? "error" : "success", e || "Settings exported") } }
    FileDialogShim { id: imp; filters: ["JSON (*.json)"]; onPicked: function (p) { pg.toast("info", backend.importSettings(p)); pg.rev++ } }
    Dialog {
        id: rst
        modal: true; anchors.centerIn: Overlay.overlay; width: 400; title: "Reset all settings?"
        background: Rectangle { color: Theme.card; radius: 14; border.color: Theme.border }
        header: Text { text: rst.title; color: Theme.text; font.bold: true; font.pixelSize: 17; padding: 16 }
        contentItem: Column { spacing: 10; padding: 6
            Text { text: "Your downloads and history are not touched."; color: Theme.muted; width: 360; wrapMode: Text.WordWrap }
            Btn { text: "Reset"; width: 360; danger: true; onClicked: { backend.resetSettings(); pg.rev++; rst.close(); pg.themeChanged() } }
            Btn { text: "Cancel"; width: 360; onClicked: rst.close() } }
    }
}
