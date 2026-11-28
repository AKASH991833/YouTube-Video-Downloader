import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"

Item {
    id: pg
    property var backend
    property var taskModel
    property string title: ""
    property string subtitle: ""
    property string emptyTitle: "Nothing here"
    property string emptyHint: ""
    property var bulk: []   // [{text, action}]
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 24; spacing: 12
        RowLayout {
            PageHeader { title: pg.title; subtitle: pg.subtitle; Layout.fillWidth: true }
            Repeater { model: pg.bulk; Btn { text: modelData.text; onClicked: backend.bulkAction(modelData.action) } }
        }
        ListView {
            id: lv
            Layout.fillWidth: true; Layout.fillHeight: true
            model: pg.taskModel; spacing: 8; clip: true; reuseItems: true
            ScrollBar.vertical: ScrollBar {}
            delegate: TaskRow { backend: pg.backend }
            add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 150 } }
            Empty { anchors.centerIn: parent; visible: lv.count === 0; title: pg.emptyTitle; hint: pg.emptyHint }
        }
    }
}
