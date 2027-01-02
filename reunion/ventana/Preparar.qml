import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import QtQuick.Window
import "."
Window {
    id: p
    title: "DeltaX Translator · Preparación"
    width: 760; height: Math.min(720, Screen.desktopAvailableHeight - 60); minimumWidth: 620; minimumHeight: 480
    color: Tema.marfil
    component Paso: Row {
        property string numero
        property string titulo
        property bool listo
        spacing: Tema.e3
        Rectangle {
            width: 28; height: 28; radius: 14; color: listo ? Tema.verde : Tema.arena
            Behavior on color { ColorAnimation { duration: Tema.medio } }
            Icono { anchors.centerIn: parent; visible: parent.parent.listo; nombre: "check"; lado: 16; tono: Tema.blanco }
            Text { anchors.centerIn: parent; visible: !parent.parent.listo; text: parent.parent.numero; font.family: Tema.cuerpo; font.pixelSize: Tema.t1; font.weight: Font.Bold; color: Tema.ocreTexto }
        }
        Texto { text: titulo; lineHeight: 1; font.family: Tema.titulo; font.pixelSize: Tema.t3; font.weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter }
    }
    FileDialog { id: archivos; title: "Documentos para Experto"; fileMode: FileDialog.OpenFiles; nameFilters: ["Documentos (*.pdf *.docx *.xlsx *.pptx *.txt *.csv *.md)"]; onAccepted: puente.agregarDocumentos(selectedFiles) }
    Flickable {
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: pie.top }
        contentHeight: col.implicitHeight + 48; clip: true
        ScrollBar.vertical: ScrollBar { width: 8 }
        Column {
            id: col
            x: 40; y: 32; width: parent.width - 80; spacing: Tema.e4
            Image { source: "../logo.png"; height: 56; fillMode: Image.PreserveAspectFit; mipmap: true }
            Texto { width: parent.width; text: "Prepara tu próxima reunión"; font.family: Tema.titulo; font.pixelSize: Tema.t4; font.weight: Font.Bold; lineHeight: 1.1 }
            Item { width: 1; height: 4 }

            Paso { numero: "1"; titulo: "Traductor"; listo: puente.hayClave }
            Row {
                spacing: Tema.e2
                Texto { text: "Principal"; width: 96; anchors.verticalCenter: parent.verticalCenter }
                Repeater {
                    model: ["Google", "OpenAI"]
                    Boton { required property string modelData; text: modelData; icono: puente.motor === modelData ? "check" : ""; onClicked: puente.motor = modelData }
                }
            }
            Row {
                spacing: Tema.e2
                Texto { text: "Secundario"; width: 96; anchors.verticalCenter: parent.verticalCenter }
                Boton { text: "Ninguno"; icono: puente.secundario === "" ? "check" : ""; onClicked: puente.elegirSecundario("") }
                Boton { property string otro: puente.motor === "Google" ? "OpenAI" : "Google"; text: otro; icono: puente.secundario === otro ? "check" : ""; onClicked: puente.elegirSecundario(otro) }
            }
            Interruptor { width: parent.width; text: "Cambiar automáticamente al secundario"; detalle: "Si el principal se queda sin cuota, sin conexión o no está disponible. Puede consumir saldo de la otra cuenta"; checked: puente.automatico && puente.secundario !== ""; enabled: puente.secundario !== ""; onToggled: puente.autorizarCambio(checked) }
            Repeater {
                model: ["Google", "OpenAI"]
                Column {
                    required property string modelData
                    required property int index
                    readonly property var dato: puente.proveedores[index]
                    width: col.width; spacing: Tema.e2
                    Texto { text: modelData + " · " + dato.estado; font.weight: Font.DemiBold; color: dato.mal ? Tema.critico : Tema.tinta }
                    Row {
                        spacing: Tema.e2; width: parent.width
                        Campo { id: k; width: parent.width - 116; echoMode: TextInput.Password
                                placeholderText: dato.clave ? "Clave de " + modelData + " guardada. Pega otra para cambiarla" : "Pega tu clave de " + modelData; onAccepted: g.clicked() }
                        Boton { id: g; width: 108; text: "Guardar"; enabled: k.text.trim().length > 0 && !puente.comprobando; onClicked: { puente.guardarClave(modelData, k.text); k.text = "" } }
                    }
                    Row {
                        spacing: Tema.e2; visible: dato.clave
                        Boton { text: "Comprobar"; enabled: !puente.comprobando; onClicked: puente.comprobarClave(modelData) }
                        Boton { text: "Eliminar"; icono: "trash-2"; peligro: true; enabled: !puente.comprobando; onClicked: puente.borrarClave(modelData) }
                    }
                }
            }
            Texto { width: parent.width; visible: text.length > 0; text: puente.avisoClave; font.weight: Font.DemiBold }
            Texto { width: parent.width; font.pixelSize: Tema.t1; color: Tema.gris; text: "Basta con una clave. Se guardan solo en este computador, en el Administrador de credenciales de Windows." }

            Item { width: 1; height: 4 }
            Paso { numero: "2"; titulo: "Sonido"; listo: puente.sonidoListo }
            Texto { width: parent.width; text: puente.guiaSonido }
            Grid {
                columns: 2; spacing: Tema.e3; width: parent.width
                Column { width: (parent.width - Tema.e3) / 2; spacing: 4
                    Texto { text: "Tu micrófono"; font.pixelSize: Tema.t1; color: Tema.gris }
                    Selector { width: parent.width; model: puente.microfonos; currentIndex: puente.microfono; onActivated: (i) => puente.microfono = i; Accessible.name: "Tu micrófono" } }
                Column { width: (parent.width - Tema.e3) / 2; spacing: 4
                    Texto { text: "Tus audífonos"; font.pixelSize: Tema.t1; color: Tema.gris }
                    Selector { width: parent.width; model: puente.salidas; currentIndex: puente.salida; onActivated: (i) => puente.salida = i; Accessible.name: "Tus audífonos" } }
            }
            Row {
                spacing: Tema.e2
                Boton { text: "Probar sonido"; icono: "volume-2"; enabled: puente.fase === "lista" && !puente.probando; onClicked: puente.probarSonido() }
                Boton { text: "Buscar equipos"; enabled: puente.fase === "lista" && !puente.probando; onClicked: puente.buscarEquipos() }
                Texto { text: puente.resultadoPrueba; width: 280; anchors.verticalCenter: parent.verticalCenter; color: puente.pruebaMal ? Tema.critico : Tema.verde; font.weight: Font.DemiBold }
            }

            Item { width: 1; height: 4 }
            Paso { numero: "3"; titulo: "Experto"; listo: puente.expertoListo && puente.objetivo.trim().length > 0 }
            Campo { width: parent.width; text: puente.objetivo; placeholderText: "¿De qué trata la reunión?"; onEditingFinished: puente.objetivo = text }
            Row {
                spacing: Tema.e2
                Boton { text: puente.leyendo ? "Leyendo" : "Agregar documentos"; icono: "file-text"; enabled: puente.expertoListo && !puente.leyendo; onClicked: archivos.open() }
                Texto { width: 420; text: puente.documentos; color: Tema.gris; anchors.verticalCenter: parent.verticalCenter }
            }
            Rectangle {
                width: parent.width; height: aviso.implicitHeight + 24; radius: Tema.radioMedio; color: Tema.arena
                Texto { id: aviso; x: 14; y: 12; width: parent.width - 28; font.pixelSize: Tema.t1; color: Tema.ocreTexto
                        text: "Avisa a los participantes: Google u OpenAI procesan la voz de la reunión y, si usas Experto, partes de tus documentos. No se guarda nada sin tu permiso." }
            }
        }
    }
    Rectangle {
        id: pie
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 76; color: Tema.crema
        Rectangle { width: parent.width; height: 1; color: Tema.borde }
        Texto { x: 40; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 300; text: puente.resumenListo; color: Tema.gris; wrapMode: Text.Wrap }
        Boton { anchors { right: parent.right; rightMargin: 40; verticalCenter: parent.verticalCenter } principal: true; text: "Abrir ventana flotante"; onClicked: { p.hide(); puente.listo() } }
    }
}
