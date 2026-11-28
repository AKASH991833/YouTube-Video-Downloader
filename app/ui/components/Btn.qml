import QtQuick
import QtQuick.Controls.Basic
import "."

Button {
    id: b
    property bool primary: false
    property bool danger: false
    property string tip: ""
    implicitHeight: 38
    font.family: Theme.font
    font.pixelSize: 14
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: text
    ToolTip.visible: tip !== "" && hovered
    ToolTip.text: tip
    ToolTip.delay: 500
    contentItem: Text {
        text: b.text
        font: b.font
        color: b.primary ? Theme.accentText : (b.danger ? Theme.error : Theme.text)
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        opacity: b.enabled ? 1 : 0.45
    }
    background: Rectangle {
        radius: 10
        color: b.primary ? (b.down ? Qt.darker(Theme.accent, 1.2) : (b.hovered ? Qt.lighter(Theme.accent, 1.1) : Theme.accent))
                         : (b.hovered ? Theme.cardAlt : "transparent")
        border.color: b.activeFocus ? Theme.accent : (b.primary ? "transparent" : Theme.border)
        border.width: b.activeFocus ? 2 : 1
        opacity: b.enabled ? 1 : 0.5
    }
}
