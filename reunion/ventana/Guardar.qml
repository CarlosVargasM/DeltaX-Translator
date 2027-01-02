import QtQuick
import "."
Item {
    Column {
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: Tema.e4; topMargin: Tema.e2 }
        spacing: Tema.e4
        Texto { width: parent.width; text: "¿Guardar el acta?"; font.family: Tema.titulo; font.pixelSize: Tema.t3; font.weight: Font.Bold }
        Texto { width: parent.width; color: Tema.gris; text: "Un Word en Documentos con el resumen, los acuerdos y la conversación. Si no la guardas, se borra." }
        Row {
            spacing: Tema.e2
            Boton { principal: true; icono: "file-text"; text: puente.guardando ? "Preparando" : "Guardar"; enabled: !puente.guardando; onClicked: puente.guardarActa(true) }
            Boton { text: "No guardar"; enabled: !puente.guardando; onClicked: puente.guardarActa(false) }
        }
    }
}
