import QtQuick
import "."

Card {
    property string label: ""
    property string value: "0"
    property color tone: Theme.accent
    implicitWidth: 170
    implicitHeight: 92
    content: Column {
        spacing: 6
        Text { text: value; color: tone; font.pixelSize: 26; font.bold: true; font.family: Theme.font }
        Text { text: label; color: Theme.muted; font.pixelSize: 12; font.family: Theme.font }
    }
}
