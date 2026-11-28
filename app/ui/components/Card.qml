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
    implicitHeight: inner.childrenRect.height + padding * 2
    Item {
        id: inner
        anchors.fill: parent
        anchors.margins: root.padding
    }
}
