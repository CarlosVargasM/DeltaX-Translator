package com.deltax.translator

import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.speech.RecognitionSupport
import android.speech.RecognitionSupportCallback
import android.speech.ModelDownloadListener
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.media.AudioAttributes
import android.os.Handler
import android.os.Looper
import java.util.concurrent.ConcurrentHashMap
import java.util.Locale

class LocalSpeech(private val context: Context) {
    private var recognizer: SpeechRecognizer? = null
    private var tts: TextToSpeech? = null
    private var running = false
    private val nativeVoice by lazy { NativeVoiceModels(context) }
    private val voiceWorker = java.util.concurrent.Executors.newSingleThreadExecutor()
    private var useRvc = false
    private val synthesisFiles = ConcurrentHashMap<String,java.io.File>()
    private val playbackHandler = Handler(Looper.getMainLooper())
    private data class Playback(val started: () -> Unit, val finished: (Boolean) -> Unit)
    private val playbackCallbacks = ConcurrentHashMap<String,Playback>()
    fun initializeVoice(ready: (Boolean) -> Unit) {
        tts = TextToSpeech(context) { status ->
            playbackHandler.post {
                val ok = status == TextToSpeech.SUCCESS
                if (ok) {
                    tts?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                        override fun onStart(utteranceId: String) { if (!synthesisFiles.containsKey(utteranceId)) playbackHandler.post { playbackCallbacks[utteranceId]?.started?.invoke() } }
                        override fun onDone(utteranceId: String) {
                            val file = synthesisFiles.remove(utteranceId)
                            if (file == null) playbackHandler.post { playbackCallbacks.remove(utteranceId)?.finished?.invoke(true) }
                            else voiceWorker.execute {
                                val ok = try {
                                    val audio = nativeVoice.convert(RvcAudio.read16k(file))
                                    playbackHandler.post { playbackCallbacks[utteranceId]?.started?.invoke() }
                                    RvcAudio.play40k(audio)
                                    true
                                } catch (e: Exception) {
                                    android.util.Log.e("DeltaX-RVC","Conversion failed",e)
                                    false
                                } finally { file.delete() }
                                playbackHandler.post { playbackCallbacks.remove(utteranceId)?.finished?.invoke(ok) }
                            }
                        }
                        override fun onError(utteranceId: String) { synthesisFiles.remove(utteranceId)?.delete(); playbackHandler.post { playbackCallbacks.remove(utteranceId)?.finished?.invoke(false) } }
                        override fun onError(utteranceId: String, errorCode: Int) { onError(utteranceId) }
                    })
                    setCommunicationOutput(false)
                }
                ready(ok)
            }
        }
    }
    fun setCommunicationOutput(communication: Boolean) {
        tts?.setAudioAttributes(AudioAttributes.Builder()
            .setUsage(if (communication) AudioAttributes.USAGE_VOICE_COMMUNICATION else AudioAttributes.USAGE_MEDIA)
            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
    }
    fun voices(language: String): List<String> =
        tts?.voices?.filter { !it.isNetworkConnectionRequired && it.locale.language == language && it.features?.contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED) != true }
            ?.map { it.name }?.sorted()?.let { if (language == "en" && nativeVoice.missingModels().isEmpty() && java.io.File(context.filesDir,"rvc/sean_connery_vectors.bin").isFile && it.isNotEmpty()) listOf("Sean Connery") + it else it } ?: emptyList()
    fun voiceLabel(name: String, index: Int, uiTag: String): String {
        if (name == "Sean Connery") return name
        val voice = tts?.voices?.firstOrNull { it.name == name }
        val locale = Locale.forLanguageTag(uiTag)
        return (voice?.locale?.getDisplayName(locale) ?: name) + " · " + index
    }
    fun selectVoice(name: String): Boolean {
        val engine = tts ?: return false
        useRvc = false
        if (name == "Sean Connery") {
            val base = engine.voices?.firstOrNull { it.locale.language == "en" && !it.isNetworkConnectionRequired && it.features?.contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED) != true } ?: return false
            useRvc = engine.setVoice(base) == TextToSpeech.SUCCESS
            return useRvc
        }
        val voice = engine.voices?.firstOrNull { it.name == name && !it.isNetworkConnectionRequired } ?: return false
        return engine.setVoice(voice) == TextToSpeech.SUCCESS
    }
    fun speak(text: String, started: () -> Unit = {}, finished: (Boolean) -> Unit = {}): Int {
        val engine = tts ?: return TextToSpeech.ERROR
        val id = java.util.UUID.randomUUID().toString()
        playbackCallbacks[id] = Playback(started,finished)
        val result = if (useRvc) {
            val file = java.io.File(context.cacheDir,"rvc-$id.wav")
            synthesisFiles[id] = file
            engine.synthesizeToFile(text, Bundle(), file, id)
        } else engine.speak(text, TextToSpeech.QUEUE_ADD, null, id)
        if (result == TextToSpeech.ERROR) { playbackCallbacks.remove(id); synthesisFiles.remove(id)?.delete() }
        return result
    }
    fun listen(language: String, bilingual: Boolean, result: (String, String) -> Unit, error: (Int) -> Unit, ready: () -> Unit) {
        stop()
        if (Build.VERSION.SDK_INT < 31 || !SpeechRecognizer.isOnDeviceRecognitionAvailable(context)) { error(SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE); return }
        val engine = SpeechRecognizer.createOnDeviceSpeechRecognizer(context)
        recognizer = engine
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, if(language == "es") "es-ES" else "en-US")
            putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
            if (bilingual && Build.VERSION.SDK_INT >= 34) {
                putExtra(RecognizerIntent.EXTRA_ENABLE_LANGUAGE_DETECTION, true)
                putExtra(RecognizerIntent.EXTRA_ENABLE_LANGUAGE_SWITCH, RecognizerIntent.LANGUAGE_SWITCH_BALANCED)
                putStringArrayListExtra(RecognizerIntent.EXTRA_LANGUAGE_DETECTION_ALLOWED_LANGUAGES, arrayListOf("es-ES", "en-US"))
                putStringArrayListExtra(RecognizerIntent.EXTRA_LANGUAGE_SWITCH_ALLOWED_LANGUAGES, arrayListOf("es-ES", "en-US"))
            }
        }
        var detected = language
        running = true
        val handler = android.os.Handler(android.os.Looper.getMainLooper())
        fun startRecognition() {
            if (!running || recognizer !== engine) return
            detected = language
            try { engine.startListening(intent) }
            catch (e: RuntimeException) { running = false; error(SpeechRecognizer.ERROR_CLIENT) }
        }
        fun restart() { handler.postDelayed({ startRecognition() }, 200) }
        engine.setRecognitionListener(object : RecognitionListener {
            override fun onLanguageDetection(results: Bundle) {
                val lang = results.getString(SpeechRecognizer.DETECTED_LANGUAGE)?.substringBefore('-')
                if (bilingual && (lang == "es" || lang == "en")) detected = lang
            }
            override fun onResults(bundle: Bundle?) {
                if (!running || recognizer !== engine) return
                bundle?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()?.let { result(it, detected) }
                restart()
            }
            override fun onError(code: Int) {
                if (!running || recognizer !== engine) return
                if (code == SpeechRecognizer.ERROR_NO_MATCH || code == SpeechRecognizer.ERROR_SPEECH_TIMEOUT) restart()
                else { running = false; error(code) }
            }
            override fun onReadyForSpeech(params: Bundle?) { if (running && recognizer === engine) ready() }
            override fun onBeginningOfSpeech() {}
            override fun onRmsChanged(rmsdB: Float) {}
            override fun onBufferReceived(buffer: ByteArray?) {}
            override fun onEndOfSpeech() {}
            override fun onPartialResults(partialResults: Bundle?) {}
            override fun onEvent(eventType: Int, params: Bundle?) {}
        })
        if (Build.VERSION.SDK_INT >= 33) {
            val required = if (bilingual && Build.VERSION.SDK_INT >= 34) listOf("es-ES", "en-US") else listOf(if (language == "es") "es-ES" else "en-US")
            val actual = mutableListOf<String>()
            fun prepare(index: Int) {
                if (!running || recognizer !== engine) return
                if (index == required.size) {
                    actual.firstOrNull { it.substringBefore('-') == language }?.let { intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, it) }
                    if (bilingual && Build.VERSION.SDK_INT >= 34) {
                        intent.putStringArrayListExtra(RecognizerIntent.EXTRA_LANGUAGE_DETECTION_ALLOWED_LANGUAGES, ArrayList(actual))
                        intent.putStringArrayListExtra(RecognizerIntent.EXTRA_LANGUAGE_SWITCH_ALLOWED_LANGUAGES, ArrayList(actual))
                    }
                    startRecognition()
                    return
                }
                val tag = required[index]
                val request = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
                    putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    putExtra(RecognizerIntent.EXTRA_LANGUAGE, tag)
                    putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
                }
                engine.checkRecognitionSupport(request, context.mainExecutor, object : RecognitionSupportCallback {
                    override fun onSupportResult(support: RecognitionSupport) {
                        if (!running || recognizer !== engine) return
                        val installed = support.installedOnDeviceLanguages.map { it.replace('_','-') }
                        val matching = installed.firstOrNull { it.equals(tag, true) }
                            ?: installed.firstOrNull { it.substringBefore('-').equals(tag.substringBefore('-'), true) }
                        if (matching != null) {
                            actual.add(matching)
                            prepare(index + 1)
                        } else if (Build.VERSION.SDK_INT >= 34) {
                            engine.triggerModelDownload(request, context.mainExecutor, object : ModelDownloadListener {
                                override fun onSuccess() { if (running && recognizer === engine) { actual.add(tag); prepare(index + 1) } }
                                override fun onProgress(completedPercent: Int) {}
                                override fun onScheduled() { if (running && recognizer === engine) { running = false; error(SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE) } }
                                override fun onError(code: Int) { if (running && recognizer === engine) { running = false; error(code) } }
                            })
                        } else {
                            engine.triggerModelDownload(request)
                            running = false
                            error(SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE)
                        }
                    }
                    override fun onError(code: Int) {
                        if (!running || recognizer !== engine) return
                        if (code == SpeechRecognizer.ERROR_CANNOT_CHECK_SUPPORT) {
                            // Some providers do not expose the capability query. Attempt the actual offline recognition.
                            actual.add(tag)
                            prepare(index + 1)
                        } else { running = false; error(code) }
                    }
                })
            }
            prepare(0)
        } else startRecognition()
    }
    fun stop() { running = false; recognizer?.cancel(); recognizer?.destroy(); recognizer = null; playbackCallbacks.clear(); tts?.stop() }
    fun close() { stop(); tts?.shutdown(); tts = null }
}
