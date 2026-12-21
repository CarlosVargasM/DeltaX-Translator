package com.deltax.translator

import android.content.Context
import android.widget.*
import android.view.View

class RestartScreen(context: Context, private val onAction: (String, RestartSession) -> Unit) : ScrollView(context) {
    private val panel = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL; setPadding(24,24,24,24) }
    private val modes = Spinner(context)
    private val source = Spinner(context)
    private val target = Spinner(context)
    private val original = EditText(context).apply { hint = "Texto original o discurso preparado"; minLines = 5; gravity = android.view.Gravity.TOP }
    private val translated = TextView(context).apply { text = "Traducción"; setTextIsSelectable(true); minLines = 4 }
    private val status = TextView(context).apply { text = "Listo" }
    private var session = RestartSession()
    private val modeLabels = listOf("Escritura","Conversación","Discurso en vivo","Discurso: Presentar texto","Reunión")
    private val languageLabels = listOf("Español","Inglés","Quechua","Náhuatl","Criollo haitiano")
    init {
        addView(panel)
        panel.addView(TextView(context).apply { text = "DeltaX Translator"; textSize = 26f })
        fun configure(spinner: Spinner, values: List<String>) {
            spinner.adapter = ArrayAdapter(context, android.R.layout.simple_spinner_dropdown_item, values)
            panel.addView(spinner)
        }
        configure(modes,modeLabels)
        configure(source,languageLabels)
        configure(target,languageLabels)
        target.setSelection(1)
        panel.addView(status)
        panel.addView(original)
        panel.addView(translated)
        for ((label,action) in listOf("Iniciar / traducir" to "start","Pausar" to "pause","Reanudar" to "resume","Detener" to "stop","Reproducir traducción" to "play")) {
            panel.addView(Button(context).apply {
                text = label
                setOnClickListener {
                    val selected = session.copy(mode=RestartMode.values()[modes.selectedItemPosition],source=RestartLanguage.values()[source.selectedItemPosition],target=RestartLanguage.values()[target.selectedItemPosition],original=original.text.toString())
                    if (action == "start" && !selected.supported) status.text = "Combinación no validada para este modo"
                    else onAction(action,selected)
                }
            })
        }
    }
    fun render(value: RestartSession) {
        session = value
        status.text = when(value.phase) {
            RestartPhase.IDLE -> "Listo"
            RestartPhase.PREPARING -> "Preparando"
            RestartPhase.ACTIVE -> "Procesando"
            RestartPhase.PAUSED -> "En pausa"
            RestartPhase.COMPLETE -> "Completado"
            RestartPhase.ERROR -> value.error ?: "Error"
        }
        translated.text = value.translated
        val editable = value.phase == RestartPhase.IDLE || value.phase == RestartPhase.COMPLETE || value.phase == RestartPhase.ERROR
        modes.isEnabled = editable
        source.isEnabled = editable
        target.isEnabled = editable
        original.isEnabled = editable
    }
}
