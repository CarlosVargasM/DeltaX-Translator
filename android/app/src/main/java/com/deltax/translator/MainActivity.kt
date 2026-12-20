package com.deltax.translator
import android.app.Activity
import android.os.Bundle
import android.Manifest
import android.content.pm.PackageManager
import android.widget.*
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.content.res.ColorStateList
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.WindowInsets
import android.os.Build

class MainActivity : Activity() {
    private lateinit var speech: LocalSpeech
    private lateinit var translation: LocalTranslation
    private lateinit var status: TextView
    private lateinit var direction: Spinner
    private lateinit var originalTranscript: TextView
    private lateinit var translatedTranscript: TextView
    private lateinit var meetingAudio: MeetingAudio
    private lateinit var root: FrameLayout
    private var uiLanguage = 0
    private val languageNames = listOf("Español", "English", "Runasimi", "Náhuat", "Kreyòl ayisyen")
    // The Android motor currently supports these two actual directions.
    private val pairs = listOf(0 to 1, 1 to 0)
    private val dictionary = listOf(
        listOf("Traducción no disponible por el momento", "Translation currently unavailable", "Kunankama mana t’ikray atikun", "Axkan te weli tikpatka", "Tradiksyon pa disponib pou kounye a"),
        listOf("Discurso", "Speech", "Rimay", "Tajtul", "Diskou"),
        listOf("Conversación", "Conversation", "Rimanakuy", "Mujmusta", "Konvèsasyon"),
        listOf("Reunión", "Meeting", "Tantanakuy", "Nechikulis", "Reyinyon"),
        listOf("Iniciar", "Start", "Qallariy", "Pewa", "Kòmanse"),
        listOf("Detener", "Stop", "Sayachiy", "Muketza", "Kanpe"),
        listOf("Preparando modelos locales", "Preparing local models", "Modelokuna wakichichkan", "Tiksejselia modelos", "Ap prepare modèl lokal yo"),
        listOf("Modelos preparados", "Models ready", "Modelokuna wakichisqa", "Modelos listuj", "Modèl yo pare"),
        listOf("Escuchando", "Listening", "Uyarichkan", "Takaki", "Ap koute"),
        listOf("Detenido", "Stopped", "Sayachisqa", "Muketza", "Kanpe"),
        listOf("Voz local no disponible", "Local voice unavailable", "Kunkan mana kanchu", "Inte kan taketzalis", "Vwa lokal pa disponib"),
        listOf("HABLA.\nCOMUNICA.\nCONECTA.", "SPEAK.\nCOMMUNICATE.\nCONNECT.", "RIMAY.\nRIMANAKUY.\nTINKUY.", "TAKETZA.\nMUJMUSTA.\nMUSEPANU.", "PALE.\nKOMINIKE.\nKONEKTE."),
        listOf("Comenzar  →", "Begin  →", "Qallariy  →", "Pewa  →", "Kòmanse  →"),
        listOf("Comunícate en tu idioma. Escucha y traduce conversaciones, discursos y reuniones.", "Communicate in your language. Listen and translate conversations, speeches and meetings.", "Simiypi rimay. Rimanakuykunata, rimaykunata, tantanakuykunata uyariy, tikray.", "Xitaketza ipan mutajtaketzalis. Xikaki wan xikpataka ne tajtul.", "Kominike nan lang ou. Koute epi tradui konvèsasyon, diskou ak reyinyon."),
        listOf("Español · English · Traducción por voz", "Spanish · English · Voice translation", "Kastilla simi · Inlis simi · Kunkawan tikray", "Kastiyan · Ingles · Tajtul pataka", "Panyòl · Anglè · Tradiksyon vwa"),
        listOf("Conecta un dispositivo de audio para reunión", "Connect a meeting audio device", "Tantanakuypaq uyariy llamkanata tinkichiy", "Xiksepanua se audio pal nechikulis", "Konekte yon aparèy odyo pou reyinyon"),
        listOf("Permiso de micrófono denegado", "Microphone permission denied", "Mikrufunupaq saqiy mana qusqachu", "Inte tikpia permiso pal mikrofono", "Pèmisyon mikwofòn refize"),
        listOf("Error modelos", "Model error", "Modelokunapa pantaynin", "Modelos pal tech", "Erè modèl"),
        listOf("Pulsa Iniciar para reintentar.", "Press Start to retry.", "Qallariy ñitiy yapamanta.", "Xikpachua Pewa", "Peze Kòmanse pou eseye ankò."),
        listOf("Reconocimiento", "Recognition", "Riqsiy", "Ishmati", "Rekonesans"),
        listOf("Traducir", "Translate", "Tikray", "Tikpatka", "Tradui"),
        listOf("Lo que se escucha", "What is heard", "Uyarikusqan", "Tajtakilis", "Sa yo tande"),
        listOf("Traducción", "Translation", "Tikray", "Pataka", "Tradiksyon"),
        listOf("Esperando voz…", "Waiting for speech…", "Rimayta suyachkan…", "Tikchixtuk tajtul…", "Ap tann vwa…"),
        listOf("Esperando traducción…", "Waiting for translation…", "Tikrayta suyachkan…", "Tikchixtuk pataka…", "Ap tann tradiksyon…"),
        listOf("Traduciendo", "Translating", "Tikrachkan", "Tikpatkatuk", "Ap tradui"),
        listOf("Traducción lista", "Translation ready", "Tikray wakichisqa", "Pataka listuj", "Tradiksyon pare"),
        listOf("Elige el idioma y pulsa Iniciar.", "Choose the language and press Start.", "Simita akllay hinaspa Qallariy ñitiy.", "Xikpejpena tajtul wan xikpachua Pewa.", "Chwazi lang lan epi peze Kòmanse."),
        listOf("Idioma de interfaz", "Interface language", "Qawanapaq simi", "Tajtul pal pantalla", "Lang entèfas"),
        listOf("Escucha y traduce en una dirección.", "Listen and translate in one direction.", "Uyariy hinaspa tikray.", "Xikaki wan xikpataka.", "Koute epi tradui nan yon direksyon."),
        listOf("Alterna entre los idiomas de la conversación.", "Switch between the conversation languages.", "Rimanakuypa simikunata tikray.", "Xikpataka tajtaketzalis.", "Altène ant lang konvèsasyon an."),
        listOf("Usa el dispositivo de audio conectado.", "Use the connected audio device.", "Tinkisqa uyariy llamkanata llamkachiy.", "Xiktekipanu audio.", "Sèvi ak aparèy odyo ki konekte a.")
    )
    private fun localized(s: String): String = dictionary.firstOrNull { it.contains(s) }?.get(uiLanguage) ?: s
    private var ready = false
    private var active = false
    private var requested = false
    private var sessionId = 0
    private var pendingStart: (() -> Unit)? = null
    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 1 && grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) pendingStart?.invoke()
        else if (requestCode == 1) status.text = localized("Permiso de micrófono denegado")
    }
    private fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()
    private fun color(hex: String) = Color.parseColor(hex)
    private fun brandBitmap(name: String): android.graphics.Bitmap {
        val bytes = android.util.Base64.decode(assets.open(name + ".b64").bufferedReader().use { it.readText() }, android.util.Base64.DEFAULT)
        return android.graphics.BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
    }
    private fun brandLogo(height: Int) = android.widget.ImageView(this).apply {
        setImageBitmap(brandBitmap("deltax-logo.jpg"))
        scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
        contentDescription = "DeltaX — Agtech · Carbon Credits · Green Finance"
        layoutParams = LinearLayout.LayoutParams(-1, (height * resources.displayMetrics.density).toInt())
    }
    private fun rounded(fill: String, stroke: String, radius: Int = 12): GradientDrawable =
        GradientDrawable().apply { setColor(color(fill)); setStroke(dp(1),color(stroke)); cornerRadius = dp(radius).toFloat() }
    private fun ripple(fill: String, stroke: String, radius: Int = 12, light: Boolean = false) =
        RippleDrawable(ColorStateList.valueOf(color(if (light) "#446D9271" else "#44FFFFFF")), rounded(fill,stroke,radius), null)
    private fun languageStyle(button: Button, selected: Boolean) {
        button.backgroundTintList = null
        button.background = ripple(if(selected) "#314D34" else "#FAF9F1", if(selected) "#314D34" else "#BBC5B3", 14, !selected)
        button.setTextColor(color(if(selected) "#FFFFFF" else "#23372A"))
        button.textSize = if (button.text.length > 2) 22f else 14f
        button.isSelected = selected
    }
    private fun styleButton(button: Button) {
        button.backgroundTintList = null
        button.background = ripple("#243A2D", "#45614B")
        button.setTextColor(color("#E5F1F0"))
        button.textSize = 14f
        button.setTypeface(android.graphics.Typeface.DEFAULT, android.graphics.Typeface.BOLD)
        button.isAllCaps = false
        button.layoutParams = LinearLayout.LayoutParams(-1,dp(50))
        button.minHeight = dp(48)
    }
    private fun modeStyle(button: Button, selected: Boolean) {
        button.backgroundTintList = null
        button.background = ripple(if(selected) "#243A2D" else "#F0F3E9", if(selected) "#243A2D" else "#BBC5B3", 10, !selected)
        button.setTextColor(color(if(selected) "#FFFFFF" else "#23372A"))
        button.isSelected = selected
        button.textSize = 13f
    }
    private fun tapFeedback(view: View) {
        view.animate().cancel()
        view.scaleX = 0.96f; view.scaleY = 0.96f
        view.animate().scaleX(1f).scaleY(1f).setDuration(150L).start()
    }
    private fun heading(value: String) = TextView(this).apply {
        text = localized(value); textSize = 12f; setTypeface(android.graphics.Typeface.DEFAULT, android.graphics.Typeface.BOLD)
        setTextColor(color("#4B5F4D"))
    }
    private fun resultPane(title: TextView, body: TextView, scroll: ScrollView, placeholder: String): LinearLayout =
        LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = rounded("#FFFFFF", "#CAD5C5", 12)
            setPadding(dp(12),dp(10),dp(12),dp(10))
            addView(title, LinearLayout.LayoutParams(-1,-2))
            body.text = localized(placeholder)
            body.textSize = 16f
            body.setTextColor(color("#7A8A7C"))
            body.setPadding(0,dp(7),0,0)
            body.setTextIsSelectable(true)
            scroll.isFillViewport = true
            scroll.addView(body, FrameLayout.LayoutParams(-1,-2))
            addView(scroll, LinearLayout.LayoutParams(-1,0,1f))
        }
    private fun adapter(items: List<String>) = object : ArrayAdapter<String>(this, android.R.layout.simple_spinner_dropdown_item, items) {
        override fun getView(position: Int, convertView: View?, parent: ViewGroup): View = super.getView(position, convertView, parent).apply {
            (this as TextView).apply { text = "${getItem(position)}   ▾"; setTextColor(color("#23372A")); setBackgroundColor(Color.TRANSPARENT); textSize = 16f; setPadding(dp(10),0,dp(10),0); gravity = Gravity.CENTER_VERTICAL }
        }
        override fun getDropDownView(position: Int, convertView: View?, parent: ViewGroup): View = super.getDropDownView(position, convertView, parent).apply { (this as TextView).setTextColor(color("#23372A")); setBackgroundColor(color("#FAF9F1")) }
    }
    private fun showScreen(screen: View) {
        root.removeAllViews()
        root.addView(screen, FrameLayout.LayoutParams(-1, -1))
        root.requestApplyInsets()
    }
    private fun configureSafeArea() {
        // Android 15 enforces edge-to-edge for target SDK 35. Reserve actual
        // system bar and cutout insets on a single, persistent root.
        root = FrameLayout(this).apply { setBackgroundColor(color("#FAF9F1")) }
        if (Build.VERSION.SDK_INT >= 30) {
            window.setDecorFitsSystemWindows(false)
            root.setOnApplyWindowInsetsListener { view, insets ->
                val safe = insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
                view.setPadding(safe.left, safe.top, safe.right, safe.bottom)
                WindowInsets.CONSUMED
            }
        }
        setContentView(root)
        root.requestApplyInsets()
    }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        actionBar?.hide()
        window.statusBarColor = color("#FAF9F1")
        window.navigationBarColor = color("#FAF9F1")
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR or View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
        speech = LocalSpeech(this)
        meetingAudio = MeetingAudio(this)
        translation = LocalTranslation()
        configureSafeArea()
        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16),dp(14),dp(16),dp(12))
            setBackgroundColor(color("#FAF9F1"))
        }
        lateinit var welcomeScreen: ScrollView
        val header = FrameLayout(this)
        header.addView(brandLogo(58), FrameLayout.LayoutParams(-1,dp(58)))
        val back = Button(this).apply {
            text = "‹"; contentDescription = "Volver"; styleButton(this); textSize = 26f
            minWidth = 0; minimumWidth = 0; setPadding(0,0,0,0)
            background = ripple("#FAF9F1","#BBC5B3",12,true); setTextColor(color("#23372A"))
        }
        header.addView(back, FrameLayout.LayoutParams(dp(44),dp(44),Gravity.START or Gravity.CENTER_VERTICAL))
        panel.addView(header, LinearLayout.LayoutParams(-1,dp(58)).apply { bottomMargin = dp(12) })
        val modeNames = listOf("Discurso", "Conversación", "Reunión")
        val modeDescriptions = listOf("Escucha y traduce en una dirección.", "Alterna entre los idiomas de la conversación.", "Usa el dispositivo de audio conectado.")
        var mode = "Discurso"
        val modeButtons = mutableListOf<Button>()
        val modeRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        panel.addView(modeRow, LinearLayout.LayoutParams(-1,dp(54)).apply { bottomMargin = dp(8) })
        val modeHint = TextView(this).apply { textSize = 13f; setTextColor(color("#4B5F4D")); minHeight = dp(32) }
        panel.addView(modeHint)
        val directionLabel = heading("Traducir")
        panel.addView(directionLabel, LinearLayout.LayoutParams(-1,-2).apply { topMargin = dp(7); bottomMargin = dp(5) })
        direction = Spinner(this, Spinner.MODE_DROPDOWN).apply {
            adapter = this@MainActivity.adapter(pairs.map { (a,b) -> "${languageNames[a]} → ${languageNames[b]}" })
            background = rounded("#FFFFFF","#CAD5C5",10)
            contentDescription = localized("Traducir")
            setPadding(dp(8),0,dp(8),0)
        }
        // Native dropdown remains a single control; the selected row carries a visible arrow.
        panel.addView(direction, LinearLayout.LayoutParams(-1,dp(48)).apply { bottomMargin = dp(10) })
        val action = Button(this).apply { styleButton(this) }
        panel.addView(action, LinearLayout.LayoutParams(-1,dp(52)).apply { bottomMargin = dp(8) })
        val statusRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        val stateDot = View(this)
        statusRow.addView(stateDot, LinearLayout.LayoutParams(dp(10),dp(10)).apply { rightMargin = dp(8) })
        status = TextView(this).apply { textSize = 13f; setTextColor(color("#4B5F4D")); accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE }
        statusRow.addView(status,LinearLayout.LayoutParams(0,-2,1f))
        panel.addView(statusRow,LinearLayout.LayoutParams(-1,-2).apply { bottomMargin = dp(12) })
        val originalHeader = heading("Lo que se escucha")
        val translationHeader = heading("Traducción")
        originalTranscript = TextView(this)
        translatedTranscript = TextView(this)
        val originalScroll = ScrollView(this)
        val translatedScroll = ScrollView(this)
        panel.addView(resultPane(originalHeader, originalTranscript, originalScroll, "Esperando voz…"), LinearLayout.LayoutParams(-1,0,1f).apply { bottomMargin = dp(10) })
        panel.addView(resultPane(translationHeader, translatedTranscript, translatedScroll, "Esperando traducción…"), LinearLayout.LayoutParams(-1,0,1f))
        var hasOriginal = false
        var hasTranslation = false
        var statusKey = "Preparando modelos locales"
        fun showStatus(key: String, detail: String = "") {
            statusKey = key
            status.text = localized(key) + detail
            stateDot.background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(color(when {
                    key == "Escuchando" || key == "Traducción lista" -> "#4C8560"
                    key == "Traduciendo" || key == "Preparando modelos locales" -> "#A28A48"
                    key == "Reconocimiento" || key == "Error modelos" || key == "Voz local no disponible" || key == "Permiso de micrófono denegado" -> "#AE5B4D"
                    else -> "#8B9C89"
                }))
            }
        }
        fun updateAction() {
            val busy = requested || active
            action.text = localized(if (busy) "Detener" else "Iniciar")
            action.contentDescription = action.text
            action.background = if (busy) ripple("#F0F3E9","#314D34",12,true) else ripple("#243A2D","#45614B",12)
            action.setTextColor(color(if (busy) "#243A2D" else "#FFFFFF"))
            direction.isEnabled = !busy
        }
        fun refreshMode() {
            modeButtons.forEachIndexed { index, btn ->
                btn.text = localized(modeNames[index])
                modeStyle(btn, mode == modeNames[index])
            }
            modeHint.text = localized(modeDescriptions[modeNames.indexOf(mode)])
        }
        fun stopSession() {
            requested = false; sessionId++; active = false
            speech.stop(); meetingAudio.stop()
            showStatus("Detenido")
            updateAction()
        }
        for ((index,name) in modeNames.withIndex()) {
            val button = Button(this).apply {
                styleButton(this)
                text = localized(name)
                minWidth = 0; minimumWidth = 0
                setPadding(dp(4),0,dp(4),0)
                maxLines = 2
                setOnClickListener {
                    tapFeedback(this)
                    if (mode != name) {
                        if (active || requested) stopSession()
                        mode = name
                        refreshMode()
                    }
                }
            }
            modeButtons.add(button)
            modeRow.addView(button, LinearLayout.LayoutParams(0,-1,1f).apply { if (index != 2) rightMargin = dp(6) })
        }
        refreshMode(); updateAction(); showStatus("Preparando modelos locales")

        val welcome = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.TOP or Gravity.CENTER_HORIZONTAL
            setPadding(dp(24),dp(18),dp(24),dp(20))
            setBackgroundColor(color("#FAF9F1"))
        }
        val welcomeBar = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER }
        val languageHint = heading("Idioma de interfaz").apply { gravity = Gravity.CENTER }
        welcome.addView(languageHint, LinearLayout.LayoutParams(-1,-2).apply { bottomMargin = dp(8) })
        welcome.addView(welcomeBar, LinearLayout.LayoutParams(-1,dp(48)))
        welcome.addView(brandLogo(114).apply { (layoutParams as LinearLayout.LayoutParams).topMargin = dp(22) })
        val headline = TextView(this).apply {
            text = localized("HABLA.\nCOMUNICA.\nCONECTA."); textSize = 36f; setLineSpacing(0f,0.98f)
            typeface = android.graphics.Typeface.SERIF; gravity = Gravity.CENTER
            setTextColor(color("#23372A")); setPadding(0,dp(12),0,dp(14))
        }
        welcome.addView(View(this), LinearLayout.LayoutParams(1,0,1f))
        welcome.addView(headline)
        val description = TextView(this).apply {
            text = localized("Comunícate en tu idioma. Escucha y traduce conversaciones, discursos y reuniones.")
            textSize = 16f; setLineSpacing(dp(4).toFloat(),1f); gravity = Gravity.CENTER; setTextColor(color("#4B5F4D"))
            setPadding(0,0,0,dp(12))
        }
        welcome.addView(description)
        welcome.addView(View(this), LinearLayout.LayoutParams(1,0,1f))
        val begin = Button(this).apply {
            text = localized("Comenzar  →"); styleButton(this)
            val leaf = android.graphics.drawable.BitmapDrawable(resources, brandBitmap("leaf-texture.jpg")).apply {
                gravity = Gravity.FILL; setColorFilter(0x66203816, android.graphics.PorterDuff.Mode.SRC_OVER)
            }
            background = RippleDrawable(ColorStateList.valueOf(0x44FFFFFF),leaf,null)
            setOnClickListener { tapFeedback(this); showScreen(panel) }
            textSize = 16f; setTextColor(Color.WHITE)
            outlineProvider = object : android.view.ViewOutlineProvider() {
                override fun getOutline(view: View, outline: android.graphics.Outline) { outline.setRoundRect(0,0,view.width,view.height,dp(16).toFloat()) }
            }
            clipToOutline = true
        }
        welcome.addView(begin, LinearLayout.LayoutParams(-1,dp(58)))
        val marks = listOf("ES","EN","🇵🇪","🇸🇻","🇭🇹")
        for ((index, mark) in marks.withIndex()) {
            welcomeBar.addView(Button(this).apply {
                text = mark; contentDescription = languageNames[index]
                styleButton(this); languageStyle(this,index == uiLanguage)
                minWidth = 0; minimumWidth = 0; setPadding(0,0,0,0)
                setOnClickListener {
                    tapFeedback(this)
                    uiLanguage = index
                    for (i in marks.indices) languageStyle(welcomeBar.getChildAt(i) as Button, i == uiLanguage)
                    headline.text = localized("HABLA.\nCOMUNICA.\nCONECTA.")
                    begin.text = localized("Comenzar  →")
                    description.text = localized("Comunícate en tu idioma. Escucha y traduce conversaciones, discursos y reuniones.")
                    languageHint.text = localized("Idioma de interfaz")
                    directionLabel.text = localized("Traducir")
                    originalHeader.text = localized("Lo que se escucha")
                    translationHeader.text = localized("Traducción")
                    if (!hasOriginal) originalTranscript.text = localized("Esperando voz…")
                    if (!hasTranslation) translatedTranscript.text = localized("Esperando traducción…")
                    refreshMode(); updateAction(); showStatus(statusKey)
                }
            }, LinearLayout.LayoutParams(0,-1,1f).apply { if(index != marks.lastIndex) rightMargin = dp(6) })
        }
        welcomeScreen = ScrollView(this).apply { isFillViewport = true; addView(welcome) }
        back.setOnClickListener {
            tapFeedback(back)
            if (active || requested) stopSession()
            showScreen(welcomeScreen)
        }
        showScreen(welcomeScreen)
        direction.onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener {
            override fun onItemSelected(p: android.widget.AdapterView<*>?, v: View?, position: Int, id: Long) {
                if (active || requested) stopSession()
            }
            override fun onNothingSelected(p: android.widget.AdapterView<*>?) {}
        }
        speech.initializeVoice { ok -> runOnUiThread { if (!ok && active) showStatus("Voz local no disponible") } }
        var preparing = false
        fun prepareModels() {
            if (preparing) return
            preparing = true
            showStatus("Preparando modelos locales")
            translation.prepare({
                preparing = false; ready = true
                showStatus("Modelos preparados")
                if (requested) { requested = false; updateAction(); action.performClick() }
            }, {
                preparing = false; requested = false; updateAction()
                showStatus("Error modelos",": "+it.message+". "+localized("Pulsa Iniciar para reintentar."))
            })
        }
        prepareModels()
        pendingStart = { action.performClick() }
        action.setOnClickListener {
            tapFeedback(action)
            if (active || requested) { stopSession(); return@setOnClickListener }
            if (direction.selectedItemPosition !in 0..1) { showStatus("Traducción no disponible por el momento"); return@setOnClickListener }
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO),1); return@setOnClickListener
            }
            if (!ready) { requested = true; updateAction(); prepareModels(); showStatus("Preparando modelos locales"); return@setOnClickListener }
            val source = if (direction.selectedItemPosition == 0) "es" else "en"
            try {
                if (mode == "Reunión" && !meetingAudio.start()) { showStatus("Conecta un dispositivo de audio para reunión"); return@setOnClickListener }
                active = true
                updateAction()
                val currentSession = ++sessionId
                showStatus("Preparando modelos locales")
                speech.listen(source, mode != "Discurso", { original, detected ->
                    if (active && currentSession == sessionId) {
                        if (!hasOriginal) { originalTranscript.text = ""; originalTranscript.setTextColor(color("#23372A")); hasOriginal = true }
                        originalTranscript.append(original + "\n\n")
                        originalScroll.post { originalScroll.fullScroll(View.FOCUS_DOWN) }
                        showStatus("Traduciendo")
                        val target = if (mode != "Discurso") (if (detected == "es") "en" else "es") else (if (source == "es") "en" else "es")
                        val deliver: (String) -> Unit = { translated ->
                            if (active && currentSession == sessionId) {
                                if (!hasTranslation) { translatedTranscript.text = ""; translatedTranscript.setTextColor(color("#23372A")); hasTranslation = true }
                                translatedTranscript.append(translated + "\n\n")
                                translatedScroll.post { translatedScroll.fullScroll(View.FOCUS_DOWN) }
                                showStatus("Traducción lista")
                                val voice = speech.voices(target).firstOrNull()
                                if (voice != null && speech.selectVoice(voice)) {
                                    if (speech.speak(translated) == android.speech.tts.TextToSpeech.ERROR) showStatus("Voz local no disponible")
                                } else showStatus("Voz local no disponible")
                            }
                        }
                        if (detected == target) deliver(original) else translation.translate(original,detected,deliver,{ if (active && currentSession == sessionId) showStatus("Error modelos",": "+it.message) })
                    }
                }, { code ->
                    if (currentSession == sessionId) {
                        active = false; meetingAudio.stop(); updateAction()
                        showStatus("Reconocimiento",": "+recognitionMessage(code)+". "+localized("Pulsa Iniciar para reintentar."))
                    }
                }, { if (active && currentSession == sessionId) showStatus("Escuchando") })
            } catch (e: Exception) {
                active = false; meetingAudio.stop(); speech.stop(); updateAction()
                showStatus("Reconocimiento",": "+(e.message ?: ""))
            }
        }
    }
    private fun recognitionMessage(code: Int): String = when (code) {
        android.speech.SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE -> if (uiLanguage == 0) "Modelo de voz local no disponible; instala el idioma en el servicio de reconocimiento de Android" else "Offline speech model unavailable; install the language in Android speech recognition"
        android.speech.SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS -> localized("Permiso de micrófono denegado")
        android.speech.SpeechRecognizer.ERROR_RECOGNIZER_BUSY -> if (uiLanguage == 0) "Micrófono ocupado; vuelve a intentar" else "Microphone busy; retry"
        else -> "Android speech error $code"
    }
    override fun onDestroy() { active = false; meetingAudio.stop(); speech.close(); translation.close(); super.onDestroy() }
}
