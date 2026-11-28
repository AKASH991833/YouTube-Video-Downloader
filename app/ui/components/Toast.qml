import QtQuick
import "."

Rectangle {
    id: t
    property string kind: "info"
    property string message: ""
    function show(k, m) { kind = k; message = m; opacity = 1; hide.restart() }
    width: Math.min(460, lbl.implicitWidth + 40)
    height: 44
    radius: 12
    opacity: 0
    visible: opacity > 0
    color: Theme.card
    border.color: kind === "error" ? Theme.error : (kind === "warning" ? Theme.warning : (kind === "success" ? Theme.success : Theme.accent))
    border.width: 1
    Behavior on opacity { NumberAnimation { duration: 180 } }
    Timer { id: hide; interval: 4200; onTriggered: t.opacity = 0 }
    Text { id: lbl; anchors.centerIn: parent; text: t.message; color: Theme.text; font.pixelSize: 13; font.family: Theme.font; elide: Text.ElideRight; width: Math.min(implicitWidth, 420) }
    Accessible.role: Accessible.AlertMessage
    Accessible.name: message
}
