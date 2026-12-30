import QtQuick
import QtQuick.Controls.Basic
Switch {
    id: s
    property string detalle
    font.family: Tema.cuerpo; font.pixelSize: Tema.t2
    padding: 0
    opacity: enabled ? 1 : 0.5
    indicator: Rectangle {
        x: s.width - width; anchors.verticalCenter: parent.verticalCenter
        width: 42; height: 24; radius: 12
        color: s.checked ? Tema.verde : Tema.borde
        border.width: s.visualFocus ? 2 : 0; border.color: Tema.tinta
        Behavior on color { ColorAnimation { duration: Tema.rapido } }
        Rectangle {
            y: 3; width: 18; height: 18; radius: 9; color: Tema.blanco
            x: s.checked ? 21 : 3
            Behavior on x { NumberAnimation { duration: Tema.rapido; easing.type: Easing.OutCubic } }
        }
    }
    contentItem: Column {
        rightPadding: 56
        Texto { text: s.text; width: s.width - 56 }
        Texto { visible: s.detalle.length > 0; text: s.detalle; font.pixelSize: Tema.t1; color: Tema.gris; width: s.width - 56 }
    }
}
