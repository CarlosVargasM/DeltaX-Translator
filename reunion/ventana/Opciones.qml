import QtQuick
import QtQuick.Controls.Basic
import "."
Flickable {
    contentHeight: col.implicitHeight + 24; clip: true
    ScrollBar.vertical: ScrollBar { width: 6 }
    Column {
        id: col
        x: Tema.e4; width: parent.width - 2 * Tema.e4; spacing: Tema.e4
        Texto { width: parent.width; text: "Proveedor activo: " + puente.activo + " · " + puente.activoEstado; font.weight: Font.DemiBold; color: puente.activoMal ? Tema.ocreTexto : Tema.tinta }
        Row {
            spacing: Tema.e2; visible: puente.fase === "activa"
            Boton { text: puente.pausada ? "Seguir" : "Pausar"; icono: puente.pausada ? "play" : "pause"; onClicked: puente.pausar(!puente.pausada) }
            Boton { text: "Terminar"; icono: "square"; peligro: true; onClicked: puente.terminar() }
        }
        Row {
            spacing: Tema.e2; visible: puente.fase !== "activa"
            Boton { text: "Preparación"; icono: "headphones"; onClicked: puente.abrirPreparar() }
            Boton { text: puente.miIdioma + " y " + puente.otroIdioma; icono: "arrow-left-right"; onClicked: puente.intercambiar() }
        }
        Interruptor { width: parent.width; text: "Revisar antes de decir"; detalle: "Tu voz traducida espera tu permiso"; checked: puente.revisar; enabled: puente.fase !== "activa" || puente.puedeHablar; onToggled: puente.revisar = checked }
        Interruptor { width: parent.width; text: "Experto"; detalle: puente.expertoListo ? "Detecta preguntas y sugiere respuestas" : "Necesita una clave de Google u OpenAI"; checked: puente.expertoActivo && puente.expertoListo; enabled: puente.expertoListo; onToggled: puente.expertoActivo = checked }
        Interruptor { width: parent.width; text: "Interpretar para todos"; detalle: "Los demás también oyen la traducción. Gasta más saldo"; checked: puente.paraTodos; enabled: puente.puedeHablar; onToggled: puente.paraTodos = checked }
        Rectangle { width: parent.width; height: 1; color: Tema.borde }
        Interruptor { width: parent.width; text: "Siempre visible"; checked: puente.siempreVisible; onToggled: puente.siempreVisible = checked }
        Interruptor { width: parent.width; text: "Acoplar a los bordes"; checked: puente.acoplar; onToggled: puente.acoplar = checked }
        Column {
            width: parent.width; spacing: 2
            Texto { text: "Transparencia " + Math.round((1 - puente.opacidad) * 100) + " %" }
            Slider {
                id: s
                width: parent.width; from: 0; to: 0.3; stepSize: 0.05; value: 1 - puente.opacidad; onMoved: puente.opacidad = 1 - value
                Accessible.name: "Transparencia"
                background: Rectangle { y: s.height / 2 - 2; width: s.width; height: 4; radius: 2; color: Tema.salvia; Rectangle { width: s.visualPosition * parent.width; height: 4; radius: 2; color: Tema.verde } }
                handle: Rectangle { x: s.visualPosition * (s.width - 20); y: s.height / 2 - 10; width: 20; height: 20; radius: 10; color: Tema.blanco; border.width: s.visualFocus ? 2 : 1; border.color: s.visualFocus ? Tema.verde : Tema.gris }
            }
        }
        Texto { width: parent.width; visible: text.length > 0; text: puente.mediciones; font.pixelSize: Tema.t1; color: Tema.gris }
        Texto { width: parent.width; text: puente.ayudaAtajos; font.pixelSize: Tema.t1; color: Tema.gris }
        Row {
            spacing: Tema.e2
            Boton { text: "Ocultar"; icono: "eye-off"; onClicked: puente.alternarVisible() }
            Boton { text: "Salir"; onClicked: puente.pedirSalir() }
        }
    }
}
