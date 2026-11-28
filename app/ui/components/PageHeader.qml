import QtQuick
import "."

Column {
    property string title: ""
    property string subtitle: ""
    spacing: 4
    Text { text: parent.title; color: Theme.text; font.pixelSize: 26; font.bold: true; font.family: Theme.font; Accessible.role: Accessible.Heading; Accessible.name: parent.title }
    Text { text: parent.subtitle; color: Theme.muted; font.pixelSize: 14; font.family: Theme.font; visible: text !== "" }
}
