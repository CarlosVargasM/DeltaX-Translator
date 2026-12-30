pragma Singleton
import QtQuick

// Fichas de diseño DeltaX. Todo color, tamaño y tiempo sale de aquí.
QtObject {
    // Dominantes
    readonly property color marfil: "#F8F5EA"
    readonly property color tinta: "#011B17"
    // Acción (uno solo por vista) y acento de Experto
    readonly property color verde: "#037454"
    readonly property color verdeFuerte: "#025C43"
    readonly property color ocre: "#9B6E17"
    readonly property color ocreTexto: "#79530D"
    // Neutros y superficies
    readonly property color blanco: "#FFFFFF"
    readonly property color crema: "#FDFAF3"
    readonly property color arena: "#F5EDDC"
    readonly property color salvia: "#DCE6DB"
    readonly property color borde: "#CDD6C8"
    property real opacidad: 1
    readonly property color gris: opacidad < 0.9 ? tinta : "#5A625C"   // con transparencia, el gris perdería lectura
    // Semánticos
    readonly property color critico: "#8D302A"
    readonly property color criticoFondo: "#F6E1DE"
    // Letra
    readonly property string titulo: "Montserrat"
    readonly property string cuerpo: "Inter"
    readonly property int t1: 13
    readonly property int t2: 15
    readonly property int t3: 20
    readonly property int t4: 28
    // Espacio y forma (base 8)
    readonly property int e1: 4
    readonly property int e2: 8
    readonly property int e3: 12
    readonly property int e4: 16
    readonly property int e5: 24
    readonly property int radio: 20
    readonly property int radioMedio: 14
    // Movimiento: 0 si Windows tiene las animaciones apagadas
    property real ritmo: 1
    readonly property int rapido: 140 * ritmo
    readonly property int medio: 240 * ritmo
    readonly property int lento: 360 * ritmo
}
