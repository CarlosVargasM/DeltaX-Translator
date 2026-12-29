package com.deltax.translator

import android.content.Context
import android.widget.*
import android.view.View
import android.graphics.Typeface

class RestartScreen(context: Context, private val onAction: (String, RestartSession) -> Unit) : ScrollView(context) {
    private val panel = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16),dp(16),dp(16),dp(16)) }
    private val modes = Spinner(context)
    private val discourseOptions = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL; visibility = View.GONE }
    private val discourseType = Spinner(context)
    private val source = Spinner(context)
    private val target = Spinner(context)
    private val original = EditText(context).apply { hint = "Texto original o discurso preparado"; minLines = 3; maxLines = 5; gravity = android.view.Gravity.TOP; textSize = NightGlass.BODY; setTextColor(NightGlass.INK); setHintTextColor(NightGlass.SOFT) }
    private val translated = TextView(context).apply { hint = "Traducción"; setTextIsSelectable(true); minLines = 3; textSize = NightGlass.BODY; setTextColor(NightGlass.INK); setHintTextColor(NightGlass.SOFT) }
    private val status = TextView(context).apply { text = "Listo"; textSize = NightGlass.LABEL; setTextColor(NightGlass.LEAF); gravity = android.view.Gravity.CENTER }
    private var session = RestartSession()
    private val modeLabels = listOf("Escritura","Conversación","Discurso","Reunión")
    private val languageLabels = listOf("🇪🇸 Español","🇬🇧 Inglés","🇵🇪 Quechua","🇸🇻 Náhuatl","🇭🇹 Criollo haitiano")
    private fun dp(value: Int) = NightGlass.dp(context,value)
    private fun choices(values: List<String>) = object : ArrayAdapter<String>(context, android.R.layout.simple_spinner_dropdown_item, values) {
        private fun style(view: View) = view.apply { (this as? TextView)?.let { it.textSize = NightGlass.LABEL; it.setTextColor(NightGlass.INK); it.setPadding(dp(16),0,dp(8),0) } }
        override fun getView(position: Int, view: View?, parent: android.view.ViewGroup) = style(super.getView(position,view,parent))
        override fun getDropDownView(position: Int, view: View?, parent: android.view.ViewGroup) = style(super.getDropDownView(position,view,parent))
    }
    /** Glass field around a selector, which keeps its own arrow and touch area. */
    private fun field(spinner: Spinner) = FrameLayout(context).apply {
        background = NightGlass.card(context,16,true)
        spinner.setPopupBackgroundDrawable(android.graphics.drawable.ColorDrawable(0xFF17332A.toInt()))
        addView(spinner, FrameLayout.LayoutParams(-1,dp(48)))
    }
    private fun row(width: Int = LinearLayout.LayoutParams.MATCH_PARENT, height: Int = LinearLayout.LayoutParams.WRAP_CONTENT, top: Int = 8) = LinearLayout.LayoutParams(width,height).apply { topMargin = dp(top) }
    init {
        background = NightGlass.Scene(context)
        NightGlass.clearOfBars(this)
        isFillViewport = true
        addView(panel)
        panel.addView(NightGlass.logo(context), LinearLayout.LayoutParams(dp(184),dp(88)).apply { gravity = android.view.Gravity.CENTER_HORIZONTAL })
        panel.addView(TextView(context).apply { text = "DeltaX Translator"; textSize = NightGlass.HEADING; setTextColor(NightGlass.INK); typeface = Typeface.DEFAULT_BOLD; gravity = android.view.Gravity.CENTER }, row(top=16))
        panel.addView(status, row())
        modes.adapter = choices(modeLabels)
        modes.contentDescription = "Modo"
        panel.addView(field(modes), row(top=16))
        discourseType.adapter = choices(listOf("En vivo","Escribir o pegar texto"))
        discourseOptions.addView(field(discourseType), row())
        discourseOptions.addView(Button(context).apply { text = "Subir texto"; NightGlass.button(this,false); setOnClickListener { discourseType.setSelection(1); onAction("upload", session.copy(mode=RestartMode.PREPARED_DISCOURSE)) } }, row(height=dp(48)))
        panel.addView(discourseOptions)
        modes.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) { discourseOptions.visibility = if(position == 2) View.VISIBLE else View.GONE }
            override fun onNothingSelected(parent: AdapterView<*>?) {}
        }
        val languages = LinearLayout(context).apply { orientation = LinearLayout.HORIZONTAL; gravity = android.view.Gravity.CENTER_VERTICAL }
        for (spinner in listOf(source,target)) {
            spinner.adapter = choices(languageLabels)
            spinner.contentDescription = if (spinner === source) "Idioma original" else "Idioma de traducción"
            languages.addView(field(spinner), LinearLayout.LayoutParams(0,dp(48),1f).apply { if (spinner === target) leftMargin = dp(8) })
        }
        panel.addView(languages, row())
        target.setSelection(1)
        // Two glass layers: the original in front, the translation coming out from behind it.
        original.background = NightGlass.card(context,32,true)
        original.setPadding(dp(16),dp(16),dp(16),dp(16))
        original.outlineProvider = null
        original.elevation = dp(8).toFloat()
        panel.addView(original, row(top=16))
        translated.background = NightGlass.card(context,32,false)
        translated.setPadding(dp(16),dp(40),dp(16),dp(16))
        panel.addView(translated, row(top=0).apply { setMargins(dp(8),-dp(24),dp(8),dp(8)) })
        var controls = LinearLayout(context)
        for ((label,action) in listOf("Iniciar / traducir" to "start","Pausar" to "pause","Reanudar" to "resume","Detener" to "stop","Reproducir traducción" to "play")) {
            // One main action, then the three session controls together, then playback.
            if (action != "resume" && action != "stop") { controls = LinearLayout(context).apply { orientation = LinearLayout.HORIZONTAL }; panel.addView(controls, row()) }
            controls.addView(Button(context).apply {
                text = label
                NightGlass.button(this, action == "start")
                setOnClickListener {
                    val selected = session.copy(mode=when(modes.selectedItemPosition) { 0 -> RestartMode.WRITING; 1 -> RestartMode.CONVERSATION; 2 -> if(discourseType.selectedItemPosition == 0) RestartMode.LIVE_DISCOURSE else RestartMode.PREPARED_DISCOURSE; else -> RestartMode.MEETING },source=RestartLanguage.values()[source.selectedItemPosition],target=RestartLanguage.values()[target.selectedItemPosition],original=original.text.toString())
                    if (action == "start" && !selected.supported) status.text = "Combinación no validada para este modo"
                    else onAction(action,selected)
                }
            }, LinearLayout.LayoutParams(0, dp(if (action == "start") 64 else 56), 1f).apply { if (action == "resume" || action == "stop") leftMargin = dp(8) })
        }
        original.setOnFocusChangeListener { _, focused -> if (focused) original.post { original.requestRectangleOnScreen(android.graphics.Rect(0,0,original.width,original.height),false) } }
    }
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
