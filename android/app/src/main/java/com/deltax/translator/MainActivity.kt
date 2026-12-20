package com.deltax.translator
import android.app.Activity
import android.os.Bundle
import android.Manifest
import android.content.pm.PackageManager
import android.widget.*
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.view.View
import android.view.ViewGroup
import android.view.WindowInsets
import android.os.Build

class MainActivity : Activity() {
    private lateinit var speech: LocalSpeech
    private lateinit var translation: LocalTranslation
    private lateinit var status: TextView
    private lateinit var voices: Spinner
    private lateinit var direction: Spinner
    private lateinit var transcript: TextView
    private lateinit var meetingAudio: MeetingAudio
    private lateinit var root: FrameLayout
    private var voiceIds: List<String> = emptyList()
    private var uiLanguage = 0
    private val languageNames = listOf("Español", "English", "Runasimi", "Náhuat", "Kreyòl ayisyen")
    private val pairs = listOf(0 to 1, 1 to 0) + (0..4).flatMap { a -> (0..4).filter { b -> a != b && (a < 2 || b < 2) && !(a < 2 && b < 2) }.map { b -> a to b } }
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
        listOf("Reconocimiento", "Recognition", "Riqsiy", "Ishmati", "Rekonesans")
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
    private fun languageStyle(button: Button, selected: Boolean) {
        button.background = GradientDrawable().apply { setColor(color(if(selected) "#314D34" else "#FAF9F1")); setStroke(dp(1),color("#BBC5B3")); cornerRadius = dp(16).toFloat() }
        button.setTextColor(color(if(selected) "#FFFFFF" else "#23372A"))
        button.textSize = 13f
    }
    private fun styleButton(button: Button) {
        button.backgroundTintList = null
        button.background = GradientDrawable().apply { setColor(color("#243A2D")); setStroke(dp(1), color("#45614B")); cornerRadius = dp(9).toFloat() }
        button.setTextColor(color("#E5F1F0"))
        button.textSize = 13f
        button.setTypeface(android.graphics.Typeface.DEFAULT, android.graphics.Typeface.BOLD)
        button.isAllCaps = false
        button.layoutParams = LinearLayout.LayoutParams(-1,-2).apply { bottomMargin = (8 * resources.displayMetrics.density).toInt() }
        button.minHeight = (48 * resources.displayMetrics.density).toInt()
    }
    private fun adapter(items: List<String>) = object : ArrayAdapter<String>(this, android.R.layout.simple_spinner_dropdown_item, items) {
        override fun getView(position: Int, convertView: View?, parent: ViewGroup): View = super.getView(position, convertView, parent).apply { (this as TextView).setTextColor(color("#23372A")); setBackgroundColor(color("#FAF9F1")) }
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
        val panel = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(12),dp(12),dp(12),dp(12)); setBackgroundColor(color("#FAF9F1")) }
        panel.addView(brandLogo(54))
        val labels = mutableListOf<Pair<TextView,String>>()
        val languageBar = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = android.view.Gravity.END }
        panel.addView(languageBar, 0)
        var mode = "Discurso"
        val modeStatus = TextView(this).apply { text = "Discurso"; setTextColor(color("#4B5F4D")) }
        for (name in listOf("Discurso", "Conversación", "Reunión")) {
            panel.addView(Button(this).apply {
                text = name
                labels.add(this to name)
                styleButton(this)
                setOnClickListener {
                    requested = false; sessionId++
                    active = false
                    speech.stop()
                    meetingAudio.stop()
                    mode = name
                    modeStatus.text = localized(name)
                    status.text = localized("Detenido")
                    direction.visibility = View.VISIBLE
                }
            })
        }
        panel.addView(modeStatus)
        status = TextView(this).apply { text = "Preparando modelos locales"; setTextColor(color("#4B5F4D")) }; panel.addView(status)
        direction = Spinner(this); direction.adapter = adapter(pairs.map { (a,b) -> "${languageNames[a]} → ${languageNames[b]}" }); panel.addView(direction)
        voices = Spinner(this); panel.addView(voices)
        transcript = TextView(this).apply { setTextColor(color("#23372A")); setBackgroundColor(color("#FAF9F1")); textSize = 18f; setPadding(16,16,16,16) }
        val start = Button(this).apply { text = "Iniciar"; labels.add(this to "Iniciar"); styleButton(this) }; panel.addView(start)
        panel.addView(Button(this).apply { text = "Detener"; labels.add(this to "Detener"); styleButton(this); setOnClickListener { requested = false; sessionId++; active = false; speech.stop(); meetingAudio.stop(); status.text = localized("Detenido") } })
        panel.addView(ScrollView(this).apply { addView(transcript) }, LinearLayout.LayoutParams(-1,0,1f))
        for (lang in listOf("ES","EN","QU","NA","HT")) {
            languageBar.addView(Button(this).apply {
                text = lang
                styleButton(this)
                languageStyle(this, lang == "ES")
                layoutParams = LinearLayout.LayoutParams(0,-2,1f); minWidth = 0; minimumWidth = 0; setPadding(0,0,0,0)
                setOnClickListener {
                    uiLanguage = listOf("ES","EN","QU","NA","HT").indexOf(lang)
                    for (i in 0 until languageBar.childCount) languageStyle(languageBar.getChildAt(i) as Button, i == uiLanguage)
                    labels.forEach { (view, original) -> view.text = localized(original) }
                    val current = status.text.toString()
                    status.text = localized(current)
                    modeStatus.text = localized(mode)
                }
            })
        }
        val welcome = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = android.view.Gravity.TOP or android.view.Gravity.CENTER_HORIZONTAL
            setPadding(dp(24),dp(16),dp(24),dp(24))
            setBackgroundColor(color("#FAF9F1"))
        }
        val welcomeBar = LinearLayout(this).apply { gravity = android.view.Gravity.CENTER_VERTICAL; orientation = LinearLayout.HORIZONTAL; addView(TextView(this@MainActivity).apply { text = "TRANSLATOR"; letterSpacing = 0.12f; textSize = 14f; setTextColor(color("#23372A")) }, LinearLayout.LayoutParams(0,-2,1.5f)) }
        welcome.addView(welcomeBar, LinearLayout.LayoutParams(-1,-2))
        welcome.addView(brandLogo(114).apply { (layoutParams as LinearLayout.LayoutParams).topMargin = dp(18) })
        val headline = TextView(this).apply { text = "HABLA.\nCOMUNICA.\nCONECTA."; textSize = 37f; setLineSpacing(0f,0.98f); typeface = android.graphics.Typeface.SERIF; gravity = android.view.Gravity.CENTER; setTextColor(color("#23372A")); setPadding(0,24,0,24) }
        welcome.addView(View(this), LinearLayout.LayoutParams(1,0,1f))
        welcome.addView(headline)
        val description = TextView(this).apply { text = "Comunícate en tu idioma. Escucha y traduce conversaciones, discursos y reuniones."; textSize = 16f; setLineSpacing(dp(4).toFloat(),1f); gravity = android.view.Gravity.CENTER; setTextColor(color("#4B5F4D")); setPadding(0,0,0,24) }
        welcome.addView(description)
        welcome.addView(View(this), LinearLayout.LayoutParams(1,0,1f))
        val begin = Button(this).apply { text = "Comenzar  →"; styleButton(this); background = android.graphics.drawable.BitmapDrawable(resources, brandBitmap("leaf-texture.jpg")).apply { gravity = android.view.Gravity.FILL; setColorFilter(0x66203816, android.graphics.PorterDuff.Mode.SRC_OVER) }; setOnClickListener { showScreen(panel) } }
        begin.textSize = 16f; begin.setTextColor(Color.WHITE)
        begin.outlineProvider = object : android.view.ViewOutlineProvider() { override fun getOutline(view: View, outline: android.graphics.Outline) { outline.setRoundRect(0,0,view.width,view.height,dp(16).toFloat()) } }; begin.clipToOutline = true
        welcome.addView(begin, LinearLayout.LayoutParams(-1,dp(60)))
        val footer = TextView(this).apply { text = "Español · English · Traducción por voz"; gravity = android.view.Gravity.CENTER; setTextColor(color("#4B5F4D")); textSize = 11f; setPadding(0,dp(12),0,0) }; welcome.addView(footer)
        for (lang in listOf("ES","EN","QU","NA","HT")) {
            welcomeBar.addView(Button(this).apply {
                text = lang
                styleButton(this)
                languageStyle(this, lang == "ES")
                layoutParams = LinearLayout.LayoutParams(0,-2,1f); minWidth = 0; minimumWidth = 0; setPadding(0,0,0,0)
                setOnClickListener {
                    languageBar.getChildAt(listOf("ES","EN","QU","NA","HT").indexOf(lang)).performClick()
                    for (i in 1..5) { val b = welcomeBar.getChildAt(i) as? Button ?: continue; languageStyle(b, b.text == lang) }
                    headline.text = localized("HABLA.\nCOMUNICA.\nCONECTA.")
                    begin.text = localized("Comenzar  →")
                    description.text = localized("Comunícate en tu idioma. Escucha y traduce conversaciones, discursos y reuniones.")
                    footer.text = localized("Español · English · Traducción por voz")
                }
            })
        }
        showScreen(ScrollView(this).apply { isFillViewport = true; addView(welcome) })
        fun refreshVoices() {
            voiceIds = if (direction.selectedItemPosition in 0..1) speech.voices(if (direction.selectedItemPosition == 0) "en" else "es") else emptyList()
            val labels = voiceIds.mapIndexed { index, id -> speech.voiceLabel(id, index + 1, listOf("es", "en", "qu", "nah", "ht")[uiLanguage]) }
            voices.adapter = adapter(labels)
        }
        direction.onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener {
            override fun onItemSelected(p: android.widget.AdapterView<*>?, v: android.view.View?, position: Int, id: Long) { requested = false; sessionId++; active = false; speech.stop(); meetingAudio.stop(); refreshVoices(); if (position > 1) status.text = localized("Traducción no disponible por el momento") }
            override fun onNothingSelected(p: android.widget.AdapterView<*>?) {}
        }
        speech.initializeVoice { ok -> runOnUiThread { if(ok) refreshVoices() else status.text = localized("Voz local no disponible") } }
        var preparing = false
        fun prepareModels() {
            if (preparing) return
            preparing = true
            status.text = localized("Preparando modelos locales")
            translation.prepare({ preparing = false; ready = true; status.text = localized("Modelos preparados"); if(requested) start.performClick() }, { preparing = false; requested = false; status.text = localized("Error modelos")+": "+it.message+". "+localized("Pulsa Iniciar para reintentar.") })
        }
        prepareModels()
        pendingStart = { start.performClick() }
        start.setOnClickListener {
            if (direction.selectedItemPosition !in 0..1) { status.text = localized("Traducción no disponible por el momento"); return@setOnClickListener }

            if(checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) { requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO),1); return@setOnClickListener }
            if(!ready) { requested = true; prepareModels(); status.text = localized("Preparando modelos locales"); return@setOnClickListener }
            requested = false
            if(active) return@setOnClickListener
            if(voices.selectedItem == null) refreshVoices()
            voiceIds.getOrNull(voices.selectedItemPosition)?.let { speech.selectVoice(it) }
            val source = if(direction.selectedItemPosition == 0) "es" else "en"
            try {
                if (mode == "Reunión" && !meetingAudio.start()) { status.text = localized("Conecta un dispositivo de audio para reunión"); return@setOnClickListener }
                active = true
                val currentSession = ++sessionId
                status.text = localized("Preparando modelos locales")
                speech.listen(source, mode != "Discurso", { original, detected ->
                    val target = if (mode != "Discurso") (if (detected == "es") "en" else "es") else (if (source == "es") "en" else "es")
                    val deliver: (String) -> Unit = { translated ->
                        if (active && currentSession == sessionId) {
                            val selected = voiceIds.getOrNull(voices.selectedItemPosition)
                            val available = speech.voices(target)
                            val voice = if (selected in available) selected else available.firstOrNull()
                            transcript.append(original+"\n"+translated+"\n\n")
                            if (voice != null && speech.selectVoice(voice)) {
                                if (speech.speak(translated) == android.speech.tts.TextToSpeech.ERROR) status.text = localized("Voz local no disponible")
                            } else status.text = localized("Voz local no disponible")
                        }
                    }
                    if (detected == target) deliver(original) else translation.translate(original,detected,deliver,{ if (active && currentSession == sessionId) status.text = localized("Error modelos")+": "+it.message })
                }, { code ->
                    if (currentSession == sessionId) {
                        active = false
                        meetingAudio.stop()
                        status.text = localized("Reconocimiento")+": "+recognitionMessage(code)+". "+localized("Pulsa Iniciar para reintentar.")
                    }
                }, { if (active && currentSession == sessionId) status.text = localized("Escuchando") })
            } catch(e: Exception) { active = false; meetingAudio.stop(); speech.stop(); status.text = e.message ?: localized("Reconocimiento") }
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
