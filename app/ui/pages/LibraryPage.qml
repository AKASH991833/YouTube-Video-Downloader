import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"

Item {
    id: pg
    property var backend
    property bool library: true   // true = grid/list media library, false = history table
    property bool grid: true
    signal toast(string kind, string msg)
    property var m: library ? backend.library_model : backend.history_model
    function reload() { if (library) backend.loadLibrary(search.text, kindBox.currentIndex === 0 ? "" : (kindBox.currentIndex === 1 ? "video" : "audio"), ["date", "title", "size"][sortBox.currentIndex])
                        else backend.loadHistory(search.text, kindBox.currentIndex === 0 ? "" : (kindBox.currentIndex === 1 ? "video" : "audio"), ["date", "title", "size"][sortBox.currentIndex]) }
    onVisibleChanged: if (visible) reload()
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 24; spacing: 12
        RowLayout {
            PageHeader { title: pg.library ? "Media Library" : "Download History"; subtitle: pg.library ? "Everything you downloaded with this app" : "Every completed download"; Layout.fillWidth: true }
            Btn { text: pg.grid ? "List view" : "Grid view"; visible: pg.library; onClicked: pg.grid = !pg.grid }
            Btn { text: "Export CSV"; visible: !pg.library; onClicked: exp.open() }
            Btn { text: "Clear history"; visible: !pg.library; danger: true; onClicked: clr.open() }
        }
        RowLayout {
            Field { id: search; Layout.fillWidth: true; placeholderText: "Search"; onTextChanged: pg.reload(); Accessible.name: "Search" }
            ComboBox { id: kindBox; model: ["All", "Video", "Audio"]; onActivated: pg.reload() }
            ComboBox { id: sortBox; model: ["Newest", "Title", "Size"]; onActivated: pg.reload() }
        }
        GridView {
            id: gv
            visible: pg.library && pg.grid
            Layout.fillWidth: true; Layout.fillHeight: true
            cellWidth: 220; cellHeight: 190; clip: true; model: visible ? pg.m : null
            ScrollBar.vertical: ScrollBar {}
            delegate: Rectangle {
                width: 208; height: 178; radius: 12; color: Theme.card; border.color: Theme.border
                Column {
                    anchors.fill: parent; anchors.margins: 8; spacing: 4
                    Rectangle { width: parent.width; height: 100; radius: 8; color: Theme.cardAlt; clip: true
                        Image { anchors.fill: parent; source: thumbnail; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 320; cache: true }
                        Chip { text: format; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 4 } }
                    Text { text: title; color: Theme.text; width: parent.width; elide: Text.ElideRight; font.family: Theme.font }
                    Text { text: exists ? Theme.fmtBytes(size) : "File moved or deleted"; color: exists ? Theme.muted : Theme.warning; font.pixelSize: 11 }
                }
                MouseArea { anchors.fill: parent; onDoubleClicked: backend.openPath(path); onClicked: menu.popup(); acceptedButtons: Qt.LeftButton | Qt.RightButton }
                Menu { id: menu
                    MenuItem { text: "Open"; onTriggered: backend.openPath(path) }
                    MenuItem { text: "Open containing folder"; onTriggered: backend.openFolder(path) }
                    MenuItem { text: "Copy file path"; onTriggered: backend.copyText(path) }
                    MenuItem { text: "Copy original URL"; onTriggered: backend.copyText(url) }
                    MenuItem { text: "Re-download"; onTriggered: { backend.redownload(url); pg.toast("info", "Open New Download to continue") } }
                    MenuItem { text: "Delete file..."; onTriggered: { delDlg.hid = id; delDlg.open() } }
                }
            }
        }
        ListView {
            id: lv
            visible: !(pg.library && pg.grid)
            Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 6; model: visible ? pg.m : null
            ScrollBar.vertical: ScrollBar {}
            delegate: Rectangle {
                width: lv.width; height: 56; radius: 10; color: Theme.card; border.color: Theme.border
                RowLayout {
                    anchors.fill: parent; anchors.margins: 10; spacing: 10
                    Text { text: title; color: Theme.text; Layout.fillWidth: true; elide: Text.ElideRight; font.family: Theme.font }
                    Text { text: channel; color: Theme.muted; Layout.preferredWidth: 140; elide: Text.ElideRight }
                    Chip { text: format + " " + quality }
                    Text { text: exists ? Theme.fmtBytes(size) : "missing"; color: exists ? Theme.muted : Theme.warning; Layout.preferredWidth: 80 }
                    Text { text: date; color: Theme.muted; font.pixelSize: 11 }
                    Btn { text: "\uD83D\uDCC4"; tip: "Open"; onClicked: backend.openPath(path); implicitWidth: 36 }
                    Btn { text: "\uD83D\uDCC1"; tip: "Open containing folder"; onClicked: backend.openFolder(path); implicitWidth: 36 }
                    Btn { text: "\uD83D\uDCCB"; tip: "Copy path"; onClicked: backend.copyText(path); implicitWidth: 36 }
                    Btn { text: "\uD83D\uDD17"; tip: "Copy URL"; onClicked: backend.copyText(url); implicitWidth: 36 }
                    Btn { text: "\uD83D\uDDD1"; tip: "Remove from history / delete file"; danger: true; onClicked: { delDlg.hid = id; delDlg.open() } implicitWidth: 36 }
                }
            }
        }
        Empty { visible: (pg.library && pg.grid ? gv.count : lv.count) === 0; Layout.fillWidth: true; title: "Nothing here yet"; hint: "Completed downloads will show up here"; glyph: "\u25A6" }
    }
    Dialog {
        id: delDlg
        property int hid: -1
        modal: true; anchors.centerIn: Overlay.overlay; width: 420; title: "Remove this item?"
        background: Rectangle { color: Theme.card; radius: 14; border.color: Theme.border }
        header: Text { text: delDlg.title; color: Theme.text; font.bold: true; font.pixelSize: 17; padding: 16 }
        contentItem: Column {
            spacing: 10; padding: 6
            Text { text: "You can remove only the record, or also delete the file from your disk. Deleting a file cannot be undone."; color: Theme.muted; width: 380; wrapMode: Text.WordWrap }
            Btn { text: "Remove record only"; width: 380; onClicked: { backend.deleteHistoryItem(delDlg.hid, false); delDlg.close(); pg.reload() } }
            Btn { text: "Delete the file too"; width: 380; danger: true; onClicked: { backend.deleteHistoryItem(delDlg.hid, true); delDlg.close(); pg.reload() } }
            Btn { text: "Cancel"; width: 380; onClicked: delDlg.close() }
        }
    }
    Dialog {
        id: clr
        modal: true; anchors.centerIn: Overlay.overlay; width: 420; title: "Clear history?"
        background: Rectangle { color: Theme.card; radius: 14; border.color: Theme.border }
        header: Text { text: clr.title; color: Theme.text; font.bold: true; font.pixelSize: 17; padding: 16 }
        contentItem: Column {
            spacing: 10; padding: 6
            Text { text: "This clears the list only. Your downloaded files stay on disk."; color: Theme.muted; width: 380; wrapMode: Text.WordWrap }
            Btn { text: "Clear history"; width: 380; danger: true; onClicked: { backend.clearHistory(); clr.close() } }
            Btn { text: "Cancel"; width: 380; onClicked: clr.close() }
        }
    }
    FileDialogShim { id: exp; save: true; saveName: "download-history.csv"; filters: ["CSV (*.csv)"]; onPicked: function (p) { var e = backend.exportHistory(p); pg.toast(e ? "error" : "success", e || "History exported") } }
}
