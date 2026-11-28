import QtQuick
import QtQuick.Dialogs

Item {
    id: s
    property var filters: ["Text or CSV (*.txt *.csv)", "All files (*)"]
    property bool save: false
    property string saveName: ""
    signal picked(string path)
    function open() { save ? sdlg.open() : dlg.open() }
    function clean(u) { var t = u.toString(); return t.replace(/^file:\/\/\/(?=[A-Za-z]:)/, "").replace(/^file:\/\//, "") }
    FileDialog { id: dlg; nameFilters: s.filters; onAccepted: s.picked(s.clean(selectedFile)) }
    FileDialog { id: sdlg; fileMode: FileDialog.SaveFile; nameFilters: s.filters; currentFile: "file:///" + s.saveName; onAccepted: s.picked(s.clean(selectedFile)) }
}
