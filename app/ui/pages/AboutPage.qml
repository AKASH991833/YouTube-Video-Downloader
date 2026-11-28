import QtQuick
import QtQuick.Layouts
import "../components"

Flickable {
    id: pg
    property var backend
    contentHeight: col.implicitHeight + 40
    clip: true
    ColumnLayout {
        id: col
        width: pg.width - 48; x: 24; y: 20; spacing: 12
        PageHeader { title: "About & Help"; subtitle: "YouTube Video Downloader Pro " + backend.version }
        Card { Layout.fillWidth: true; implicitHeight: 130
            content: Column { spacing: 6; width: parent.width
                Text { text: "Use it responsibly"; color: Theme.text; font.bold: true; font.family: Theme.font }
                Text { text: "Download only videos you own, that are licensed for download, or that you have permission to save. This app does not bypass DRM, sign-in walls, paywalls or any access control, and YouTube's Terms of Service limit downloading. You are responsible for how you use it."; color: Theme.muted; wrapMode: Text.WordWrap; width: parent.width; font.family: Theme.font } } }
        Card { Layout.fillWidth: true; implicitHeight: 230
            content: Column { spacing: 6; width: parent.width
                Text { text: "Quick help"; color: Theme.text; font.bold: true; font.family: Theme.font }
                Text { text: "1. Paste a link in New Download and press Analyze.\n2. Pick a preset or choose quality and format. Only qualities that really exist are listed.\n3. Check the filename preview and the folder, then Download.\n4. Playlists open in the Playlist Manager where you pick any videos, ranges, odd/even, first or last N.\n5. Pause, resume and reorder in Download Queue. Unfinished downloads resume after a restart.\n6. Something wrong? Open Diagnostics."; color: Theme.muted; wrapMode: Text.WordWrap; width: parent.width; font.family: Theme.font } } }
        Card { Layout.fillWidth: true; implicitHeight: 150
            content: Column { spacing: 6; width: parent.width
                Text { text: "Keyboard"; color: Theme.text; font.bold: true; font.family: Theme.font }
                Text { text: "Ctrl+1 to Ctrl+9: jump to pages   Ctrl+V on Home: paste   Tab / Shift+Tab: move between controls   Space/Enter: press a focused button"; color: Theme.muted; wrapMode: Text.WordWrap; width: parent.width; font.family: Theme.font }
                Text { text: "Third-party components: yt-dlp (Unlicense), FFmpeg (LGPL/GPL build), Deno (MIT), Qt for Python / PySide6 (LGPL). Full notices are in THIRD_PARTY_NOTICES.md."; color: Theme.muted; wrapMode: Text.WordWrap; width: parent.width; font.pixelSize: 12; font.family: Theme.font } } }
    }
}
