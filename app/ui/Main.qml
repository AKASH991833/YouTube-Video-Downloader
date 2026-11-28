import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Shapes
import "components"
import "pages"

ApplicationWindow {
    id: win
    width: 1280; height: 800; minimumWidth: 900; minimumHeight: 600
    visible: true
    title: appBackend.t("app.title")
    color: Theme.bg
    property int page: 0
    property var navItems: [
        ["nav.home", "\u2302"], ["nav.new", "\u2B07"], ["nav.playlist", "\u2630"], ["nav.active", "\u25B6"], ["nav.queue", "\u29D6"],
        ["nav.completed", "\u2714"], ["nav.failed", "\u26A0"], ["nav.library", "\u25A6"], ["nav.converter", "\u21C4"], ["nav.history", "\u23F2"],
        ["nav.settings", "\u2699"], ["nav.updates", "\u21BB"], ["nav.diagnostics", "\u2695"], ["nav.about", "\u2139"]]
    property int langRev: 0
    Connections { target: appBackend; function onLanguageChanged() { win.langRev++ } }

    function applyTheme() {
        var t = appBackend.getSetting("theme")
        Theme.dark = t === "dark" || (t === "system" && Qt.styleHints.colorScheme !== Qt.Light)
    }
    Component.onCompleted: {
        applyTheme()
        var g = appBackend.getSetting("window_geometry")
        if (g) { var p = g.split(","); if (p.length === 4) { x = +p[0]; y = +p[1]; width = +p[2]; height = +p[3] } }
    }
    Connections { target: Qt.styleHints; function onColorSchemeChanged() { win.applyTheme() } }
    onClosing: appBackend.setSetting("window_geometry", x + "," + y + "," + width + "," + height)
    function toastMsg(k, m) { toast.show(k, m) }

    Shortcut { sequence: "Ctrl+1"; onActivated: page = 0 }
    Shortcut { sequence: "Ctrl+2"; onActivated: page = 1 }
    Shortcut { sequence: "Ctrl+3"; onActivated: page = 2 }
    Shortcut { sequence: "Ctrl+4"; onActivated: page = 3 }
    Shortcut { sequence: "Ctrl+5"; onActivated: page = 4 }
    Shortcut { sequence: "Ctrl+6"; onActivated: page = 5 }
    Shortcut { sequence: "Ctrl+7"; onActivated: page = 7 }
    Shortcut { sequence: "Ctrl+8"; onActivated: page = 8 }
    Shortcut { sequence: "Ctrl+9"; onActivated: page = 10 }

    Connections {
        target: appBackend
        function onToast(k, m) { win.toastMsg(k, m) }
        function onClipboardUrl(u) { clipBar.url = u; clipBar.visible = true }
        function onAllDone() { win.toastMsg("success", "All downloads finished"); } 
    }

    // Glass backdrop: soft gradient plus coloured glow orbs; translucent cards sit on top
    Rectangle {
        anchors.fill: parent; z: -10
        gradient: Gradient {
            GradientStop { position: 0.0; color: Theme.dark ? "#0b1030" : "#e4e9ff" }
            GradientStop { position: 0.5; color: Theme.dark ? "#1a1146" : "#efe4ff" }
            GradientStop { position: 1.0; color: Theme.dark ? "#06222e" : "#dff4ff" }
        }
        Shape { id: orb0; x: parent.width * 0.5; y: -parent.height * 0.3; width: parent.height * 1.3; height: width; preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: "transparent"
                fillGradient: RadialGradient { centerX: orb0.width / 2; centerY: orb0.width / 2; centerRadius: orb0.width / 2; focalX: centerX; focalY: centerY
                    GradientStop { position: 0; color: Qt.rgba(0.55,0.36,0.96,0.75 * (Theme.dark ? 1 : 0.8)) } GradientStop { position: 1; color: Qt.rgba(0.55,0.36,0.96,0) } }
                PathRectangle { x: 0; y: 0; width: orb0.width; height: orb0.height } } }
        Shape { id: orb1; x: -parent.width * 0.15; y: parent.height * 0.35; width: parent.height * 1.1; height: width; preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: "transparent"
                fillGradient: RadialGradient { centerX: orb1.width / 2; centerY: orb1.width / 2; centerRadius: orb1.width / 2; focalX: centerX; focalY: centerY
                    GradientStop { position: 0; color: Qt.rgba(0.13,0.83,0.93,0.55 * (Theme.dark ? 1 : 0.8)) } GradientStop { position: 1; color: Qt.rgba(0.13,0.83,0.93,0) } }
                PathRectangle { x: 0; y: 0; width: orb1.width; height: orb1.height } } }
        Shape { id: orb2; x: parent.width * 0.3; y: parent.height * 0.5; width: parent.height * 0.9; height: width; preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: "transparent"
                fillGradient: RadialGradient { centerX: orb2.width / 2; centerY: orb2.width / 2; centerRadius: orb2.width / 2; focalX: centerX; focalY: centerY
                    GradientStop { position: 0; color: Qt.rgba(0.96,0.45,0.71,0.45 * (Theme.dark ? 1 : 0.8)) } GradientStop { position: 1; color: Qt.rgba(0.96,0.45,0.71,0) } }
                PathRectangle { x: 0; y: 0; width: orb2.width; height: orb2.height } } }
        Rectangle { anchors.fill: parent; color: Theme.dark ? Qt.rgba(0.04, 0.05, 0.14, 0.35) : Qt.rgba(1, 1, 1, 0.15) }
    }

    RowLayout {
        anchors.fill: parent; spacing: 0
        Rectangle {
            Layout.preferredWidth: 224; Layout.fillHeight: true; color: Theme.sidebar
            border.color: Theme.border; border.width: 1
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 12; spacing: 3
                RowLayout {
                    Layout.bottomMargin: 10; spacing: 10
                    Rectangle { width: 36; height: 36; radius: 10
                        gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Theme.accent } GradientStop { position: 1; color: Theme.accent2 } }
                        Text { anchors.centerIn: parent; text: "\u25B6"; color: "white"; font.pixelSize: 16 } }
                    Text { text: "Video Downloader\nPro"; color: Theme.text; font.bold: true; font.pixelSize: 14; font.family: Theme.font }
                }
                Repeater {
                    model: win.navItems
                    Rectangle {
                        Layout.fillWidth: true; height: 38; radius: 10
                        color: win.page === index ? Qt.rgba(0.36, 0.55, 1, 0.18) : (ma.containsMouse || activeFocus ? Theme.cardAlt : "transparent")
                        border.color: activeFocus ? Theme.accent : "transparent"
                        activeFocusOnTab: true
                        Keys.onReturnPressed: win.page = index
                        Keys.onSpacePressed: win.page = index
                        Accessible.role: Accessible.PageTab
                        Accessible.name: appBackend.t(modelData[0])
                        Rectangle { width: 3; height: 20; radius: 2; color: Theme.accent; anchors.verticalCenter: parent.verticalCenter; visible: win.page === index }
                        RowLayout { anchors.fill: parent; anchors.leftMargin: 14; spacing: 10
                            Text { text: modelData[1]; color: win.page === index ? Theme.accent : Theme.muted; font.pixelSize: 15; Layout.preferredWidth: 20 }
                            Text { text: { win.langRev; return appBackend.t(modelData[0]) } color: win.page === index ? Theme.text : Theme.muted; font.pixelSize: 14; font.family: Theme.font; Layout.fillWidth: true }
                            Rectangle { visible: (index === 3 && appBackend.active_model.rowCount() > 0) || (index === 6 && appBackend.failed_model.rowCount() > 0); width: 8; height: 8; radius: 4; color: index === 6 ? Theme.error : Theme.success }
                        }
                        MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: win.page = index; cursorShape: Qt.PointingHandCursor }
                    }
                }
                Item { Layout.fillHeight: true }
                Text { text: "v" + appBackend.version; color: Theme.muted; font.pixelSize: 11 }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 0
            Rectangle {
                id: clipBar
                property string url: ""
                visible: false; Layout.fillWidth: true; height: 46; color: Theme.cardAlt
                RowLayout { anchors.fill: parent; anchors.margins: 8
                    Text { text: "Link copied: " + clipBar.url; color: Theme.text; elide: Text.ElideMiddle; Layout.fillWidth: true; font.family: Theme.font }
                    Btn { text: "Download this"; primary: true; onClicked: { clipBar.visible = false; win.page = 1; newPage.analyzeUrl(clipBar.url) } }
                    Btn { text: "Dismiss"; onClicked: clipBar.visible = false } }
            }
            Rectangle {
                visible: appBackend.recoveredCount > 0 && !recDismissed.on; Layout.fillWidth: true; height: 40; color: Qt.rgba(0.2, 0.76, 0.56, 0.18)
                QtObject { id: recDismissed; property bool on: false }
                RowLayout { anchors.fill: parent; anchors.margins: 8
                    Text { text: "Resumed " + appBackend.recoveredCount + " unfinished download(s) from last time."; color: Theme.text; Layout.fillWidth: true; font.family: Theme.font }
                    Btn { text: "OK"; onClicked: recDismissed.on = true } }
            }
            StackLayout {
                Layout.fillWidth: true; Layout.fillHeight: true
                currentIndex: win.page
                HomePage { backend: appBackend; onQuickDownload: function (u) { win.page = 1; newPage.analyzeUrl(u) }; onGoTo: function (p) { win.page = p } }
                NewDownloadPage { id: newPage; backend: appBackend; onOpenPlaylist: win.page = 2; onToast: function (k, m) { win.toastMsg(k, m) } }
                PlaylistPage { backend: appBackend; onToast: function (k, m) { win.toastMsg(k, m) } }
                TaskListPage { backend: appBackend; taskModel: appBackend.active_model; title: appBackend.t("nav.active"); subtitle: "Downloads running right now"
                    emptyTitle: "No active downloads"; emptyHint: "Start one from New Download"
                    bulk: [{ text: "Pause all", action: "pause_all" }, { text: "Resume all", action: "resume_all" }] }
                TaskListPage { backend: appBackend; taskModel: appBackend.queue_model; title: appBackend.t("nav.queue"); subtitle: "Waiting, scheduled and paused. Order and priority decide what starts next."
                    emptyTitle: "The queue is empty"; emptyHint: "Add videos from New Download or a playlist"
                    bulk: [{ text: "Pause all", action: "pause_all" }, { text: "Resume all", action: "resume_all" }, { text: "Cancel queued", action: "cancel_queued" }] }
                TaskListPage { backend: appBackend; taskModel: appBackend.completed_model; title: appBackend.t("nav.completed"); subtitle: "Finished downloads"
                    emptyTitle: "Nothing completed yet"; emptyHint: "Finished downloads appear here"
                    bulk: [{ text: "Clear completed", action: "clear_completed" }] }
                TaskListPage { backend: appBackend; taskModel: appBackend.failed_model; title: appBackend.t("nav.failed"); subtitle: "Failed or cancelled. Retry after fixing the problem shown."
                    emptyTitle: "No failed downloads"; emptyHint: "Good news"
                    bulk: [{ text: "Retry all failed", action: "retry_failed" }] }
                LibraryPage { backend: appBackend; library: true; onToast: function (k, m) { win.toastMsg(k, m) } }
                ConverterPage { backend: appBackend; onToast: function (k, m) { win.toastMsg(k, m) } }
                LibraryPage { backend: appBackend; library: false; onToast: function (k, m) { win.toastMsg(k, m) } }
                SettingsPage { backend: appBackend; onToast: function (k, m) { win.toastMsg(k, m) }; onThemeChanged: win.applyTheme() }
                UpdatesPage { backend: appBackend }
                DiagnosticsPage { backend: appBackend; onToast: function (k, m) { win.toastMsg(k, m) } }
                AboutPage { backend: appBackend }
            }
        }
    }
    Toast { id: toast; anchors.bottom: parent.bottom; anchors.bottomMargin: 24; anchors.horizontalCenter: parent.horizontalCenter; z: 100 }
}
