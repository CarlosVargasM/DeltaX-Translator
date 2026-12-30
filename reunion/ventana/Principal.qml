import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Window
import "."

Window {
    id: w
    title: "DeltaX Translator"
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint | (puente.siempreVisible ? Qt.WindowStaysOnTopHint : 0)
    readonly property int aire: 8               // sitio para la sombra
    readonly property bool burbuja: puente.modo === "burbuja"
    readonly property bool enMarcha: puente.fase === "activa"

    Binding { target: Tema; property: "ritmo"; value: puente.compas }
    Binding { target: Tema; property: "opacidad"; value: puente.opacidad }
    onClosing: (e) => { e.accepted = false; puente.pedirSalir() }

    // Sombra suave en capas: funciona igual con o sin tarjeta gráfica
    Repeater {
        model: 4
        Rectangle {
            required property int index
            anchors.fill: panel
            anchors.margins: -(index + 1) * 2
            radius: panel.radius + (index + 1) * 2
            color: Qt.rgba(0.004, 0.106, 0.09, 0.035)
        }
    }

    Rectangle {
        id: panel
        anchors.fill: parent
        anchors.margins: w.aire
        radius: w.burbuja ? height / 2 : Tema.radio
        color: Qt.rgba(Tema.marfil.r, Tema.marfil.g, Tema.marfil.b, w.burbuja ? 1 : puente.opacidad)
        border.width: 1
        border.color: puente.hablando ? Tema.verde : Tema.borde
        Behavior on border.color { ColorAnimation { duration: Tema.medio } }
        clip: true

        // Mover: arrastrar cualquier zona libre
        MouseArea {
            anchors.fill: parent
            property bool movio: false
            cursorShape: pressed && movio ? Qt.ClosedHandCursor : Qt.ArrowCursor
            onPressed: { movio = false; puente.tomar() }
            onPositionChanged: if (pressed && puente.mover()) movio = true
            onReleased: { if (movio) puente.soltar(); else if (w.burbuja) puente.expandir() }
        }

        // ---- Burbuja ----
        Item {
            anchors.fill: parent
            visible: opacity > 0
            opacity: w.burbuja ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: Tema.rapido } }
            Onda { anchors.centerIn: parent; visible: w.enMarcha; nivel: puente.nivel; barras: 5; alto: 24 }
            Icono { anchors.centerIn: parent; visible: !w.enMarcha; nombre: "captions"; lado: 24; tono: Tema.verde }
            Accessible.role: Accessible.Button
            Accessible.name: "Abrir DeltaX Translator"
        }

        // ---- Panel ----
        Item {
            anchors.fill: parent
            visible: opacity > 0
            opacity: w.burbuja ? 0 : 1
            Behavior on opacity { NumberAnimation { duration: Tema.medio } }

            Item {
                id: cabecera
                height: 52
                anchors { left: parent.left; right: parent.right; top: parent.top }
                Row {
                    anchors { left: parent.left; leftMargin: Tema.e4; verticalCenter: parent.verticalCenter }
                    spacing: Tema.e2
                    Onda { visible: w.enMarcha && !puente.pausada; nivel: puente.nivel; barras: 4; alto: 16; anchors.verticalCenter: parent.verticalCenter }
                    Rectangle { visible: !w.enMarcha || puente.pausada; width: 8; height: 8; radius: 4; anchors.verticalCenter: parent.verticalCenter
                                color: puente.tono === "mal" ? Tema.critico : puente.tono === "aviso" ? Tema.ocre : Tema.borde }
                    Texto { text: puente.estado; lineHeight: 1; font.pixelSize: Tema.t1; font.weight: Font.DemiBold; wrapMode: Text.NoWrap
                            width: Math.min(implicitWidth, cabecera.width - 236); elide: Text.ElideRight
                            color: puente.tono === "mal" ? Tema.critico : puente.tono === "aviso" ? Tema.ocreTexto : Tema.tinta
                            anchors.verticalCenter: parent.verticalCenter; Accessible.role: Accessible.StaticText }
                }
                Row {
                    anchors { right: parent.right; rightMargin: Tema.e2; verticalCenter: parent.verticalCenter }
                    spacing: 2
                    BotonIcono { icono: "captions"; ayuda: "Traducción"; marcado: puente.modo === "traduccion" && !puente.opciones; onClicked: puente.cambiarModo("traduccion") }
                    BotonIcono { icono: "messages-square"; ayuda: "Conversación"; marcado: puente.modo === "conversacion" && !puente.opciones; onClicked: puente.cambiarModo("conversacion") }
                    BotonIcono {
                        icono: "sparkles"; ayuda: "Experto"; tono: Tema.ocreTexto; fondoMarcado: Tema.arena
                        marcado: puente.modo === "experto" && !puente.opciones; onClicked: puente.cambiarModo("experto")
                        Rectangle {
                            visible: puente.nuevas > 0; x: 22; y: 2; width: 16; height: 16; radius: 8; color: Tema.ocreTexto
                            Text { anchors.centerIn: parent; text: puente.nuevas; color: Tema.blanco; font.family: Tema.cuerpo; font.pixelSize: 11; font.weight: Font.Bold }
                        }
                    }
                    BotonIcono { icono: "settings-2"; ayuda: "Opciones"; marcado: puente.opciones; onClicked: puente.abrirOpciones(!puente.opciones) }
                    BotonIcono { icono: "minus"; ayuda: "Reducir a burbuja"; onClicked: puente.cambiarModo("burbuja") }
                }
            }

            Loader {
                id: vista
                anchors { left: parent.left; right: parent.right; top: cabecera.bottom; bottom: parent.bottom }
                source: puente.opciones ? "Opciones.qml" : puente.fase === "guardar" ? "Guardar.qml"
                      : puente.modo === "experto" ? "Experto.qml" : puente.modo === "conversacion" ? "Conversacion.qml"
                      : puente.modo === "traduccion" ? "Traduccion.qml" : vista.source
                onLoaded: aparece.restart()
                ParallelAnimation {
                    id: aparece
                    NumberAnimation { target: vista.item; property: "opacity"; from: 0; to: 1; duration: Tema.medio; easing.type: Easing.OutCubic }
                    NumberAnimation { target: vista.item; property: "y"; from: 8; to: 0; duration: Tema.medio; easing.type: Easing.OutCubic }
                }
            }

            // Cambiar tamaño
            MouseArea {
                anchors { right: parent.right; bottom: parent.bottom }
                width: 18; height: 18; cursorShape: Qt.SizeFDiagCursor
                onPressed: puente.tomar()
                onPositionChanged: if (pressed) puente.estirar()
                onReleased: puente.soltarTamano()
                Repeater { model: 2; Rectangle { required property int index; width: 5 + index * 5; height: 1.5; radius: 1; rotation: -45; color: Tema.borde; x: 6 - index * 2.5; y: 11 - index * 3 } }
            }
        }
    }
}
