package com.deltax.translator

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.os.Bundle
import android.text.InputType
import android.widget.EditText
import java.util.concurrent.Executors

class RestartActivity : Activity() {
    private lateinit var screen: RestartScreen
    private lateinit var controller: RestartController
    private val files = Executors.newSingleThreadExecutor()
    @Volatile private var apiKey = ""
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = android.graphics.Color.parseColor("#FAF9F1")
        window.decorView.systemUiVisibility = android.view.View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
        apiKey = loadKey()
        screen = RestartScreen(this) { action, session ->
            if (action == "start" && session.mode in listOf(RestartMode.CONVERSATION,RestartMode.LIVE_DISCOURSE,RestartMode.MEETING) && checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) != android.content.pm.PackageManager.PERMISSION_GRANTED) {
                requestPermissions(arrayOf(android.Manifest.permission.RECORD_AUDIO),72)
                return@RestartScreen
            }
            if (action in listOf("start","play") && apiKey.isBlank()) {
                val input = EditText(this).apply { inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD; hint = "Clave API" }
                AlertDialog.Builder(this).setTitle("OpenAI").setView(input).setPositiveButton("Continuar") { _,_ -> apiKey = input.text.toString().trim(); if(apiKey.isNotBlank()) { saveKey(apiKey); controller.action(action,session) } }.setNegativeButton("Cancelar",null).show()
            } else controller.action(action,session)
        }
        controller = RestartController(screen,{ apiKey },{ startActivityForResult(RestartDocumentImport.picker(),71) })
        if (savedInstanceState == null) {
            val welcome = android.widget.LinearLayout(this).apply {
                orientation = android.widget.LinearLayout.VERTICAL
                gravity = android.view.Gravity.CENTER_HORIZONTAL
                val d = resources.displayMetrics.density
                setPadding((24*d).toInt(),(24*d).toInt(),(24*d).toInt(),(24*d).toInt())
                setBackgroundColor(android.graphics.Color.parseColor("#FAF9F1"))
            }
            val logo = android.widget.ImageView(this).apply {
                adjustViewBounds = true
                contentDescription = "DeltaX"
                val bytes = assets.open("deltax-logo.jpg.b64").use { android.util.Base64.decode(it.readBytes(), android.util.Base64.DEFAULT) }
                setImageBitmap(android.graphics.BitmapFactory.decodeByteArray(bytes,0,bytes.size))
            }
            welcome.addView(android.widget.TextView(this).apply { text = "DeltaX Translator"; textSize = 24f; setTextColor(android.graphics.Color.parseColor("#243A2D")); gravity = android.view.Gravity.CENTER; typeface = android.graphics.Typeface.DEFAULT_BOLD })
            welcome.addView(android.view.View(this), android.widget.LinearLayout.LayoutParams(1,0,1f))
            welcome.addView(logo, android.widget.LinearLayout.LayoutParams((240 * resources.displayMetrics.density).toInt(),android.widget.LinearLayout.LayoutParams.WRAP_CONTENT))
            welcome.addView(android.view.View(this), android.widget.LinearLayout.LayoutParams(1,0,2f))
            welcome.addView(android.widget.Button(this).apply {
                text = "Comenzar"
                isAllCaps = false
                textSize = 18f
                setTextColor(android.graphics.Color.WHITE)
                background = android.graphics.drawable.GradientDrawable().apply { setColor(android.graphics.Color.parseColor("#243A2D")); cornerRadius = 28 * resources.displayMetrics.density }
                setOnClickListener { setContentView(screen) }
            }, android.widget.LinearLayout.LayoutParams(-1,(56 * resources.displayMetrics.density).toInt()))
            setContentView(welcome)
        } else setContentView(screen)
        volumeControlStream = android.media.AudioManager.STREAM_MUSIC
    }
    private fun keyStoreKey(): javax.crypto.SecretKey {
        val store = java.security.KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey("translator-api", null) as? javax.crypto.SecretKey)?.let { return it }
        return javax.crypto.KeyGenerator.getInstance("AES", "AndroidKeyStore").apply { init(android.security.keystore.KeyGenParameterSpec.Builder("translator-api", android.security.keystore.KeyProperties.PURPOSE_ENCRYPT or android.security.keystore.KeyProperties.PURPOSE_DECRYPT).setBlockModes("GCM").setEncryptionPaddings("NoPadding").build()) }.generateKey()
    }
    private fun saveKey(value: String) { runCatching {
        val cipher = javax.crypto.Cipher.getInstance("AES/GCM/NoPadding").apply { init(javax.crypto.Cipher.ENCRYPT_MODE, keyStoreKey()) }
        val enc = android.util.Base64.encodeToString(cipher.iv + cipher.doFinal(value.toByteArray(Charsets.UTF_8)), android.util.Base64.NO_WRAP)
        getSharedPreferences("credentials", MODE_PRIVATE).edit().putString("api", enc).apply()
    } }
    private fun loadKey(): String = runCatching {
        val stored = getSharedPreferences("credentials", MODE_PRIVATE).getString("api", null) ?: return ""
        val bytes = android.util.Base64.decode(stored, android.util.Base64.DEFAULT)
        val cipher = javax.crypto.Cipher.getInstance("AES/GCM/NoPadding").apply { init(javax.crypto.Cipher.DECRYPT_MODE, keyStoreKey(), javax.crypto.spec.GCMParameterSpec(128, bytes.copyOfRange(0,12))) }
        String(cipher.doFinal(bytes.copyOfRange(12,bytes.size)), Charsets.UTF_8)
    }.getOrDefault("")
    override fun onActivityResult(requestCode: Int,resultCode: Int,data: Intent?) {
        super.onActivityResult(requestCode,resultCode,data)
        if(requestCode != 71 || resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        files.submit {
            val result = runCatching { RestartDocumentImport.read(contentResolver,uri) }
            runOnUiThread { if(!isDestroyed) result.fold({ screen.setImportedText(it) },{ AlertDialog.Builder(this).setMessage(it.message ?: "Error de archivo").setPositiveButton("Aceptar",null).show() }) }
        }
    }
    override fun onDestroy() { controller.close(); files.shutdownNow(); apiKey = ""; super.onDestroy() }
}
