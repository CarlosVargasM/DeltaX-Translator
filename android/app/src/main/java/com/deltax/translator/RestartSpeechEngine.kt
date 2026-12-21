package com.deltax.translator

import org.json.JSONObject
import java.net.URL
import javax.net.ssl.HttpsURLConnection
import java.util.concurrent.atomic.AtomicLong

class RestartSpeechEngine(private val credential: () -> String, private val playback: RestartPlayback) : AutoCloseable {
    private val generation = AtomicLong()
    @Volatile private var connection: HttpsURLConnection? = null
    fun speak(paragraphs: List<String>) {
        require(paragraphs.isNotEmpty() && paragraphs.all { it.isNotBlank() })
        val token = generation.incrementAndGet()
        val key = credential().trim()
        require(key.isNotEmpty()) { "Falta configurar credencial" }
        playback.play(sequence {
            for (paragraph in paragraphs) {
                check(generation.get() == token) { "Reproducción cancelada" }
                val c = URL("https://api.openai.com/v1/audio/speech").openConnection() as HttpsURLConnection
                connection = c
                try {
                    c.requestMethod = "POST"
                    c.connectTimeout = 15000
                    c.readTimeout = 60000
                    c.doOutput = true
                    c.setRequestProperty("Authorization","Bearer "+key)
                    c.setRequestProperty("Content-Type","application/json")
                    val body = JSONObject().put("model","gpt-4o-mini-tts").put("voice","onyx").put("input",paragraph).put("response_format","pcm")
                    c.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
                    check(c.responseCode in 200..299) { "Error de voz HTTP "+c.responseCode }
                    c.inputStream.use { input ->
                        val buffer = ByteArray(9600)
                        var used = 0
                        while (generation.get() == token) {
                            val n = input.read(buffer,used,buffer.size-used)
                            if (n < 0) break
                            used += n
                            if (used == buffer.size) { yield(buffer.copyOf()); used = 0 }
                        }
                        if (used > 0 && generation.get() == token) { check(used % 2 == 0); yield(buffer.copyOf(used)) }
                    }
                } finally { c.disconnect(); if (connection === c) connection = null }
            }
        })
    }
    fun pause() = playback.pause()
    fun resume() = playback.resume()
    fun stop() { generation.incrementAndGet(); connection?.disconnect(); playback.stop() }
    override fun close() = stop()
}
