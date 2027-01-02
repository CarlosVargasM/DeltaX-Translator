package com.deltax.translator

import android.app.Activity
import android.app.AlertDialog
import android.text.InputType
import android.widget.*
import java.util.concurrent.Executors

/** Settings dialog, reachable with or without keys. */
class ProviderSettings(private val activity: Activity, private val manager: ProviderManager) : AutoCloseable {
    private val worker = Executors.newSingleThreadExecutor()

    fun show() {
        fun dp(value: Int) = (value * activity.resources.displayMetrics.density + 0.5f).toInt()
        val column = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(20), dp(8), dp(20), dp(8)) }
        fun label(text: String) = TextView(activity).apply { this.text = text; textSize = 15f }.also { column.addView(it) }
        fun spinner(description: String) = Spinner(activity).apply { contentDescription = description }.also { column.addView(it) }
        val rows = mutableMapOf<Provider, TextView>()
        val notice = TextView(activity)

        label("Proveedor principal")
        val primary = spinner("Proveedor principal")
        label("Proveedor secundario (opcional)")
        val secondary = spinner("Proveedor secundario")
        val automatic = CheckBox(activity).apply { text = "Cambiar automáticamente si el principal no tiene cuota, conexión o servicio" }
        column.addView(automatic)

        var drawing = false
        fun draw() {
            drawing = true
            primary.adapter = ArrayAdapter(activity, android.R.layout.simple_spinner_dropdown_item, Provider.values().map { it.label })
            primary.setSelection(manager.primary.ordinal, false)
            val others = listOf("Ninguno") + Provider.values().filter { it != manager.primary }.map { it.label }
            secondary.adapter = ArrayAdapter(activity, android.R.layout.simple_spinner_dropdown_item, others)
            secondary.setSelection(if (manager.secondary == null) 0 else 1, false)
            automatic.isEnabled = manager.secondary != null
            automatic.isChecked = manager.automatic && manager.secondary != null
            rows.forEach { (p, view) -> view.text = "${p.label} · ${manager.state(p).label}" }
            drawing = false
        }

        fun background(message: String, work: () -> String) {
            notice.text = message
            worker.submit {
                val result = runCatching(work).getOrElse { "No se pudo completar la operación" }
                activity.runOnUiThread { notice.text = result; draw() }
            }
        }

        for (provider in Provider.values()) {
            rows[provider] = label("").apply { setPadding(0, dp(16), 0, 0) }
            val input = EditText(activity).apply {
                inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
                hint = "Clave de ${provider.label}"
                contentDescription = "Clave de ${provider.label}"
                importantForAutofill = android.view.View.IMPORTANT_FOR_AUTOFILL_NO
            }
            column.addView(input)
            val buttons = LinearLayout(activity).apply { orientation = LinearLayout.HORIZONTAL }
            fun button(text: String, action: () -> Unit) {
                buttons.addView(Button(activity).apply {
                    this.text = text; isAllCaps = false; textSize = 13f
                    contentDescription = "$text ${provider.label}"
                    setOnClickListener { action() }
                }, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
            }
            button("Guardar") {
                val value = input.text.toString()
                if (value.isBlank()) return@button
                input.setText("")
                background("Comprobando la clave de ${provider.label}") {
                    when (val state = manager.save(provider, value)) {
                        ProviderState.INVALID -> "La clave de ${provider.label} no es válida. No se guardó."
                        ProviderState.OK -> "Clave de ${provider.label} guardada y comprobada."
                        else -> "Clave de ${provider.label} guardada. No se pudo comprobar: ${state.label.lowercase()}."
                    }
                }
            }
            button("Comprobar") { background("Comprobando ${provider.label}") { "${provider.label}: ${manager.test(provider).label}." } }
            button("Eliminar") { background("Eliminando") { manager.delete(provider); "Clave de ${provider.label} eliminada." } }
            column.addView(buttons)
        }
        column.addView(notice)
        label("Basta con una clave. Se guardan cifradas en este teléfono.")

        primary.onItemSelectedListener = selected { position -> if (!drawing && position != manager.primary.ordinal) { manager.primary = Provider.values()[position]; draw() } }
        secondary.onItemSelectedListener = selected { position ->
            val chosen = if (position == 0) null else Provider.values().first { it != manager.primary }
            if (!drawing && chosen != manager.secondary) { manager.secondary = chosen; draw() }
        }
        automatic.setOnCheckedChangeListener { _, checked -> if (!drawing) manager.automatic = checked }
        draw()
        AlertDialog.Builder(activity).setTitle("Proveedores de IA").setView(ScrollView(activity).apply { addView(column) })
            .setPositiveButton("Cerrar", null).show()
    }

    private fun selected(action: (Int) -> Unit) = object : AdapterView.OnItemSelectedListener {
        override fun onItemSelected(parent: AdapterView<*>?, view: android.view.View?, position: Int, id: Long) = action(position)
        override fun onNothingSelected(parent: AdapterView<*>?) {}
    }

    override fun close() { worker.shutdownNow() }
}
