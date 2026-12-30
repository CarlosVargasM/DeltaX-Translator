import QtQuick
import QtQuick.Controls.Basic
import "."
Item {
    id: c
    ListView {
        id: lista
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: pie.top; leftMargin: Tema.e4; rightMargin: Tema.e4; bottomMargin: Tema.e2 }
        clip: true; spacing: Tema.e3; model: lineas
        property bool abajo: true
        onMovementEnded: abajo = atYEnd
        onContentHeightChanged: if (abajo) positionViewAtEnd()
        onHeightChanged: if (abajo) positionViewAtEnd()
        add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Tema.medio } }
        ScrollBar.vertical: ScrollBar { width: 6 }
        delegate: Column {
            required property string quien
            required property string hora
            required property string texto
            required property string original
            required property bool mio
            width: ListView.view.width - 8
            spacing: 2
            Row {
                spacing: Tema.e2
                Texto { text: quien; font.pixelSize: Tema.t1; font.weight: Font.Bold; color: mio ? Tema.verde : Tema.tinta }
                Texto { text: hora; font.pixelSize: Tema.t1; color: Tema.gris }
            }
            Texto { width: parent.width; text: parent.texto; font.pixelSize: Tema.t2 }
            Texto { width: parent.width; visible: text.length > 0; text: parent.original; font.pixelSize: Tema.t1; color: Tema.gris }
        }
        Texto { visible: lista.count === 0; width: parent.width; text: puente.invitacion; color: Tema.gris }
    }
    Item {
        id: pie
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: Tema.e4 }
        height: revision.visible ? revision.height : 48
        Behavior on height { NumberAnimation { duration: Tema.medio; easing.type: Easing.OutCubic } }

        // Revisión: nada sale a la reunión hasta que lo autorizas
        Rectangle {
            id: revision
            visible: puente.porEnviar.length > 0 || puente.traduciendoTexto
            width: parent.width; height: contenido.implicitHeight + 24
            radius: Tema.radioMedio; color: Tema.blanco; border.width: 1; border.color: Tema.borde
            Column {
                id: contenido
                x: 12; y: 12; width: parent.width - 24; spacing: Tema.e2
                Texto { text: puente.traduciendoTexto ? "Traduciendo" : "Se dirá en " + puente.otroIdioma; font.pixelSize: Tema.t1; color: Tema.gris; font.weight: Font.DemiBold }
                Texto { width: parent.width; text: puente.porEnviar; font.pixelSize: Tema.t2; font.weight: Font.DemiBold; maximumLineCount: 5; elide: Text.ElideRight }
                Row {
                    spacing: Tema.e2; visible: puente.porEnviar.length > 0
                    Boton { principal: true; icono: "send"; text: puente.enviandoVoz ? "Preparando" : "Decir"; enabled: puente.puedeHablar && !puente.enviandoVoz; onClicked: puente.enviarRevision() }
                    BotonIcono { lado: 44; icono: "volume-2"; ayuda: "Oírlo solo yo"; onClicked: puente.oirRevision() }
                    BotonIcono { lado: 44; icono: "trash-2"; ayuda: "Descartar"; onClicked: puente.descartarRevision() }
                }
            }
        }
        Row {
            visible: !revision.visible
            anchors.fill: parent; spacing: Tema.e2
            Campo {
                visible: !puente.hablando; width: parent.width - 56; height: 48
                placeholderText: puente.expertoListo ? "Escribe en " + puente.miIdioma : "Escribir necesita la clave de OpenAI"
                enabled: puente.fase === "activa" && puente.expertoListo
                onAccepted: if (text.trim().length) { puente.escribir(text); text = "" }
            }
            Rectangle {
                visible: puente.hablando; width: parent.width - 56; height: 48; radius: Tema.radioMedio; color: Tema.salvia
                Row {
                    anchors.centerIn: parent; spacing: Tema.e3
                    Onda { nivel: puente.nivelYo; barras: 7; alto: 20; anchors.verticalCenter: parent.verticalCenter }
                    Texto { text: "Te escucho en " + puente.miIdioma; font.weight: Font.DemiBold; wrapMode: Text.NoWrap }
                }
            }
            BotonHablar { }
        }
    }
}
