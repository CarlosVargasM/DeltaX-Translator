import QtQuick
import QtQuick.Controls.Basic
TextField {
    font.family: Tema.cuerpo
    font.pixelSize: Tema.t2
    color: Tema.tinta
    placeholderTextColor: Tema.gris
    selectByMouse: true
    leftPadding: 14; rightPadding: 14
    implicitHeight: 44
    Accessible.name: placeholderText
    background: Rectangle {
        radius: Tema.radioMedio
        color: Tema.blanco
        border.width: parent.activeFocus ? 2 : 1
        border.color: parent.activeFocus ? Tema.verde : Tema.borde
    }
}
