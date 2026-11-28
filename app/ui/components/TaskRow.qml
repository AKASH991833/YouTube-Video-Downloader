import QtQuick
import QtQuick.Layouts
import "."

Rectangle {
    id: r
    property var backend
    property bool showControls: true
    width: ListView.view ? ListView.view.width : 600
    height: 92
    radius: Theme.radius
    color: Theme.card
    border.color: Theme.border

    RowLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 12
        Rectangle {
            Layout.preferredWidth: 100; Layout.preferredHeight: 62; radius: 8; color: Theme.cardAlt; clip: true
            Image { anchors.fill: parent; source: thumbnail; fillMode: Image.PreserveAspectCrop; asynchronous: true; cache: true; sourceSize.width: 200 }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            RowLayout {
                Text { Layout.fillWidth: true; text: title; color: Theme.text; font.pixelSize: 14; font.bold: true; elide: Text.ElideRight; font.family: Theme.font }
                Chip { text: status; tone: Theme.statusColor(status) }
            }
            Text {
                Layout.fillWidth: true
                text: error !== "" ? error : (format + " \u00B7 " + quality + (total > 0 ? " \u00B7 " + Theme.fmtBytes(done) + " / " + Theme.fmtBytes(total) : "")
                      + (speed > 0 ? " \u00B7 " + Theme.fmtBytes(speed) + "/s \u00B7 ETA " + Theme.fmtEta(eta) : ""))
                color: error !== "" ? Theme.error : Theme.muted
                font.pixelSize: 12; elide: Text.ElideRight; font.family: Theme.font
            }
            Rectangle {
                Layout.fillWidth: true; height: 8; radius: 4; color: Theme.cardAlt
                visible: status !== "completed" && status !== "failed" && status !== "cancelled"
                Rectangle {
                    width: parent.width * Math.max(0, Math.min(100, progress)) / 100; height: parent.height; radius: 4
                    gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Theme.accent } GradientStop { position: 1; color: Theme.accent2 } }
                    Behavior on width { NumberAnimation { duration: 200 } }
                }
            }
            Text { text: dest; color: Theme.muted; font.pixelSize: 11; elide: Text.ElideRight; Layout.fillWidth: true; font.family: Theme.font }
        }
        RowLayout {
            visible: showControls
            spacing: 4
            Btn { text: "\u23F8"; tip: "Pause"; visible: status === "downloading"; onClicked: backend.taskAction(id, "pause"); implicitWidth: 38 }
            Btn { text: "\u25B6"; tip: "Start / Resume"; visible: status === "paused" || status === "failed" || status === "cancelled"; onClicked: backend.taskAction(id, "resume"); implicitWidth: 38 }
            Btn { text: "\u21BB"; tip: "Retry"; visible: status === "failed"; onClicked: backend.taskAction(id, "retry"); implicitWidth: 38 }
            Btn { text: "\u25B2"; tip: "Move up"; visible: status === "queued" || status === "paused"; onClicked: backend.taskAction(id, "up"); implicitWidth: 34 }
            Btn { text: "\u25BC"; tip: "Move down"; visible: status === "queued" || status === "paused"; onClicked: backend.taskAction(id, "down"); implicitWidth: 34 }
            Btn { text: "P" + priority; tip: "Change priority"; visible: status === "queued" || status === "paused"; onClicked: backend.taskAction(id, "priority"); implicitWidth: 40 }
            Btn { text: "\uD83D\uDCC4"; tip: "Open file"; visible: status === "completed"; onClicked: backend.taskAction(id, "open_file"); implicitWidth: 38 }
            Btn { text: "\uD83D\uDCC1"; tip: "Open folder"; visible: status === "completed"; onClicked: backend.taskAction(id, "open_folder"); implicitWidth: 38 }
            Btn { text: "\uD83D\uDD17"; tip: "Copy source URL"; onClicked: backend.taskAction(id, "copy_url"); implicitWidth: 38 }
            Btn { text: "\u2715"; tip: "Cancel"; danger: true; visible: status === "downloading" || status === "queued" || status === "paused"; onClicked: backend.taskAction(id, "cancel"); implicitWidth: 38 }
            Btn { text: "\uD83D\uDDD1"; tip: "Remove from list"; danger: true; onClicked: backend.taskAction(id, "remove"); implicitWidth: 38 }
        }
    }
}
