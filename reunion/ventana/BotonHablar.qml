import QtQuick
import "."
// Un solo botón para lo principal: iniciar la reunión y, ya en ella, hablar en el otro idioma.
BotonIcono {
    lado: 48; ladoIcono: 22; principal: true
    icono: puente.fase !== "activa" ? "play" : puente.hablando ? "square" : puente.puedeHablar ? "mic" : "mic-off"
    enabled: puente.fase === "lista" || puente.puedeHablar
    ayuda: puente.fase !== "activa" ? "Iniciar" : puente.hablando ? "Terminar de hablar (Ctrl+Shift+Espacio)"
         : puente.puedeHablar ? "Hablar en " + puente.otroIdioma + " (Ctrl+Shift+Espacio)" : puente.motivoSinVoz
    onClicked: puente.fase === "activa" ? puente.hablar(!puente.hablando) : puente.iniciar()
    Rectangle {
        anchors.centerIn: parent; z: -1; radius: width / 2; color: Tema.verde; opacity: 0.18
        width: parent.width + (puente.hablando ? 6 + 22 * puente.nivelYo : 0); height: width
        Behavior on width { NumberAnimation { duration: 90 * Tema.ritmo } }
    }
}
