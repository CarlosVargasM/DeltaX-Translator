import QtQuick
import QtQuick.Controls.Basic
ComboBox {
    id: c
    font.family: Tema.cuerpo; font.pixelSize: Tema.t2
    implicitHeight: 44
    contentItem: Texto { lineHeight: 1; leftPadding: 14; rightPadding: 34; text: c.displayText; elide: Text.ElideRight; wrapMode: Text.NoWrap; verticalAlignment: Text.AlignVCenter }
    indicator: Icono { nombre: "chevron-down"; lado: 18; x: c.width - 30; anchors.verticalCenter: parent.verticalCenter; tono: Tema.gris }
    background: Rectangle { radius: Tema.radioMedio; color: c.enabled ? Tema.blanco : Tema.arena; border.width: c.visualFocus ? 2 : 1; border.color: c.visualFocus ? Tema.verde : Tema.borde }
    delegate: ItemDelegate {
        id: d
        required property var modelData
        required property int index
        width: c.width - 8; height: 40; highlighted: c.highlightedIndex === index
        contentItem: Texto { lineHeight: 1; text: d.modelData; elide: Text.ElideRight; wrapMode: Text.NoWrap; verticalAlignment: Text.AlignVCenter }
        background: Rectangle { radius: 10; color: d.highlighted ? Tema.salvia : "transparent" }
    }
    popup: Popup {
        y: c.height + 4; width: c.width; padding: 4
        implicitHeight: Math.min(contentItem.implicitHeight + 8, 260)
        contentItem: ListView { clip: true; implicitHeight: contentHeight; model: c.popup.visible ? c.delegateModel : null; currentIndex: c.highlightedIndex }
        background: Rectangle { radius: Tema.radioMedio; color: Tema.blanco; border.width: 1; border.color: Tema.borde }
    }
}
