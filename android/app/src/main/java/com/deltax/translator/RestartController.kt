package com.deltax.translator

import android.os.Handler
import android.os.Looper
import java.util.concurrent.Executors
import java.util.concurrent.Future

class RestartController(private val screen: RestartScreen, credential: () -> String, private val pickDocument: () -> Unit) : AutoCloseable {
    private val ui = Handler(Looper.getMainLooper())
    private val text = RestartTextEngine(credential)
    private val prepared = RestartPreparedDiscourse(text)
    private val speech = RestartSpeechEngine(credential, RestartPlayback())
    private val worker = Executors.newSingleThreadExecutor()
    private var session = RestartSession()
    private var generation = 0L
    private var task: Future<*>? = null
    private fun show(value: RestartSession) { session = value; screen.render(value) }
    fun action(action: String, selected: RestartSession) {
        when(action) {
            "upload" -> pickDocument()
            "stop" -> { generation++; prepared.cancel(); task?.cancel(true); speech.stop(); show(session.stop()) }
            "pause" -> if(session.phase == RestartPhase.ACTIVE) { speech.pause(); show(session.pause()) }
            "resume" -> if(session.phase == RestartPhase.PAUSED) { speech.resume(); show(session.resume()) }
            "start" -> {
                if(session.phase in listOf(RestartPhase.ACTIVE,RestartPhase.PREPARING,RestartPhase.PAUSED)) return
                if(selected.mode != RestartMode.WRITING && selected.mode != RestartMode.PREPARED_DISCOURSE) { show(selected.fail("Motor en vivo pendiente de integración")); return }
                if(selected.original.isBlank()) { show(selected.fail("Ingrese texto")); return }
                val token = ++generation
                show(selected.copy(phase=RestartPhase.IDLE).start().ready())
                val done: (Result<String>) -> Unit = { result -> ui.post { if(token == generation) result.fold({ show(session.copy(translated=it,phase=RestartPhase.COMPLETE)) },{ show(session.fail(it.message ?: "Error")) }) }; Unit }
                if(selected.mode == RestartMode.PREPARED_DISCOURSE) prepared.translate(session,{ _,_,partial -> ui.post { if(token == generation) show(session.copy(translated=partial)) } },done)
                else task = text.translate(session,done)
            }
            "play" -> {
                if(session.translated.isBlank() || session.phase != RestartPhase.COMPLETE) return
                val token = ++generation
                val paragraphs = session.translated.split(Regex("\\n\\s*\\n")).filter { it.isNotBlank() }
                show(session.copy(phase=RestartPhase.ACTIVE))
                task = worker.submit {
                    val result = runCatching { speech.speak(paragraphs) }
                    ui.post { if(token == generation) show(if(result.isSuccess) session.copy(phase=RestartPhase.COMPLETE) else session.fail(result.exceptionOrNull()?.message ?: "Error de audio")) }
                }
            }
        }
    }
    override fun close() { generation++; prepared.cancel(); task?.cancel(true); speech.close(); text.close(); worker.shutdownNow() }
}
