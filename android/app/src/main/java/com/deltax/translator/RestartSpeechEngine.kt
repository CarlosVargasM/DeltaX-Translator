package com.deltax.translator

import org.json.JSONArray
import org.json.JSONObject
import java.util.Base64
import java.util.concurrent.atomic.AtomicLong

class RestartSpeechEngine(private val manager: ProviderManager, private val playback: RestartPlayback, private val transport: Transport = https,
    private val voiceOfOpenAi: (String, String) -> ByteArray = RealtimeVoice::speak) : AutoCloseable {
    private val generation = AtomicLong()
    @Volatile private var reply: HttpReply? = null
    fun speak(paragraphs: List<String>) {
        require(paragraphs.isNotEmpty() && paragraphs.all { it.isNotBlank() })
        val token = generation.incrementAndGet()
        playback.play(sequence {
            for (paragraph in paragraphs) {
                check(generation.get() == token) { "Reproducción cancelada" }
                val audio = manager.run { provider, key ->
                    check(generation.get() == token) { "Reproducción cancelada" }
                    if (provider == Provider.OPENAI) openAi(paragraph, key) else google(paragraph, key)
                }
                reply = audio
                try {
                    val input = audio.body
                    val buffer = ByteArray(9600)
                    var used = 0
                    while (generation.get() == token) {
                        val n = input.read(buffer,used,buffer.size-used)
                        if (n < 0) break
                        used += n
                        if (used == buffer.size) { yield(buffer.copyOf()); used = 0 }
                    }
                    if (used > 0 && generation.get() == token) { check(used % 2 == 0); yield(buffer.copyOf(used)) }
                } finally { audio.close(); if (reply === audio) reply = null }
            }
        })
    }
    private fun openAi(text: String, key: String): HttpReply = reply(voiceOfOpenAi(text, key))
    private fun reply(pcm: ByteArray): HttpReply {
        check(pcm.size > 1) { "No llegó la voz" }
        return HttpReply(200, pcm.copyOf(pcm.size - pcm.size % 2).inputStream()) {}
    }
    /** 24 kHz mono PCM, the same format the player uses. */
    private fun google(text: String, key: String): HttpReply {
        val voice = JSONObject().put("voiceConfig", JSONObject().put("prebuiltVoiceConfig", JSONObject().put("voiceName","Kore")))
        val body = JSONObject()
            .put("contents", JSONArray().put(JSONObject().put("role","user").put("parts", JSONArray().put(JSONObject().put("text",text)))))
            .put("generationConfig", JSONObject().put("responseModalities", JSONArray().put("AUDIO")).put("speechConfig", voice))
        val parts = transport.open("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-lite-tts:generateContent",
            authHeaders(Provider.GOOGLE,key), body.toString().toByteArray(Charsets.UTF_8)).json()
            .getJSONArray("candidates").getJSONObject(0).getJSONObject("content").getJSONArray("parts")
        val output = java.io.ByteArrayOutputStream()
        for (i in 0 until parts.length()) parts.getJSONObject(i).optJSONObject("inlineData")?.let { output.write(Base64.getDecoder().decode(it.getString("data"))) }
        var pcm = output.toByteArray()
        if (pcm.size > 44 && String(pcm, 0, 4) == "RIFF") {
            val data = (12..pcm.size-8).first { String(pcm, it, 4) == "data" }
            pcm = pcm.copyOfRange(data + 8, pcm.size)
        }
        return reply(pcm)
    }
    fun pause() = playback.pause()
    fun resume() = playback.resume()
    fun stop() { generation.incrementAndGet(); reply?.close(); playback.stop() }
    override fun close() = stop()
}
