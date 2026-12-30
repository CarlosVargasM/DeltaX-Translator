import QtQuick
Image {
    property string nombre
    property color tono: Tema.tinta
    property int lado: 20
    width: lado; height: lado
    sourceSize: Qt.size(lado * 2, lado * 2)
    source: nombre ? "image://icono/" + nombre + "/" + ("" + tono).slice(-6) : ""
    smooth: true
}
