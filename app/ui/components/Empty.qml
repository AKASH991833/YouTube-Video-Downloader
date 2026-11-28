import QtQuick
import "."

Item {
    property string title: ""
    property string hint: ""
    property string glyph: "\u2B07"
    implicitHeight: 220
    Column {
        anchors.centerIn: parent
        spacing: 10
        Rectangle {
            width: 84; height: 84; radius: 42; anchors.horizontalCenter: parent.horizontalCenter
            color: Theme.cardAlt; border.color: Theme.border
            Text { anchors.centerIn: parent; text: glyph; font.pixelSize: 36; color: Theme.accent }
        }
        Text { text: title; color: Theme.text; font.pixelSize: 17; font.bold: true; anchors.horizontalCenter: parent.horizontalCenter; font.family: Theme.font }
        Text { text: hint; color: Theme.muted; font.pixelSize: 13; anchors.horizontalCenter: parent.horizontalCenter; font.family: Theme.font }
    }
}
