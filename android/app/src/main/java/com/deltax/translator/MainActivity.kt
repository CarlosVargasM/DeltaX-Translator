package com.deltax.translator
import android.app.Activity
import android.app.AlertDialog
import android.media.AudioManager
import android.media.MediaRouter2
import android.content.Context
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
        listOf("Escucha y traduce en una dirección.", "Listen and translate in one direction.", "Uyariy hinaspa tikray.", "Xikaki wan xikpataka.", "Koute epi tradui nan yon direksyon."),
        listOf("Alterna entre los idiomas de la conversación.", "Switch between the conversation languages.", "Rimanakuypa simikunata tikray.", "Xikpataka tajtaketzalis.", "Altène ant lang konvèsasyon an."),
        listOf("Usa el dispositivo de audio conectado.", "Use the connected audio device.", "Tinkisqa uyariy llamkanata llamkachiy.", "Xiktekipanu audio.", "Sèvi ak aparèy odyo ki konekte a."),
        listOf("Idioma inicial", "Starting language", "Qallariy simi", "Tajtul pal pewa", "Lang kòmansman"),
        listOf("Voz de salida", "Output voice", "Lluqsimuq kunka", "Tajtaketzalis", "Vwa sòti"),
        listOf("Automática", "Automatic", "Kikinmanta", "Selti", "Otomatik"),
        listOf("Probar voz", "Test voice", "Kunkata malliy", "Xikaki tajtul", "Teste vwa"),
        listOf("Salida de audio", "Audio output", "Uyariypa lluqsiynin", "Audio pal taki", "Sòti odyo"),
        listOf("Dispositivo de salida", "Output device", "Lluqsimuq llamkana", "Audio pal kisa", "Aparèy sòti"),
        listOf("Volumen", "Volume", "Kunka kallpa", "Tajtul chikawak", "Volim"),
        listOf("Reproducir automáticamente", "Play automatically", "Kikinmanta uyarichiy", "Selti takaki", "Jwe otomatikman"),
        listOf("Reproducir", "Play", "Uyarichiy", "Xikaki", "Jwe"),
        listOf("Reproduciendo", "Playing", "Uyarichkan", "Takaki", "Ap jwe"),
        listOf("Iniciar discurso", "Start speech", "Rimayta qallariy", "Pewa tajtul", "Kòmanse diskou"),
        listOf("Iniciar conversación", "Start conversation", "Rimanakuyta qallariy", "Pewa mujmusta", "Kòmanse konvèsasyon"),
        listOf("Iniciar reunión", "Start meeting", "Tantanakuyta qallariy", "Pewa nechikulis", "Kòmanse reyinyon"),
        listOf("Intervenciones", "Contributions", "Rimaykuna", "Tajtaketzalis", "Entèvansyon"),
        listOf("Hora", "Time", "Pacha", "Tunal", "Lè"),
        listOf("Original / Traducción", "Original / Translation", "Rimay / Tikray", "Tajtul / Pataka", "Orijinal / Tradiksyon"),
        listOf("Esperando intervenciones…", "Waiting for contributions…", "Rimaykunata suyachkan…", "Tikchixtuk tajtul…", "Ap tann entèvansyon…"),
        listOf("Entrada y salida", "Input and output", "Yaykuy lluqsiy", "Kalaki wan kisa", "Antre ak sòti"),
        listOf("Dispositivo de reunión", "Meeting audio device", "Tantanakuypaq uyariy", "Audio pal nechikulis", "Aparèy odyo reyinyon"),
        listOf("Cancelar", "Cancel", "Saqiy", "Muketza", "Anile"),
        listOf("No hay un dispositivo disponible", "No device available", "Llamkana mana kanchu", "Inte kan audio", "Pa gen aparèy disponib")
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
        var mode = "Discurso"
        val modeButtons = mutableListOf<Button>()
        val modeRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        panel.addView(modeRow, LinearLayout.LayoutParams(-1,dp(54)).apply { bottomMargin = dp(8) })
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
        val audioManager = getSystemService(Context.AUDIO_SERVICE) as AudioManager
        val audioBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; background = rounded("#F0F3E9","#CAD5C5",12); setPadding(dp(10),dp(8),dp(10),dp(7)) }
        panel.addView(audioBox, LinearLayout.LayoutParams(-1,-2).apply { bottomMargin = dp(10) })
        val audioHeader = heading("Salida de audio")
        audioBox.addView(audioHeader, LinearLayout.LayoutParams(-1,-2).apply { bottomMargin = dp(6) })
        fun smallButton(label: String) = Button(this).apply {
            text = label; styleButton(this); background = ripple("#FFFFFF","#BBC5B3",9,true)
            setTextColor(color("#23372A")); textSize = 12f; minWidth = 0; minimumWidth = 0
            minHeight = dp(40); minimumHeight = dp(40); setPadding(dp(5),0,dp(5),0); maxLines = 2
        }
        val voiceRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; isBaselineAligned = false }
        val voiceButton = smallButton(localized("Voz de salida"))
        val previewButton = smallButton(localized("Probar voz"))
        voiceRow.addView(voiceButton, LinearLayout.LayoutParams(0,dp(44),1.8f).apply { rightMargin = dp(6) })
        voiceRow.addView(previewButton, LinearLayout.LayoutParams(0,dp(44),1f))
        audioBox.addView(voiceRow)
        val routeRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; isBaselineAligned = false }
        val routeButton = smallButton(localized("Dispositivo de salida"))
        val volumeButton = smallButton(localized("Volumen"))
        routeRow.addView(routeButton, LinearLayout.LayoutParams(0,dp(44),1.8f).apply { rightMargin = dp(6) })
        routeRow.addView(volumeButton, LinearLayout.LayoutParams(0,dp(44),1f))
        audioBox.addView(routeRow, LinearLayout.LayoutParams(-1,-2).apply { topMargin = dp(5) })
        val autoPlayback = Switch(this).apply {
            text = localized("Reproducir automáticamente"); isChecked = true; textSize = 13f
            setTextColor(color("#23372A")); minHeight = dp(36); setPadding(0,0,dp(4),0)
            thumbTintList = ColorStateList(arrayOf(intArrayOf(android.R.attr.state_checked),intArrayOf()),intArrayOf(color("#314D34"),color("#AAB4A7")))
            trackTintList = ColorStateList(arrayOf(intArrayOf(android.R.attr.state_checked),intArrayOf()),intArrayOf(color("#B5CBB2"),color("#D4DBD0")))
        }
        audioBox.addView(autoPlayback, LinearLayout.LayoutParams(-1,-2).apply { topMargin = dp(3) })
        val action = Button(this).apply { styleButton(this) }
        panel.addView(action, LinearLayout.LayoutParams(-1,dp(52)).apply { bottomMargin = dp(8) })
        val statusRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        val stateDot = View(this)
        statusRow.addView(stateDot, LinearLayout.LayoutParams(dp(10),dp(10)).apply { rightMargin = dp(8) })
        status = TextView(this).apply { textSize = 13f; setTextColor(color("#4B5F4D")); accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE }
        statusRow.addView(status,LinearLayout.LayoutParams(0,-2,1f))
        panel.addView(statusRow,LinearLayout.LayoutParams(-1,-2).apply { bottomMargin = dp(10) })
        val resultsHost = FrameLayout(this)
        panel.addView(resultsHost, LinearLayout.LayoutParams(-1,0,1f))
        val speechLayout = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val originalHeader = heading("Lo que se escucha")
        val translationHeader = heading("Traducción")
        originalTranscript = TextView(this)
        translatedTranscript = TextView(this)
        val originalScroll = ScrollView(this)
        val translatedScroll = ScrollView(this)
        val originalPane = resultPane(originalHeader, originalTranscript, originalScroll, "Esperando voz…")
        speechLayout.addView(originalPane, LinearLayout.LayoutParams(-1,0,1f).apply { bottomMargin = dp(8) })
        val translationPane = resultPane(translationHeader, translatedTranscript, translatedScroll, "Esperando traducción…").apply {
            background = rounded("#E7F0E5","#B5CBB2",12)
        }
        translatedTranscript.textSize = 18f
        val replayButton = smallButton("🔊 "+localized("Reproducir")).apply { isEnabled = false; alpha = 0.55f }
        translationPane.addView(replayButton, LinearLayout.LayoutParams(-1,dp(42)).apply { topMargin = dp(7) })
        speechLayout.addView(translationPane, LinearLayout.LayoutParams(-1,0,1.7f))

        val conversationScroll = ScrollView(this).apply { isFillViewport = true }
        val conversationLog = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(0,dp(4),0,dp(8)) }
        conversationScroll.addView(conversationLog, FrameLayout.LayoutParams(-1,-2))
        fun languageName(code: String) = if (code == "es") "Español" else "English"
        fun textView(value: String, size: Float, ink: String = "#23372A") = TextView(this).apply {
            text = value; textSize = size; setTextColor(color(ink)); setTextIsSelectable(true)
        }
        fun conversationBubble(source: String, original: String, target: String? = null): Pair<FrameLayout,TextView> {
            val left = source == "es"
            val row = FrameLayout(this)
            val card = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL; background = rounded(if (left) "#FFFFFF" else "#E7F0E5",if (left) "#CAD5C5" else "#B5CBB2",14)
                setPadding(dp(12),dp(10),dp(12),dp(10))
                addView(heading(languageName(source)))
                addView(textView(original,16f),LinearLayout.LayoutParams(-1,-2).apply { topMargin = dp(4) })
            }
            val translation = textView(localized("Esperando traducción…"),16f,"#7A8A7C")
            if (target != null) {
                card.addView(View(this).apply { setBackgroundColor(color("#CAD5C5")) },LinearLayout.LayoutParams(-1,dp(1)).apply { topMargin = dp(8); bottomMargin = dp(8) })
                card.addView(heading(languageName(target)))
                card.addView(translation,LinearLayout.LayoutParams(-1,-2).apply { topMargin = dp(4) })
            }
            val width = (resources.displayMetrics.widthPixels * 0.74f).toInt()
            row.addView(card, FrameLayout.LayoutParams(width,-2,if (left) Gravity.START else Gravity.END))
            return row to translation
        }
        val esWait = conversationBubble("es", localized("Esperando voz…")).first
        val enWait = conversationBubble("en", localized("Esperando voz…")).first
        conversationLog.addView(esWait, LinearLayout.LayoutParams(-1,-2).apply { bottomMargin = dp(12) })
        conversationLog.addView(enWait, LinearLayout.LayoutParams(-1,-2))
        var conversationHasMessages = false

        val meetingLayout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; background = rounded("#FFFFFF","#CAD5C5",12); setPadding(dp(10),dp(10),dp(10),dp(8))
        }
        val meetingTitle = heading("Intervenciones").apply { textSize = 15f }
        meetingLayout.addView(meetingTitle, LinearLayout.LayoutParams(-1,-2).apply { bottomMargin = dp(8) })
        val meetingColumns = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setBackgroundColor(color("#F0F3E9")); setPadding(0,dp(7),0,dp(7)) }
        val timeHeading = heading("Hora").apply { gravity = Gravity.CENTER }
        val meetingTextHeading = heading("Original / Traducción")
        meetingColumns.addView(timeHeading, LinearLayout.LayoutParams(dp(64),-2))
        meetingColumns.addView(meetingTextHeading,LinearLayout.LayoutParams(0,-2,1f).apply { leftMargin = dp(8) })
        meetingLayout.addView(meetingColumns)
        val meetingScroll = ScrollView(this).apply { isFillViewport = true }
        val meetingLog = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val meetingWait = textView(localized("Esperando intervenciones…"),16f,"#7A8A7C").apply { setPadding(dp(10),dp(14),dp(10),dp(14)) }
        meetingLog.addView(meetingWait)
        meetingScroll.addView(meetingLog,FrameLayout.LayoutParams(-1,-2))
        meetingLayout.addView(meetingScroll,LinearLayout.LayoutParams(-1,0,1f))
        var meetingHasMessages = false
        fun meetingEntry(source: String, original: String, target: String): Pair<LinearLayout,TextView> {
            val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setPadding(0,dp(10),0,dp(10)) }
            val stamp = java.text.SimpleDateFormat("HH:mm:ss",java.util.Locale.getDefault()).format(java.util.Date())
            row.addView(textView(stamp,12f,"#4B5F4D").apply { gravity = Gravity.CENTER },LinearLayout.LayoutParams(dp(64),-2))
            val message = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(8),0,dp(4),0) }
            message.addView(heading(languageName(source)))
            message.addView(textView(original,15f),LinearLayout.LayoutParams(-1,-2).apply { bottomMargin = dp(8) })
            message.addView(heading(languageName(target)))
            val translated = textView(localized("Esperando traducción…"),17f,"#7A8A7C")
            message.addView(translated)
            row.addView(message,LinearLayout.LayoutParams(0,-2,1f))
            return row to translated
        }
        val selectedVoices = mutableMapOf<String,String>()
        var lastSpoken: Pair<String,String>? = null
        var hasOriginal = false
        var hasTranslation = false
        fun selectedTarget() = if (direction.selectedItemPosition == 1) "es" else "en"
        fun appendOriginal(original: String, source: String, target: String): (String) -> Unit {
            return when (mode) {
                "Conversación" -> {
                    if (!conversationHasMessages) { conversationLog.removeAllViews(); conversationHasMessages = true }
                    val (row,translated) = conversationBubble(source,original,target)
                    conversationLog.addView(row,LinearLayout.LayoutParams(-1,-2).apply { bottomMargin = dp(10) })
                    conversationScroll.post { conversationScroll.fullScroll(View.FOCUS_DOWN) }
                    val updater: (String) -> Unit = { value ->
                        translated.setTextColor(color("#23372A")); translated.text = value
                        conversationScroll.post { conversationScroll.fullScroll(View.FOCUS_DOWN) }
                    }
                    updater
                }
                "Reunión" -> {
                    if (!meetingHasMessages) { meetingLog.removeAllViews(); meetingHasMessages = true }
                    val (row,translated) = meetingEntry(source,original,target)
                    meetingLog.addView(row)
                    meetingLog.addView(View(this).apply { setBackgroundColor(color("#CAD5C5")) },LinearLayout.LayoutParams(-1,dp(1)))
                    meetingScroll.post { meetingScroll.fullScroll(View.FOCUS_DOWN) }
                    val updater: (String) -> Unit = { value ->
                        translated.setTextColor(color("#23372A")); translated.text = value
                        meetingScroll.post { meetingScroll.fullScroll(View.FOCUS_DOWN) }
                    }
                    updater
                }
                else -> {
                    if (!hasOriginal) { originalTranscript.text = ""; originalTranscript.setTextColor(color("#23372A")); hasOriginal = true }
                    originalTranscript.append(original+"\n\n")
                    originalScroll.post { originalScroll.fullScroll(View.FOCUS_DOWN) }
                    val updater: (String) -> Unit = { value ->
                        if (!hasTranslation) { translatedTranscript.text = ""; translatedTranscript.setTextColor(color("#23372A")); hasTranslation = true }
                        translatedTranscript.append(value+"\n\n")
                        translatedScroll.post { translatedScroll.fullScroll(View.FOCUS_DOWN) }
                        lastSpoken = target to value
                        replayButton.isEnabled = true; replayButton.alpha = 1f
                    }
                    updater
                }
            }
        }
        var statusKey = "Preparando modelos locales"
        fun showStatus(key: String, detail: String = "") {
            statusKey = key
            status.text = localized(key) + detail
            stateDot.background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(color(when {
                    key == "Escuchando" || key == "Traducción lista" || key == "Reproduciendo" -> "#4C8560"
                    key == "Traduciendo" || key == "Preparando modelos locales" -> "#A28A48"
                    key == "Reconocimiento" || key == "Error modelos" || key == "Voz local no disponible" || key == "Permiso de micrófono denegado" -> "#AE5B4D"
                    else -> "#8B9C89"
                }))
            }
        }
        var playbackActive = false
        fun voiceOptions(language: String) = speech.voices(language)
        fun voiceDisplay(language: String): String {
            val chosen = selectedVoices[language] ?: return localized("Automática")
            val options = voiceOptions(language)
            val index = options.indexOf(chosen)
            return if (index < 0) localized("Automática") else speech.voiceLabel(chosen,index+1,listOf("es","en","qu","nah","ht")[uiLanguage])
        }
        fun updateAudioControls() {
            audioHeader.text = localized(if (mode == "Reunión") "Entrada y salida" else "Salida de audio")
            voiceButton.text = if (mode == "Discurso") localized("Voz de salida")+"\n"+voiceDisplay(selectedTarget()) else localized("Voz de salida")
            previewButton.text = localized("Probar voz")
            volumeButton.text = localized("Volumen")
            routeButton.text = if (mode == "Reunión") localized("Dispositivo de reunión") + (meetingAudio.chosenLabel()?.let { "\n"+it } ?: "") else localized("Dispositivo de salida")
            autoPlayback.text = localized("Reproducir automáticamente")
            replayButton.text = "🔊 "+localized("Reproducir")
        }
        fun withVoiceLanguage(title: String, actionForLanguage: (String) -> Unit) {
            if (mode == "Discurso") { actionForLanguage(selectedTarget()); return }
            AlertDialog.Builder(this).setTitle(title).setItems(arrayOf("Español","English")) { _, index ->
                actionForLanguage(if (index == 0) "es" else "en")
            }.setNegativeButton(localized("Cancelar"),null).show()
        }
        fun selectOutputVoice(language: String) {
            val choices = voiceOptions(language)
            if (choices.isEmpty()) {
                AlertDialog.Builder(this).setTitle(localized("Voz de salida")+" · "+languageName(language))
                    .setMessage(localized("Voz local no disponible")).setPositiveButton("OK",null).show()
                return
            }
            val labels = listOf(localized("Automática")) + choices.mapIndexed { index,id ->
                speech.voiceLabel(id,index+1,listOf("es","en","qu","nah","ht")[uiLanguage])
            }
            val chosen = selectedVoices[language]
            val checked = if (chosen == null) 0 else (choices.indexOf(chosen)+1).coerceAtLeast(0)
            AlertDialog.Builder(this).setTitle(localized("Voz de salida")+" · "+languageName(language))
                .setSingleChoiceItems(labels.toTypedArray(), checked) { dialog,index ->
                    if (index == 0) selectedVoices.remove(language) else selectedVoices[language] = choices[index-1]
                    dialog.dismiss(); updateAudioControls()
                }.setNegativeButton(localized("Cancelar"),null).show()
        }
        fun speakOutput(language: String, message: String, preview: Boolean = false) {
            val options = voiceOptions(language)
            val chosen = selectedVoices[language]?.takeIf { it in options } ?: options.firstOrNull()
            if (chosen == null || !speech.selectVoice(chosen)) { showStatus("Voz local no disponible"); return }
            val playbackSession = sessionId
            val previousStatus = statusKey
            speech.setCommunicationOutput(mode == "Reunión" && active)
            val result = speech.speak(message, {
                if (sessionId == playbackSession) { playbackActive = true; showStatus("Reproduciendo") }
            }, { ok ->
                if (sessionId == playbackSession) {
                    playbackActive = false
                    if (!ok) showStatus("Voz local no disponible")
                    else showStatus(if (preview) previousStatus else "Traducción lista")
                }
            })
            if (result == android.speech.tts.TextToSpeech.ERROR) showStatus("Voz local no disponible")
        }
        val typedButton = smallButton(if (uiLanguage == 0) "Escribir y traducir" else "Type and translate")
        audioBox.addView(typedButton, LinearLayout.LayoutParams(-1,dp(42)))
        typedButton.setOnClickListener {
            if (active || requested || !ready) { showStatus("Preparando modelos locales"); return@setOnClickListener }
            val input = EditText(this).apply { hint = if (uiLanguage == 0) "Escribe un texto" else "Enter text"; minLines = 2 }
            AlertDialog.Builder(this).setTitle(typedButton.text).setView(input)
                .setNegativeButton(localized("Cancelar"),null)
                .setPositiveButton(localized("Traducir")) { _,_ ->
                    val original = input.text.toString().trim()
                    if (original.isNotEmpty()) {
                        val target = selectedTarget()
                        val source = if (target == "en") "es" else "en"
                        val current = ++sessionId
                        val deliver = appendOriginal(original,source,target)
                        showStatus("Traduciendo")
                        translation.translate(original,source,{ translated ->
                            if (current == sessionId) {
                                deliver(translated)
                                showStatus("Traducción lista")
                                speakOutput(target,translated)
                            }
                        },{ error -> if (current == sessionId) showStatus("Error modelos",": "+error.message) })
                    }
                }.show()
        }
        voiceButton.setOnClickListener { tapFeedback(voiceButton); withVoiceLanguage(localized("Voz de salida"),::selectOutputVoice) }
        previewButton.setOnClickListener {
            tapFeedback(previewButton)
            withVoiceLanguage(localized("Probar voz")) { lang ->
                speakOutput(lang,if (lang == "es") "Hola. Esta es una prueba de voz de DeltaX." else "Hello. This is a DeltaX voice test.",true)
            }
        }
        replayButton.setOnClickListener { lastSpoken?.let { (lang,phrase) -> speakOutput(lang,phrase,true) } }
        routeButton.setOnClickListener {
            tapFeedback(routeButton)
            if (mode == "Reunión") {
                val devices = meetingAudio.devices()
                if (devices.isEmpty()) AlertDialog.Builder(this).setTitle(localized("Dispositivo de reunión"))
                    .setMessage(localized("No hay un dispositivo disponible")).setPositiveButton("OK",null).show()
                else AlertDialog.Builder(this).setTitle(localized("Dispositivo de reunión"))
                    .setSingleChoiceItems(devices.map { it.label }.toTypedArray(), devices.indexOfFirst { it.id == meetingAudio.selectedId }) { dialog,index ->
                        if (!meetingAudio.select(devices[index].id)) showStatus("No hay un dispositivo disponible")
                        dialog.dismiss(); updateAudioControls()
                    }.setNegativeButton(localized("Cancelar"),null).show()
            } else {
                val shown = if (Build.VERSION.SDK_INT >= 34) runCatching { MediaRouter2.getInstance(this).showSystemOutputSwitcher() }.getOrDefault(false) else false
                if (!shown) runCatching { startActivity(android.content.Intent(android.provider.Settings.ACTION_SOUND_SETTINGS)) }
            }
        }
        volumeButton.setOnClickListener {
            tapFeedback(volumeButton)
            audioManager.adjustStreamVolume(if (mode == "Reunión" && active) AudioManager.STREAM_VOICE_CALL else AudioManager.STREAM_MUSIC, AudioManager.ADJUST_SAME, AudioManager.FLAG_SHOW_UI)
        }
        fun updateAction() {
            val busy = requested || active
            val key = if (busy) "Detener" else when(mode) { "Conversación" -> "Iniciar conversación"; "Reunión" -> "Iniciar reunión"; else -> "Iniciar discurso" }
            action.text = localized(key)
            action.contentDescription = action.text
            action.background = if (busy) ripple("#F0F3E9","#314D34",12,true) else ripple("#243A2D","#45614B",12)
            action.setTextColor(color(if (busy) "#243A2D" else "#FFFFFF"))
            typedButton.isEnabled = !busy; typedButton.text = if (uiLanguage == 0) "Escribir y traducir" else "Type and translate"
            direction.isEnabled = !busy; voiceButton.isEnabled = !busy; previewButton.isEnabled = !busy; routeButton.isEnabled = !busy
            voiceButton.alpha = if (busy) 0.6f else 1f; previewButton.alpha = voiceButton.alpha; routeButton.alpha = voiceButton.alpha
        }
        fun refreshMode() {
            modeButtons.forEachIndexed { index, btn ->
                btn.text = localized(modeNames[index])
                modeStyle(btn, mode == modeNames[index])
            }
            val old = direction.selectedItemPosition.coerceIn(0,1)
            val arrow = if (mode == "Discurso") "→" else "↔"
            direction.adapter = adapter(pairs.map { (a,b) -> "${languageNames[a]} $arrow ${languageNames[b]}" })
            direction.setSelection(old)
            val directionKey = if (mode == "Discurso") "Traducir" else "Idioma inicial"
            directionLabel.text = localized(directionKey); direction.contentDescription = localized(directionKey)
            val screen = when(mode) { "Conversación" -> conversationScroll; "Reunión" -> meetingLayout; else -> speechLayout }
            if (resultsHost.getChildAt(0) !== screen) {
                resultsHost.removeAllViews()
                resultsHost.addView(screen,FrameLayout.LayoutParams(-1,-1))
            }
            if (!conversationHasMessages) {
                conversationLog.removeAllViews()
                conversationLog.addView(conversationBubble("es",localized("Esperando voz…")).first,LinearLayout.LayoutParams(-1,-2).apply { bottomMargin = dp(12) })
                conversationLog.addView(conversationBubble("en",localized("Esperando voz…")).first,LinearLayout.LayoutParams(-1,-2))
            }
            meetingTitle.text = localized("Intervenciones"); timeHeading.text = localized("Hora"); meetingTextHeading.text = localized("Original / Traducción")
            meetingWait.text = localized("Esperando intervenciones…")
            updateAudioControls(); updateAction()
        }
        fun stopSession() {
            requested = false; sessionId++; active = false; playbackActive = false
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
            setPadding(dp(24),dp(96),dp(24),dp(20))
            setBackgroundColor(color("#FAF9F1"))
        }
        val welcomeBar = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER }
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
                updateAudioControls()
            }
            override fun onNothingSelected(p: android.widget.AdapterView<*>?) {}
        }
        speech.initializeVoice { ok -> runOnUiThread { updateAudioControls(); if (!ok && active) showStatus("Voz local no disponible") } }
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
                speech.setCommunicationOutput(mode == "Reunión")
                updateAction()
                val currentSession = ++sessionId
                showStatus("Preparando modelos locales")
                speech.listen(source, mode != "Discurso", { original, detected ->
                    if (active && currentSession == sessionId) {
                        val target = if (mode != "Discurso") (if (detected == "es") "en" else "es") else (if (source == "es") "en" else "es")
                        val writeTranslation = appendOriginal(original, detected, target)
                        showStatus("Traduciendo")
                        val deliver: (String) -> Unit = { translated ->
                            if (active && currentSession == sessionId) {
                                writeTranslation(translated)
                                showStatus("Traducción lista")
                                if (autoPlayback.isChecked) speakOutput(target,translated)
                            }
                        }
                        if (detected == target) deliver(original) else translation.translate(original,detected,deliver,{ if (active && currentSession == sessionId) showStatus("Error modelos",": "+it.message) })
                    }
                }, { code ->
                    if (currentSession == sessionId) {
                        active = false; meetingAudio.stop(); updateAction()
                        showStatus("Reconocimiento",": "+recognitionMessage(code)+". "+localized("Pulsa Iniciar para reintentar."))
                    }
                }, { if (active && currentSession == sessionId && !playbackActive) showStatus("Escuchando") })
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
