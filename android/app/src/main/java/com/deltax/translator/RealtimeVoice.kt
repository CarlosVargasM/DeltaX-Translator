package com.deltax.translator

import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.util.Base64
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit

/** OpenAI voice: reads a text aloud with the realtime model, as the Windows version does. */
object RealtimeVoice {
    private val client by lazy { OkHttpClient.Builder().readTimeout(0, TimeUnit.SECONDS).build() }

    fun messages(text: String): List<String> {
        val output = JSONObject().put("format", JSONObject().put("type", "audio/pcm").put("rate", 24000))
        val session = JSONObject().put("type", "realtime")
            .put("instructions", "You are a voice actor. Say exactly the text you receive, word for word, and nothing else.")
            .put("output_modalities", JSONArray().put("audio")).put("audio", JSONObject().put("output", output))
        val content = JSONArray().put(JSONObject().put("type", "input_text").put("text", "Say exactly: $text"))
        return listOf(
            JSONObject().put("type", "session.update").put("session", session),
            JSONObject().put("type", "conversation.item.create").put("item", JSONObject().put("type", "message").put("role", "user").put("content", content)),
            JSONObject().put("type", "response.create")
        ).map { it.toString() }
    }

    /** Appends audio to `audio`; true when the reading is complete. */
    fun receive(message: String, audio: ByteArrayOutputStream): Boolean {
        val e = JSONObject(message)
        when (e.optString("type")) {
            "response.output_audio.delta" -> audio.write(Base64.getDecoder().decode(e.getString("delta")))
            "response.done" -> {
                if (e.optJSONObject("response")?.optString("status") != "completed") throw IOException("Voz incompleta")
                return true
            }
            "error" -> {
                val error = e.optJSONObject("error") ?: JSONObject()
                when (error.optString("code", error.optString("type"))) {
                    "invalid_api_key" -> throw ProviderFailure(ProviderState.INVALID, Provider.OPENAI)
                    "insufficient_quota" -> throw ProviderFailure(ProviderState.QUOTA, Provider.OPENAI)
                    else -> throw IOException(error.optString("message", "Error de voz"))
                }
            }
        }
        return false
    }

    fun speak(text: String, key: String): ByteArray {
        val events = LinkedBlockingQueue<Any>()
        val request = Request.Builder().url("https://api.openai.com/v1/realtime?model=gpt-realtime-2.1-mini")
            .header("Authorization", "Bearer $key").build()
        val socket = client.newWebSocket(request, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) { messages(text).forEach { webSocket.send(it) } }
            override fun onMessage(webSocket: WebSocket, text: String) { events.offer(text) }
            override fun onClosing(webSocket: WebSocket, code: Int, reason: String) { events.offer(IOException("Conexión cerrada: $reason")) }
            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                events.offer(response?.let { HttpError(it.code, "") } ?: IOException(t.message ?: "Sin conexión"))
            }
        })
        try {
            val audio = ByteArrayOutputStream()
            while (true) {
                when (val event = events.poll(20, TimeUnit.SECONDS) ?: throw IOException("La voz no respondió")) {
                    is Exception -> throw event
                    else -> if (receive(event as String, audio)) return audio.toByteArray()
                }
            }
        } finally { socket.cancel() }
    }
}
