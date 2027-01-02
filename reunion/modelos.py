"""Lista para QML que agrega y cambia filas sin redibujar todo."""
from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt


class Filas(QAbstractListModel):
    def __init__(self, campos, padre=None):
        super().__init__(padre)
        self.campos, self.filas = campos, []

    def roleNames(self):
        return {Qt.UserRole + 1 + i: c.encode() for i, c in enumerate(self.campos)}

    def rowCount(self, padre=QModelIndex()):
        return 0 if padre.isValid() else len(self.filas)

    def data(self, indice, rol):
        return self.filas[indice.row()].get(self.campos[rol - Qt.UserRole - 1])

    def agregar(self, fila):
        n = len(self.filas)
        self.beginInsertRows(QModelIndex(), n, n)
        self.filas.append(fila)
        self.endInsertRows()
        return n

    def cambiar(self, n, **datos):
        self.filas[n].update(datos)
        i = self.index(n)
        self.dataChanged.emit(i, i)

    def vaciar(self):
        self.beginResetModel()
        self.filas = []
        self.endResetModel()
