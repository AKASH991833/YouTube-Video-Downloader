import QtQuick
import QtQuick.Controls.Basic
import "."

TextField {
    id: f
    color: Theme.text
    placeholderTextColor: Theme.muted
    font.family: Theme.font
    font.pixelSize: 14
    selectByMouse: true
    implicitHeight: 40
    leftPadding: 12
    rightPadding: 12
    background: Rectangle {
        radius: 10
        color: Theme.cardAlt
        border.color: f.activeFocus ? Theme.accent : Theme.border
        border.width: f.activeFocus ? 2 : 1
    }
}
