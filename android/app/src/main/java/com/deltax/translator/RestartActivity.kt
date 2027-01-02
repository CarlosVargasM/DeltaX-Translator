package com.deltax.translator

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.os.Bundle
import java.util.concurrent.Executors

class RestartActivity : Activity() {
    private lateinit var screen: RestartScreen
    private lateinit var controller: RestartController
    private val files = Executors.newSingleThreadExecutor()
    private lateinit var manager: ProviderManager
    private lateinit var settings: ProviderSettings
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = android.graphics.Color.parseColor("#FAF9F1")
        window.decorView.systemUiVisibility = android.view.View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
        val keys = SecureKeys(this)
        manager = ProviderManager(keys, keys)
        settings = ProviderSettings(this, manager)
        screen = RestartScreen(this) { action, session ->
            if (action == "start" && session.mode in listOf(RestartMode.CONVERSATION,RestartMode.LIVE_DISCOURSE,RestartMode.MEETING) && checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) != android.content.pm.PackageManager.PERMISSION_GRANTED) {
                requestPermissions(arrayOf(android.Manifest.permission.RECORD_AUDIO),72)
                return@RestartScreen
            }
            if (action == "settings" || (action in listOf("start","play") && manager.order().isEmpty())) settings.show()
            else controller.action(action,session)
        }
        controller = RestartController(screen,manager,{ startActivityForResult(RestartDocumentImport.picker(),71) })
        fun showProvider() = screen.showProvider(manager.active.label, manager.state(manager.active).label)
        manager.onChange = { runOnUiThread { if(!isDestroyed) showProvider() } }
        showProvider()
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
    override fun onActivityResult(requestCode: Int,resultCode: Int,data: Intent?) {
        super.onActivityResult(requestCode,resultCode,data)
        if(requestCode != 71 || resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        files.submit {
            val result = runCatching { RestartDocumentImport.read(contentResolver,uri) }
            runOnUiThread { if(!isDestroyed) result.fold({ screen.setImportedText(it) },{ AlertDialog.Builder(this).setMessage(it.message ?: "Error de archivo").setPositiveButton("Aceptar",null).show() }) }
        }
    }
    override fun onDestroy() { manager.onChange = {}; controller.close(); settings.close(); files.shutdownNow(); super.onDestroy() }
}
