import QtQuick
import QtQuick.Controls.Basic
import "."
Item {
    id: e
    readonly property var t: puente.tarjeta
    readonly property bool hay: t.original !== undefined
    property bool editando: false
    property bool confirmar: false
    onTChanged: { editando = false; confirmar = false }

    Item {
        visible: !e.hay
        anchors.fill: parent; anchors.margins: Tema.e4
        Column {
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; verticalCenterOffset: -24 }
            spacing: Tema.e3
            Rectangle { width: 48; height: 48; radius: 24; color: Tema.arena; anchors.horizontalCenter: parent.horizontalCenter
                Icono { anchors.centerIn: parent; nombre: "sparkles"; lado: 22; tono: Tema.ocreTexto } }
            Texto { width: parent.width; horizontalAlignment: Text.AlignHCenter; color: Tema.gris; text: puente.invitacionExperto }
        }
    }

    Flickable {
        id: zona
        visible: e.hay
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: acciones.top; leftMargin: Tema.e4; rightMargin: Tema.e4 }
        contentHeight: col.implicitHeight + Tema.e3; clip: true
        ScrollBar.vertical: ScrollBar { width: 6 }
        Column {
            id: col
            width: parent.width - 6; spacing: Tema.e3
            Item {
                width: parent.width; height: 28
                Row {
                    spacing: 6; anchors.verticalCenter: parent.verticalCenter
                    Icono { nombre: "sparkles"; lado: 16; tono: Tema.ocreTexto; anchors.verticalCenter: parent.verticalCenter }
                    Texto { lineHeight: 1; text: e.t.to_user === false ? "Pregunta para otra persona" : "Te preguntan"; font.pixelSize: Tema.t1; font.weight: Font.Bold; color: Tema.ocreTexto; wrapMode: Text.NoWrap }
                }
                Row {
                    visible: puente.tarjetas > 1
                    anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                    BotonIcono { lado: 28; ladoIcono: 16; icono: "chevron-left"; ayuda: "Pregunta anterior"; enabled: puente.posicion > 1; onClicked: puente.irTarjeta(-1) }
                    Texto { lineHeight: 1; text: puente.posicion + " de " + puente.tarjetas; font.pixelSize: Tema.t1; color: Tema.gris; anchors.verticalCenter: parent.verticalCenter }
                    BotonIcono { lado: 28; ladoIcono: 16; icono: "chevron-right"; ayuda: "Pregunta siguiente"; enabled: puente.posicion < puente.tarjetas; onClicked: puente.irTarjeta(1) }
                }
            }
            Column {
                width: parent.width; spacing: 2
                Texto { width: parent.width; text: e.t.question || ""; font.weight: Font.Bold }
                Texto { width: parent.width; visible: text.length > 0 && text !== e.t.question; text: e.t.original || ""; font.pixelSize: Tema.t1; color: Tema.gris }
            }
            Rectangle {
                width: parent.width; radius: Tema.radioMedio; color: Tema.respuesta
                height: resp.implicitHeight + 28
                opacity: puente.pensando ? 0.5 : 1
                Behavior on opacity { NumberAnimation { duration: Tema.rapido } }
                Behavior on height { NumberAnimation { duration: Tema.medio; easing.type: Easing.OutCubic } }
                Column {
                    id: resp
                    x: 14; y: 14; width: parent.width - 28; spacing: Tema.e2
                    Texto { width: parent.width; text: e.t.en || ""; font.pixelSize: Tema.t3; font.weight: Font.DemiBold }
                    Texto { visible: !e.editando; width: parent.width; text: e.t.es || ""; color: Tema.gris }
                    TextArea {
                        id: editor
                        visible: e.editando; width: parent.width; wrapMode: TextArea.Wrap
                        font.family: Tema.cuerpo; font.pixelSize: Tema.t2; color: Tema.tinta
                        Accessible.name: "Editar la respuesta en español"
                        background: Rectangle { radius: 10; color: Tema.blanco; border.width: 2; border.color: Tema.verde }
                    }
                    Row {
                        visible: e.editando; spacing: Tema.e2
                        Boton { implicitHeight: 40; principal: true; text: "Pasar a inglés"; onClicked: { puente.editar(editor.text); e.editando = false } }
                        Boton { implicitHeight: 40; text: "Cancelar"; onClicked: e.editando = false }
                    }
                }
            }
            Row {
                visible: (e.t.missing || "").length > 0; width: parent.width; spacing: 6
                Icono { nombre: "circle-alert"; lado: 16; tono: Tema.ocreTexto; y: 1 }
                Texto { width: parent.width - 22; text: "Falta: " + (e.t.missing || ""); font.pixelSize: Tema.t1; color: Tema.ocreTexto }
            }
            Texto { width: parent.width; text: e.t.origen || ""; font.pixelSize: Tema.t1; color: Tema.gris }
        }
    }

    Column {
        id: acciones
        visible: e.hay
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: Tema.e4; topMargin: 0 }
        spacing: Tema.e2
        Row {
            visible: !e.confirmar
            spacing: 2
            BotonIcono { icono: "volume-2"; ayuda: "Oír la pronunciación, solo yo"; enabled: !puente.pensando; onClicked: puente.oirTarjeta(false) }
            BotonIcono { icono: "turtle"; ayuda: "Oírla despacio"; enabled: !puente.pensando; onClicked: puente.oirTarjeta(true) }
            BotonIcono { icono: puente.copiada ? "check" : "copy"; ayuda: puente.copiada ? "Copiada" : "Copiar en inglés"; tono: puente.copiada ? Tema.verde : Tema.tinta; onClicked: puente.copiarTarjeta() }
            BotonIcono { icono: "pencil"; ayuda: "Editar en español"; marcado: e.editando; enabled: !puente.pensando; onClicked: { editor.text = e.t.es; e.editando = !e.editando } }
            BotonIcono { icono: "scissors"; ayuda: "Más corta"; enabled: !puente.pensando; onClicked: puente.rehacer("corta") }
            BotonIcono { icono: "list-plus"; ayuda: "Más completa"; enabled: !puente.pensando; onClicked: puente.rehacer("amplia") }
            BotonIcono { icono: "wand-sparkles"; ayuda: "Cambiar estilo"; marcado: estilos.visible; enabled: !puente.pensando; onClicked: estilos.visible = !estilos.visible }
        }
        Flow {
            id: estilos
            visible: false; width: parent.width; spacing: 6
            Repeater {
                model: ["Breve", "Profesional", "Técnica", "Comercial", "Diplomática"]
                AbstractButton {
                    id: chip
                    required property string modelData
                    text: modelData; height: 32; width: rot.implicitWidth + 24; hoverEnabled: true
                    Accessible.name: "Estilo " + text
                    background: Rectangle { radius: 16; border.width: chip.visualFocus ? 2 : 1; border.color: Tema.borde; color: puente.estilo === chip.text ? Tema.arena : chip.hovered ? Tema.salvia : Tema.blanco }
                    contentItem: Texto { id: rot; lineHeight: 1; text: chip.text; font.pixelSize: Tema.t1; font.weight: puente.estilo === chip.text ? Font.Bold : Font.Normal; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; wrapMode: Text.NoWrap }
                    onClicked: { estilos.visible = false; puente.cambiarEstilo(text) }
                }
            }
        }
        Boton {
            visible: !e.confirmar; width: parent.width
            principal: true; icono: "volume-2"
            text: puente.enviandoVoz ? "Preparando la voz" : puente.puedeHablar ? "Decirla en la reunión" : "Léela en voz alta"
            enabled: puente.puedeHablar && !puente.enviandoVoz && !puente.pensando
            onClicked: e.confirmar = true
        }
        Column {
            visible: e.confirmar; width: parent.width; spacing: Tema.e2
            Texto { width: parent.width; text: "Todos la oirán en inglés, con voz sintética."; font.pixelSize: Tema.t1; color: Tema.gris }
            Row {
                spacing: Tema.e2
                Boton { principal: true; text: "Sí, decirla"; onClicked: { e.confirmar = false; puente.decirTarjeta() } }
                Boton { text: "Cancelar"; onClicked: e.confirmar = false }
            }
        }
    }
}
