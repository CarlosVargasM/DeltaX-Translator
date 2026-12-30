import QtQuick
import QtQuick.Controls.Basic
AbstractButton {
    id: b
    property string icono
    property bool principal: false
    property bool peligro: false
    implicitHeight: 44
    implicitWidth: fila.implicitWidth + 32
    Accessible.name: text
    hoverEnabled: true
    opacity: enabled ? 1 : 0.45
    scale: pressed ? 0.97 : 1
    Behavior on scale { NumberAnimation { duration: Tema.rapido; easing.type: Easing.OutCubic } }
    background: Rectangle {
        radius: Tema.radioMedio
        color: b.principal ? (b.hovered ? Tema.verdeFuerte : Tema.verde) : b.hovered ? Tema.salvia : Tema.blanco
        border.width: b.visualFocus ? 2 : b.principal ? 0 : 1
        border.color: b.visualFocus ? Tema.tinta : Tema.borde
        Behavior on color { ColorAnimation { duration: Tema.rapido } }
    }
    contentItem: Item {
        Row {
            id: fila
            anchors.centerIn: parent
            spacing: 8
            Icono { visible: b.icono.length > 0; nombre: b.icono; lado: 18; anchors.verticalCenter: parent.verticalCenter
                    tono: b.principal ? Tema.blanco : b.peligro ? Tema.critico : Tema.tinta }
            Texto { text: b.text; lineHeight: 1; font.weight: Font.Bold; wrapMode: Text.NoWrap; anchors.verticalCenter: parent.verticalCenter
                    color: b.principal ? Tema.blanco : b.peligro ? Tema.critico : Tema.tinta }
        }
    }
}
