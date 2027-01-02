"""DeltaX Reuniones: intérprete español-inglés para Google Meet en Windows."""
import ctypes
import os
import queue
import sys
import threading
import time
from tkinter import font as letras
from pathlib import Path

import customtkinter as ctk
from PIL import Image

import dispositivos

AQUI = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
TINTA, MARFIL, BLANCO, VERDE = "#011B17", "#F8F5EA", "#FFFFFF", "#037454"
SALVIA, ARENA, OCRE, GRIS, BORDE = "#DCE6DB", "#F5EDDC", "#9B6E17", "#656D67", "#CDD6C8"
OCRE_TEXTO, CRITICO, CREMA = "#79530D", "#8D302A", "#FDFAF3"
SERVICIO = "DeltaX Reuniones"
AYUDA = {"Google": "Se crea en aistudio.google.com", "OpenAI": "Se crea en platform.openai.com"}


def cargar_letras():
    if sys.platform == "win32":
        for letra in (AQUI / "fonts").glob("*.ttf"):
            ctypes.windll.gdi32.AddFontResourceExW(str(letra), 0x10, 0)  # solo para esta app


def titulo(n):
    return ctk.CTkFont("Montserrat", n, "bold")


def cuerpo(n=15, peso="normal"):
    return ctk.CTkFont("Inter", n, peso)


