import QtQuick
// Barras que siguen el nivel real de la voz; quietas cuando nadie habla.
Row {
    id: onda
    property real nivel: 0
    property color tono: Tema.verde
    property int barras: 5
    property int alto: 18
    property var historia: []
    spacing: 3
    height: alto
    onNivelChanged: mover()
    function mover() {
        var h = historia.slice(-(barras - 1)); h.push(nivel); historia = h
    }
    Repeater {
        model: onda.barras
        Rectangle {
            required property int index
            readonly property real valor: onda.historia[index] || 0
            width: 3; radius: 1.5
            height: Math.max(3, onda.alto * Math.min(1, valor))
            anchors.verticalCenter: parent.verticalCenter
            color: onda.tono
            Behavior on height { NumberAnimation { duration: 90 * Tema.ritmo } }
        }
    }
}
