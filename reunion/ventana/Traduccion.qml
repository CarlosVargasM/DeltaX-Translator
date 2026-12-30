import QtQuick
import "."
Item {
    readonly property bool vacia: puente.frase.length === 0
    Texto {
        id: previa
        anchors { left: parent.left; right: hablar.left; top: parent.top; leftMargin: Tema.e4; rightMargin: Tema.e3 }
        text: puente.anterior; color: Tema.gris; font.pixelSize: Tema.t2
        maximumLineCount: 1; elide: Text.ElideLeft; wrapMode: Text.NoWrap
        readonly property bool cabe: text.length > 0 && parent.height > 96
        opacity: cabe ? 1 : 0
    }
    Texto {
        id: actual
        anchors { left: previa.left; right: previa.right; top: parent.top; bottom: parent.bottom; topMargin: previa.cabe ? 26 : 0; bottomMargin: Tema.e3 }
        clip: true
        text: parent.vacia ? puente.invitacion : puente.frase
        color: parent.vacia ? Tema.gris : Tema.tinta
        font.pixelSize: parent.vacia ? Tema.t2 : Tema.t3; font.weight: parent.vacia ? Font.Normal : Font.DemiBold
        verticalAlignment: lineCount * font.pixelSize * 1.4 > height ? Text.AlignBottom : Text.AlignTop
        Accessible.role: Accessible.StaticText
    }
    BotonHablar { id: hablar; anchors { right: parent.right; rightMargin: Tema.e4; bottom: parent.bottom; bottomMargin: Tema.e4 } }
}
