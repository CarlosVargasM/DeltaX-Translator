package com.deltax.translator

import android.content.Context
import android.widget.*
import android.view.View
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.util.Base64

class RestartScreen(context: Context, private val onAction: (String, RestartSession) -> Unit) : ScrollView(context) {
    private val panel = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16),dp(12),dp(16),dp(16)) }
    private val modes = Spinner(context)
    private val discourseOptions = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL; visibility = View.GONE }
    private val discourseType = Spinner(context)
    private val source = Spinner(context)
    private val target = Spinner(context)
    private val original = EditText(context).apply { hint = "Texto original o discurso preparado"; minLines = 3; maxLines = 5; gravity = android.view.Gravity.TOP }
    private val translated = TextView(context).apply { text = "Traducción"; setTextIsSelectable(true); minLines = 3 }
    private val status = TextView(context).apply { text = "Listo" }
    private var session = RestartSession()
    private val provider = TextView(context)
    private val modeLabels = listOf("Escritura","Conversación","Discurso","Reunión")
    private val languageLabels = listOf("🇪🇸","🇬🇧","🇵🇪","🇸🇻","🇭🇹")
    private fun dp(value: Int) = (value * resources.displayMetrics.density + 0.5f).toInt()
    init {
        setBackgroundColor(Color.parseColor("#FAF9F1"))
        isFillViewport = true
        addView(panel)
        val logo = ImageView(context).apply {
            adjustViewBounds = true
            contentDescription = "DeltaX"
            val bytes = context.assets.open("deltax-logo.jpg.b64").use { Base64.decode(it.readBytes(), Base64.DEFAULT) }
            setImageBitmap(BitmapFactory.decodeByteArray(bytes,0,bytes.size))
            maxHeight = (100 * resources.displayMetrics.density).toInt()
        }
        panel.addView(logo)
        panel.addView(TextView(context).apply { text = "DeltaX Translator"; textSize = 26f; setTextColor(Color.parseColor("#23372A")); typeface = Typeface.create("sans-serif",Typeface.BOLD) })
        fun configure(spinner: Spinner, values: List<String>) {
            spinner.adapter = ArrayAdapter(context, android.R.layout.simple_spinner_dropdown_item, values)
            panel.addView(spinner)
        }
        configure(modes,modeLabels)
        discourseType.adapter = ArrayAdapter(context, android.R.layout.simple_spinner_dropdown_item, listOf("En vivo","Escribir o pegar texto"))
        discourseOptions.addView(discourseType)
        discourseOptions.addView(Button(context).apply { text = "Subir texto"; setOnClickListener { discourseType.setSelection(1); onAction("upload", session.copy(mode=RestartMode.PREPARED_DISCOURSE)) } })
        panel.addView(discourseOptions)
        modes.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) { discourseOptions.visibility = if(position == 2) View.VISIBLE else View.GONE }
            override fun onNothingSelected(parent: AdapterView<*>?) {}
        }
        val languages = LinearLayout(context).apply { orientation = LinearLayout.HORIZONTAL; gravity = android.view.Gravity.CENTER_VERTICAL }
        for (spinner in listOf(source,target)) {
            spinner.adapter = ArrayAdapter(context, android.R.layout.simple_spinner_dropdown_item, languageLabels)
            spinner.contentDescription = if (spinner === source) "Idioma original" else "Idioma de traducción"
            languages.addView(spinner, LinearLayout.LayoutParams(0,dp(48),1f))
        }
        panel.addView(languages)
        target.setSelection(1)
        panel.addView(status)
        panel.addView(provider)
        panel.addView(original)
        panel.addView(translated)
        var controls = LinearLayout(context).apply { orientation = LinearLayout.HORIZONTAL }
        panel.addView(controls)
        var index = 0
        for ((label,action) in listOf("Iniciar / traducir" to "start","Pausar" to "pause","Reanudar" to "resume","Detener" to "stop","Reproducir traducción" to "play")) {
            if (index == 2 || index == 4) { controls = LinearLayout(context).apply { orientation = LinearLayout.HORIZONTAL }; panel.addView(controls) }
            index++
            controls.addView(Button(context).apply {
                text = label
                isAllCaps = false
                minHeight = dp(48)
                textSize = 14f
                setTextColor(Color.WHITE)
                backgroundTintList = android.content.res.ColorStateList.valueOf(Color.parseColor("#243A2D"))
                setOnClickListener {
                    val selected = session.copy(mode=when(modes.selectedItemPosition) { 0 -> RestartMode.WRITING; 1 -> RestartMode.CONVERSATION; 2 -> if(discourseType.selectedItemPosition == 0) RestartMode.LIVE_DISCOURSE else RestartMode.PREPARED_DISCOURSE; else -> RestartMode.MEETING },source=RestartLanguage.values()[source.selectedItemPosition],target=RestartLanguage.values()[target.selectedItemPosition],original=original.text.toString())
                    if (action == "start" && !selected.supported) status.text = "Combinación no validada para este modo"
                    else onAction(action,selected)
                }
            }, LinearLayout.LayoutParams(0, dp(56), 1f).apply { setMargins(dp(4),dp(2),dp(4),dp(2)) })
        }
        panel.addView(Button(context).apply {
            text = "Proveedores de IA"
            isAllCaps = false
            textSize = 14f
            setOnClickListener { onAction("settings", session) }
        })
        original.setOnFocusChangeListener { _, focused -> if (focused) original.post { original.requestRectangleOnScreen(android.graphics.Rect(0,0,original.width,original.height),false) } }
    }
    fun showProvider(name: String, state: String) { provider.text = "Proveedor activo: $name · $state" }
    fun setImportedText(value: String) { modes.setSelection(2); discourseType.setSelection(1); original.setText(value) }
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
        discourseType.isEnabled = editable
        source.isEnabled = editable
        target.isEnabled = editable
        original.isEnabled = editable
    }
}
