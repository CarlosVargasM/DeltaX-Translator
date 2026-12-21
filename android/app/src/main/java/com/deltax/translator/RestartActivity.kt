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
        screen = RestartScreen(this) { action, session ->
            if (action == "start" && session.mode in listOf(RestartMode.CONVERSATION,RestartMode.LIVE_DISCOURSE,RestartMode.MEETING) && checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) != android.content.pm.PackageManager.PERMISSION_GRANTED) {
                requestPermissions(arrayOf(android.Manifest.permission.RECORD_AUDIO),72)
                return@RestartScreen
            }
            if (action in listOf("start","play") && apiKey.isBlank()) {
                val input = EditText(this).apply { inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD; hint = "Clave API" }
                AlertDialog.Builder(this).setTitle("OpenAI").setView(input).setPositiveButton("Continuar") { _,_ -> apiKey = input.text.toString().trim(); if(apiKey.isNotBlank()) controller.action(action,session) }.setNegativeButton("Cancelar",null).show()
            } else controller.action(action,session)
        }
        controller = RestartController(screen,{ apiKey },{ startActivityForResult(RestartDocumentImport.picker(),71) })
        setContentView(screen)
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
    override fun onDestroy() { controller.close(); files.shutdownNow(); apiKey = ""; super.onDestroy() }
}
