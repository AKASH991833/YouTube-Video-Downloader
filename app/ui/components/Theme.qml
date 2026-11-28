pragma Singleton
import QtQuick

QtObject {
    property bool dark: true
    readonly property color bg: dark ? "#0b1020" : "#f3f5fb"
    readonly property color sidebar: dark ? "#0f1630" : "#ffffff"
    readonly property color card: dark ? "#151d3b" : "#ffffff"
    readonly property color cardAlt: dark ? "#1b2549" : "#eef1fa"
    readonly property color border: dark ? "#263261" : "#d9deef"
    readonly property color text: dark ? "#eef1ff" : "#141a33"
    readonly property color muted: dark ? "#9aa5d1" : "#56608a"
    readonly property color accent: "#5b8cff"
    readonly property color accent2: "#8b5cf6"
    readonly property color accentText: "#ffffff"
    readonly property color success: "#34c38f"
    readonly property color warning: "#f1b44c"
    readonly property color error: "#f46a6a"
    readonly property int radius: 14
    readonly property int pad: 16
    readonly property string font: "Segoe UI"
    function fmtBytes(b) {
        if (!b || b <= 0) return "0 B"
        var u = ["B", "KB", "MB", "GB", "TB"], i = 0
        while (b >= 1024 && i < 4) { b /= 1024; i++ }
        return b.toFixed(i === 0 ? 0 : 1) + " " + u[i]
    }
    function fmtEta(s) {
        if (s === undefined || s < 0) return "--"
        var h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60
        return h > 0 ? h + "h " + m + "m" : (m > 0 ? m + "m " + x + "s" : x + "s")
    }
    function statusColor(s) {
        if (s === "completed") return success
        if (s === "failed") return error
        if (s === "cancelled" || s === "skipped") return muted
        if (s === "paused" || s === "waiting") return warning
        return accent
    }
}