class Subtitulos(ctk.CTkToplevel):
    """Barra sobre la reunión con lo último que dijeron, en español. Se mueve arrastrándola."""

    def __init__(self, padre):
        super().__init__(padre, fg_color=MARFIL)
        self.withdraw()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.95)
        self.frase, self.ultimo = "", 0.0
        ancho = min(900, self.winfo_screenwidth() - 80)
        caja = ctk.CTkFrame(self, fg_color=MARFIL, corner_radius=0, border_width=2, border_color=VERDE)
        caja.pack(fill="both", expand=True)
        self.letrero = ctk.CTkLabel(caja, text="", font=cuerpo(24, "bold"), text_color=TINTA, justify="center",
                                    wraplength=ancho - 60)
        self.letrero.pack(fill="both", expand=True, padx=20, pady=8)
        self.lugar = "%dx104+%d+%d" % (ancho, (self.winfo_screenwidth() - ancho) // 2, self.winfo_screenheight() - 190)
        self.geometry(self.lugar)
        for w in (self, caja, self.letrero, self.letrero._label):
            w.bind("<Button-1>", self.tomar)
            w.bind("<B1-Motion>", self.mover)

    def tomar(self, e):
        self.punto = (e.x_root - self.winfo_x(), e.y_root - self.winfo_y())

    def mover(self, e):
        self.geometry("+%d+%d" % (e.x_root - self.punto[0], e.y_root - self.punto[1]))

    def agregar(self, texto):
        ahora = time.monotonic()
        if ahora - self.ultimo > 3:
            self.frase = ""
        self.ultimo = ahora
        self.frase = (self.frase + texto).replace("\n", " ")
        if len(self.frase) > 125:  # dos líneas: quedan las últimas palabras
            self.frase = self.frase[-110:].split(" ", 1)[-1]
        self.letrero.configure(text=self.frase.strip())

    def limpiar(self):
        if self.frase and time.monotonic() - self.ultimo > 7:
            self.frase = ""
            self.letrero.configure(text="")


class App(ctk.CTk):
    def __init__(self, sd, conectar, llaves):
        super().__init__(fg_color=MARFIL)
        self.ordenes = queue.SimpleQueue()
        self.sd, self.conectar, self.llaves = sd, conectar, llaves
        self.reunion, self.comienzo, self.lista, self.cables = None, None, [], []
        self.title("DeltaX Reuniones")
        self.geometry("960x720")
        self.minsize(820, 640)
        self.protocol("WM_DELETE_WINDOW", self.salir)
        self.grid_columnconfigure((0, 1), weight=1, uniform="c")
        self.grid_rowconfigure(2, weight=1)
        self._cabecera()
        self._principal()
        self._textos()
        self._audio()
        self.barra = Subtitulos(self)
        self.buscar_equipos()
        self._reloj()
        self._vaciar()

    # Pantalla
    def tarjeta(self, padre=None, **k):
        return ctk.CTkFrame(padre or self, fg_color=k.pop("fg_color", BLANCO), corner_radius=18,
                            border_width=1, border_color=BORDE, **k)

    def boton(self, padre, texto, orden, principal=False, **k):
        return ctk.CTkButton(padre, text=texto, command=orden, height=44, corner_radius=11,
                             font=cuerpo(15, "bold"), fg_color=VERDE if principal else BLANCO,
                             hover_color="#025C43" if principal else SALVIA,
                             text_color=BLANCO if principal else TINTA, text_color_disabled=GRIS,
                             border_width=0 if principal else 1, border_color=BORDE, **k)

    def _cabecera(self):
        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.grid(row=0, column=0, columnspan=2, sticky="ew", padx=24, pady=(20, 12))
        fila.grid_columnconfigure(1, weight=1)
        logo = ctk.CTkImage(Image.open(AQUI / "logo.png"), size=(120, 55))
        ctk.CTkLabel(fila, image=logo, text="").grid(row=0, column=0, rowspan=2, padx=(0, 20))
        ctk.CTkLabel(fila, text="Reuniones", font=titulo(28), text_color=TINTA).grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(fila, text="Hablas en español y te oyen en inglés. Hablan en inglés y oyes español.",
                     font=cuerpo(14), text_color=GRIS).grid(row=1, column=1, sticky="w")
        self.b_ajustes = self.boton(fila, "Clave", self.pedir_clave, width=90)
        self.b_ajustes.grid(row=0, column=2, rowspan=2)

    def _principal(self):
        caja = self.tarjeta()
        caja.grid(row=1, column=0, columnspan=2, sticky="ew", padx=24)
        caja.grid_columnconfigure(1, weight=1)
        self.tiempo = ctk.CTkLabel(caja, text="00:00", font=titulo(52), text_color=TINTA)
        self.tiempo.grid(row=0, column=0, padx=24, pady=(16, 16))
        medio = ctk.CTkFrame(caja, fg_color="transparent")
        medio.grid(row=0, column=1, sticky="w", pady=16)
        self.estado = ctk.CTkLabel(medio, text="Lista para empezar", font=cuerpo(15, "bold"), text_color=TINTA,
                                   fg_color=SALVIA, corner_radius=10, height=32)
        self.estado.pack(anchor="w")
        self.todos = ctk.CTkSwitch(medio, text="Interpretar para todos", font=cuerpo(15), text_color=TINTA,
                                   progress_color=VERDE, command=self.cambiar_todos)
        self.todos.pack(anchor="w", pady=(10, 0))
        self.subtitulos = ctk.CTkSwitch(medio, text="Subtítulos sobre la reunión", font=cuerpo(15), text_color=TINTA,
                                        progress_color=VERDE, command=self.cambiar_subtitulos)
        self.subtitulos.pack(anchor="w", pady=(8, 0))
        lado = ctk.CTkFrame(caja, fg_color="transparent")
        lado.grid(row=0, column=2, padx=20, pady=16)
        self.motor = ctk.CTkSegmentedButton(lado, values=["Google", "OpenAI"], font=cuerpo(14, "bold"), height=36,
                                            fg_color=ARENA, selected_color=TINTA, selected_hover_color=TINTA,
                                            unselected_color=ARENA, unselected_hover_color=SALVIA,
                                            text_color=TINTA, text_color_disabled=GRIS, command=self._pintar_motor)
        self.motor.set("Google")
        self.motor.pack(fill="x", pady=(0, 10))
        self._pintar_motor("Google")
        fila = ctk.CTkFrame(lado, fg_color="transparent")
        fila.pack()
        self.b_iniciar = self.boton(fila, "Iniciar", self.iniciar, True, width=130)
        self.b_iniciar.pack(side="left", padx=(0, 8))
        self.b_detener = self.boton(fila, "Detener", self.detener, width=110, state="disabled")
        self.b_detener.pack(side="left")

    def _pintar_motor(self, elegido):
        for nombre, boton in self.motor._buttons_dict.items():
            boton.configure(text_color=BLANCO if nombre == elegido else TINTA,
                            text_color_disabled=BLANCO if nombre == elegido else GRIS)

    def _textos(self):
        self.cajas = {}
        for col, clave, nombre in ((0, "reunion", "La reunión, en español"), (1, "yo", "Tú, en inglés")):
            caja = self.tarjeta()
            caja.grid(row=2, column=col, sticky="nsew", padx=(24, 8) if col == 0 else (8, 24), pady=16)
            caja.grid_rowconfigure(2, weight=1)
            caja.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(caja, text=nombre, font=titulo(17), text_color=TINTA).grid(row=0, column=0, sticky="w",
                                                                                 padx=20, pady=(14, 4))
            barra = ctk.CTkProgressBar(caja, height=6, progress_color=VERDE, fg_color=SALVIA)
            barra.set(0)
            barra.grid(row=1, column=0, sticky="ew", padx=20)
            texto = ctk.CTkTextbox(caja, font=cuerpo(16), text_color=TINTA, fg_color=BLANCO, wrap="word",
                                   state="disabled", border_width=0)
            texto.grid(row=2, column=0, sticky="nsew", padx=12, pady=(8, 12))
            self.cajas[clave] = [texto, barra, 0.0]

    def _audio(self):
        caja = self.tarjeta(fg_color=CREMA)
        caja.grid(row=3, column=0, columnspan=2, sticky="ew", padx=24, pady=(0, 20))
        caja.grid_columnconfigure((1, 3), weight=1)
        self.menus = {}
        for col, clave, nombre in ((0, "entrada", "Tu micrófono"), (2, "salida", "Tus audífonos")):
            ctk.CTkLabel(caja, text=nombre, font=cuerpo(14), text_color=GRIS).grid(row=0, column=col, padx=(20, 8),
                                                                                pady=(14, 6), sticky="w")
            menu = ctk.CTkOptionMenu(caja, values=["Sin datos"], font=cuerpo(14), dropdown_font=cuerpo(14),
                                     fg_color=BLANCO, button_color=SALVIA, button_hover_color=BORDE,
                                     text_color=TINTA, height=36, corner_radius=11, dynamic_resizing=False)
            menu.grid(row=0, column=col + 1, sticky="ew", padx=(0, 20), pady=(14, 6))
            self.menus[clave] = menu
        self.guia = ctk.CTkLabel(caja, text="", font=cuerpo(14), text_color=TINTA, justify="left", anchor="w",
                                 wraplength=600)
        self.guia.grid(row=1, column=0, columnspan=3, sticky="ew", padx=20, pady=(4, 14))
        fila = ctk.CTkFrame(caja, fg_color="transparent")
        fila.grid(row=1, column=3, sticky="e", padx=20, pady=(4, 14))
        self.b_buscar = self.boton(fila, "Buscar equipos", self.buscar_equipos, width=130)
        self.b_buscar.pack(side="left", padx=(0, 8))
        self.b_probar = self.boton(fila, "Probar sonido", self.probar, width=130)
        self.b_probar.pack(side="left")

    # Acciones
    def decir(self, texto, tono="ok"):
        fondo, color = {"ok": (SALVIA, TINTA), "aviso": (ARENA, OCRE_TEXTO), "mal": ("#F6E1DE", CRITICO)}[tono]
        self.estado.configure(text="  " + texto + "  ", fg_color=fondo, text_color=color, wraplength=330,
                              justify="left")

    def buscar_equipos(self):
        if self.reunion:
            return
        try:
            self.sd._terminate()  # sin esto no aparecen los equipos conectados después de abrir la app
            self.sd._initialize()
            self.lista, entrada, salida = dispositivos.listar(self.sd)
        except Exception:
            self.lista, entrada, salida = [], None, None
        for clave, lado, defecto in (("entrada", "entrada", entrada), ("salida", "salida", salida)):
            nombres = [d["nombre"] for d in dispositivos.ordenar(self.lista, defecto, lado)] or ["Sin datos"]
            self.menus[clave].configure(values=nombres)
            self.menus[clave].set(nombres[0])
        self.cables = dispositivos.cables(self.lista)
        if len(self.cables) == 2:
            self.guia.configure(text="En Google Meet elige:\nMicrófono: %s\nAltavoz: %s" % (
                self.cables[0]["output"]["nombre"], self.cables[1]["input"]["nombre"]))
        else:
            falta = ("Faltan 2 cables virtuales de audio. Instálalos" if not self.cables
                     else "Falta 1 cable virtual de audio. Instálalo")
            self.guia.configure(text=falta + ", reinicia el computador y pulsa Buscar equipos.")

    def equipos(self):
        def id_de(clave, lado):
            nombre = self.menus[clave].get()
            return next((d["id"] for d in self.lista if d[lado] and d["nombre"] == nombre), None)
        entrada, salida = id_de("entrada", "entrada"), id_de("salida", "salida")
        if entrada is None or salida is None:
            self.decir("Falta un micrófono o unos audífonos", "aviso")
            return None
        if len(self.cables) < 2:
            self.decir("Faltan los cables virtuales de audio", "aviso")
            return None
        hacia, desde = self.cables
        return dict(microfono=entrada, audifonos=salida, hacia=hacia["input"]["id"], hacia_lee=hacia["output"]["id"],
                    desde=desde["output"]["id"], desde_escribe=desde["input"]["id"])

    def pedir_clave(self):
        motor = self.motor.get()
        caja = ctk.CTkToplevel(self, fg_color=MARFIL)
        caja.title("Clave de " + motor)
        caja.geometry("480x250")
        caja.transient(self)
        caja.after(150, caja.grab_set)
        ctk.CTkLabel(caja, text="Clave de " + motor, font=titulo(20), text_color=TINTA).pack(anchor="w", padx=24,
                                                                                         pady=(20, 4))
        ctk.CTkLabel(caja, text=AYUDA[motor] + ". Se guarda solo en este computador,\n"
                     "en el Administrador de credenciales de Windows.", font=cuerpo(14), text_color=GRIS,
                     justify="left").pack(anchor="w", padx=24)
        campo = ctk.CTkEntry(caja, show="•", font=cuerpo(15), height=44, corner_radius=11, border_color=BORDE,
                             fg_color=BLANCO, text_color=TINTA)
        campo.pack(fill="x", padx=24, pady=14)
        campo.after(200, campo.focus_set)

        def guardar(*_):
            valor = campo.get().strip()
            if valor:
                try:
                    self.llaves.set_password(SERVICIO, motor, valor)
                    self.decir("Clave de %s guardada" % motor)
                except Exception:
                    self.decir("Windows no pudo guardar la clave", "mal")
                caja.destroy()
        campo.bind("<Return>", guardar)
        self.boton(caja, "Guardar", guardar, True, width=130).pack(anchor="e", padx=24)

    def ocupado(self, si):
        normal, activo = ("disabled", "normal") if si else ("normal", "disabled")
        for control in (self.b_iniciar, self.b_ajustes, self.b_buscar, self.b_probar, self.motor,
                        *self.menus.values()):
            control.configure(state=normal)
        self._pintar_motor(self.motor.get())
        self.b_iniciar.configure(fg_color=BORDE if si else VERDE)
        self.b_detener.configure(state=activo)

    def iniciar(self):
        if self.reunion:
            return
        equipos = self.equipos()
        if not equipos:
            return
        motor = self.motor.get()
        try:
            clave = self.llaves.get_password(SERVICIO, motor)
        except Exception:
            clave = None
        if not clave:
            self.decir("Falta la clave de " + motor, "aviso")
            self.pedir_clave()
            return
        from reunion import Reunion
        for texto, _, _ in self.cajas.values():
            texto.configure(state="normal")
            texto.delete("1.0", "end")
            texto.configure(state="disabled")
        self.reunion = Reunion(
            self.sd, self.conectar, motor, clave, equipos["microfono"], equipos["audifonos"], equipos["hacia"],
            equipos["desde"], lambda q, t: self.pasar(self.escribir, q, t),
            lambda e: self.pasar(self.avisar, e), lambda m: self.pasar(self.terminado, m),
            para_todos=bool(self.todos.get()))
        self.comienzo = time.monotonic()
        self.ocupado(True)
        self.decir("Conectando con " + motor, "aviso")
        self.reunion.iniciar()

    def detener(self):
        if self.reunion:
            self.b_detener.configure(state="disabled")
            self.decir("Terminando la última frase", "aviso")
            self.reunion.detener()

    def cambiar_subtitulos(self):
        if self.subtitulos.get():
            self.barra.deiconify()
            self.barra.lift()
        else:
            self.barra.withdraw()

    def cambiar_todos(self):
        if self.reunion:
            self.reunion.para_todos = bool(self.todos.get())

    def avisar(self, estado):
        if self.reunion and not self.reunion.pedido.is_set():
            if estado == "activo":
                self.decir("Traduciendo con " + self.motor.get())
            elif estado == "reconectando":
                self.decir("Sin conexión. Reconectando", "aviso")

    def terminado(self, motivo):
        self.reunion = self.comienzo = None
        self.ocupado(False)
        self.decir(motivo or "Reunión terminada", "mal" if motivo else "ok")

    def escribir(self, quien, texto):
        if quien not in self.cajas:
            return
        if quien == "reunion":
            self.barra.agregar(texto)
        caja, _, ultimo = self.cajas[quien]
        ahora = time.monotonic()
        abajo = caja.yview()[1] > 0.98
        caja.configure(state="normal")
        if ultimo and ahora - ultimo > 3:
            caja.insert("end", "\n\n")
        caja.insert("end", texto)
        caja.configure(state="disabled")
        self.cajas[quien][2] = ahora
        if abajo:
            caja.see("end")

    def probar(self):
        equipos = self.equipos()
        if not equipos:
            return
        self.ocupado(True)
        self.b_detener.configure(state="disabled")
        self.decir("Di algo ahora. Oirás un tono", "aviso")

        def trabajo():
            from reunion import probar
            try:
                fallas, voz = probar(self.sd, equipos)
                if fallas:
                    aviso = ("No llega sonido por: " + ", ".join(fallas), "mal")
                elif not voz:
                    aviso = ("No se oye tu micrófono. Revisa que no esté silenciado", "aviso")
                else:
                    aviso = ("Sonido correcto", "ok")
            except Exception:
                aviso = ("No se pudo probar. Revisa micrófono y audífonos", "mal")
            self.pasar(lambda: (self.ocupado(False), self.decir(*aviso)))
        threading.Thread(target=trabajo, daemon=True).start()

    def pasar(self, orden, *datos):
        """Desde otros hilos: deja la orden y sigue. El audio nunca espera a la pantalla."""
        self.ordenes.put((orden, datos))

    def _vaciar(self):
        limite = time.monotonic() + 0.05
        while not self.ordenes.empty() and time.monotonic() < limite:
            orden, datos = self.ordenes.get()
            try:
                orden(*datos)
            except Exception:
                self.report_callback_exception(*sys.exc_info())
        self.after(30, self._vaciar)

    def _reloj(self):
        if self.comienzo:
            s = int(time.monotonic() - self.comienzo)
            self.tiempo.configure(text="%d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60) if s >= 3600
                                  else "%02d:%02d" % (s // 60, s % 60))
        for clave, (_, barra, _) in self.cajas.items():
            barra.set(min(1, self.reunion.niveles[clave] / 4000) if self.reunion else 0)
        self.barra.limpiar()
        self.after(150, self._reloj)

    def salir(self):
        if self.reunion:
            self.reunion.detener()
        self.destroy()


def principal():
    cargar_letras()
    ctk.set_appearance_mode("light")
    import keyring
    import sounddevice as sd
    from websockets.asyncio.client import connect
    app = App(sd, connect, keyring)
    if "--comprobar" in sys.argv:  # usado al generar el instalador
        familias = letras.families()
        app.update()
        app.destroy()
        llaves = type(keyring.get_keyring()).__module__
        faltan = [] if sys.platform != "win32" or "Windows" in llaves else [llaves]
        faltan += [f for f in ("Montserrat", "Inter") if f not in familias]
        Path(os.environ.get("COMPROBACION", "comprobacion.txt")).write_text("faltan: " + ",".join(faltan) if faltan else "ok")
        return
    app.mainloop()


if __name__ == "__main__":
    principal()
