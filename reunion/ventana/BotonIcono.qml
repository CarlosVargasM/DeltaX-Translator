import QtQuick
import QtQuick.Controls.Basic
AbstractButton {
    id: b
    property string icono
    property string ayuda
    property bool marcado: false
    property bool principal: false
    property color tono: Tema.tinta
    property color fondoMarcado: Tema.salvia
    property int lado: 36
    property int ladoIcono: 18
    implicitWidth: lado; implicitHeight: lado
    Accessible.name: ayuda
    hoverEnabled: true
    opacity: enabled ? 1 : 0.4
    scale: pressed ? 0.94 : 1
    Behavior on scale { NumberAnimation { duration: Tema.rapido; easing.type: Easing.OutCubic } }
    background: Rectangle {
        radius: height / 2
        color: b.principal ? (b.hovered ? Tema.verdeFuerte : Tema.verde)
             : b.marcado ? b.fondoMarcado : b.hovered ? Qt.rgba(0.004, 0.106, 0.09, 0.07) : "transparent"
        border.width: b.visualFocus ? 2 : 0
        border.color: Tema.verde
        Behavior on color { ColorAnimation { duration: Tema.rapido } }
    }
    contentItem: Item {
        Icono { anchors.centerIn: parent; nombre: b.icono; lado: b.ladoIcono; tono: b.principal ? Tema.blanco : b.tono }
    }
    ToolTip.visible: hovered && ayuda.length > 0
    ToolTip.delay: 500
    ToolTip.text: ayuda
}
