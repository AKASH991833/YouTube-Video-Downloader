import QtQuick
import "."

Rectangle {
    property string text: ""
    property color tone: Theme.accent
    radius: 9
    color: Qt.rgba(tone.r, tone.g, tone.b, 0.18)
    implicitHeight: 24
    implicitWidth: lbl.implicitWidth + 16
    Text {
        id: lbl
        anchors.centerIn: parent
        text: parent.text
        color: parent.tone
        font.pixelSize: 12
        font.family: Theme.font
    }
}
