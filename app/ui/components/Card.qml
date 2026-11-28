import QtQuick
import "."

Rectangle {
    id: root
    property alias content: inner.data
    property int padding: Theme.pad
    color: Theme.card
    radius: Theme.radius
    border.color: Theme.border
    border.width: 1
    // frosted top highlight
    Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; anchors.margins: 1; height: parent.height * 0.5; radius: parent.radius - 1; z: -1
        gradient: Gradient { GradientStop { position: 0; color: Qt.rgba(1,1,1,Theme.dark?0.07:0.25) } GradientStop { position: 1; color: "transparent" } } }
    implicitHeight: inner.childrenRect.height + padding * 2
    Item {
        id: inner
        anchors.fill: parent
        anchors.margins: root.padding
    }
}
