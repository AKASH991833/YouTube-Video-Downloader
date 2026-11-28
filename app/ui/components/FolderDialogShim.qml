import QtQuick
import QtQuick.Dialogs

Item {
    signal picked(string path)
    function open() { dlg.open() }
    FolderDialog { id: dlg; title: "Choose download folder"; onAccepted: picked(selectedFolder.toString().replace(/^file:\/\/\//, process_win() ? "" : "/").replace(/^file:\/\//, "")) }
    function process_win() { return Qt.platform.os === "windows" }
}
