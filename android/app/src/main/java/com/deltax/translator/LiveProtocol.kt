package com.deltax.translator

import org.json.JSONObject
import java.util.Base64

sealed class LiveEvent {
    object Ready : LiveEvent()
    object Renew : LiveEvent()
    object Closed : LiveEvent()
    class Audio(val pcm: ByteArray) : LiveEvent()
    class Text(val delta: String) : LiveEvent()
    class Error(val state: ProviderState?, val message: String) : LiveEvent()
}

/** Continuous voice translation messages of each provider; same protocol as the Windows version. */
object LiveProtocol {
    fun url(provider: Provider) = if (provider == Provider.OPENAI)
        "wss://api.openai.com/v1/realtime/translations?model=gpt-realtime-translate"
    else "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"

    /** Input sample rate; both providers answer at 24 kHz. */
    fun rate(provider: Provider) = if (provider == Provider.OPENAI) 24000 else 16000

    fun setup(provider: Provider, language: String, variant: Int = 0): JSONObject {
        if (provider == Provider.OPENAI) return JSONObject().put("type", "session.update").put("session",
            JSONObject().put("audio", JSONObject().put("output", JSONObject().put("language", language))))
        val generation = JSONObject().put("responseModalities", org.json.JSONArray().put("AUDIO"))
            .put("translationConfig", JSONObject().put("targetLanguageCode", language).put("echoTargetLanguage", false))
        val setup = JSONObject().put("model", "models/gemini-4-live-translate").put("generationConfig", generation)
        // The guides place the transcription in two different places; if one is rejected the other is used.
        if (variant == 0) generation.put("outputAudioTranscription", JSONObject())
        else if (variant == 1) setup.put("outputAudioTranscription", JSONObject())
        return JSONObject().put("setup", setup)
    }

    fun audio(provider: Provider, pcm: ByteArray, length: Int = pcm.size): String {
        val data = Base64.getEncoder().encodeToString(if (length == pcm.size) pcm else pcm.copyOf(length))
        return if (provider == Provider.OPENAI) JSONObject().put("type", "session.input_audio_buffer.append").put("audio", data).toString()
        else JSONObject().put("realtimeInput", JSONObject().put("audio", JSONObject().put("data", data).put("mimeType", "audio/pcm;rate=16000"))).toString()
    }

    fun parse(provider: Provider, message: String): List<LiveEvent> {
        val e = JSONObject(message)
        val out = mutableListOf<LiveEvent>()
        if (provider == Provider.OPENAI) {
            when (e.optString("type")) {
                "session.updated" -> out.add(LiveEvent.Ready)
                "session.output_audio.delta" -> out.add(LiveEvent.Audio(Base64.getDecoder().decode(e.getString("delta"))))
                "session.output_transcript.delta" -> out.add(LiveEvent.Text(e.getString("delta")))
                "session.closed" -> out.add(LiveEvent.Closed)
                "error" -> {
                    val error = e.optJSONObject("error") ?: JSONObject()
                    val state = when (error.optString("code", error.optString("type"))) {
                        "invalid_api_key" -> ProviderState.INVALID
                        "insufficient_quota" -> ProviderState.QUOTA
                        "server_error" -> ProviderState.UNAVAILABLE
                        else -> null
                    }
                    out.add(LiveEvent.Error(state, error.optString("message", "Error de sesión")))
                }
            }
            return out
        }
        if (e.has("setupComplete")) out.add(LiveEvent.Ready)
        if (e.has("goAway")) out.add(LiveEvent.Renew)
        val content = e.optJSONObject("serverContent") ?: return out
        val parts = content.optJSONObject("modelTurn")?.optJSONArray("parts")
        if (parts != null) for (i in 0 until parts.length()) {
            val data = parts.getJSONObject(i).optJSONObject("inlineData")?.optString("data").orEmpty()
            if (data.isNotEmpty()) out.add(LiveEvent.Audio(Base64.getDecoder().decode(data)))
        }
        val text = content.optJSONObject("outputTranscription")?.optString("text").orEmpty()
        if (text.isNotEmpty()) out.add(LiveEvent.Text(text))
        return out
    }

    /** Why a connection was lost, from the HTTP status of the handshake or the close frame. */
    fun failure(http: Int?, reason: String): ProviderState {
        val text = reason.lowercase()
        return when {
            "api key" in text || "api_key" in text -> ProviderState.INVALID
            "quota" in text || "billing" in text -> ProviderState.QUOTA
            http != null -> stateOf(http) ?: ProviderState.UNAVAILABLE
            else -> ProviderState.OFFLINE
        }
    }
}
