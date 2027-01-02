package com.deltax.translator

import android.os.Handler
import android.os.Looper
import java.util.concurrent.Executors
import java.util.concurrent.Future

class RestartController(private val screen: RestartScreen, private val manager: ProviderManager, private val pickDocument: () -> Unit) : AutoCloseable {
    private val ui = Handler(Looper.getMainLooper())
    private val text = RestartTextEngine(manager)
    private val prepared = RestartPreparedDiscourse(text)
    private val speech = RestartSpeechEngine(manager, RestartPlayback())
    private val live = RestartLiveEngine(manager, RestartPlayback())
    private val worker = Executors.newSingleThreadExecutor()
    private var session = RestartSession()
    private var generation = 0L
    private var task: Future<*>? = null
    private fun show(value: RestartSession) { session = value; screen.render(value) }
    fun action(action: String, selected: RestartSession) {
        when(action) {
            "upload" -> pickDocument()
            "stop" -> { generation++; prepared.cancel(); task?.cancel(true); speech.stop(); live.closeSession(); show(session.stop()) }
            "pause" -> if(session.phase == RestartPhase.ACTIVE) { speech.pause(); live.pause(); show(session.pause()) }
            "resume" -> if(session.phase == RestartPhase.PAUSED) { speech.resume(); live.resume(); show(session.resume()) }
            "start" -> {
                if(session.phase in listOf(RestartPhase.ACTIVE,RestartPhase.PREPARING,RestartPhase.PAUSED)) return
                manager.newSession()
                if(selected.mode != RestartMode.WRITING && selected.mode != RestartMode.PREPARED_DISCOURSE) {
                    val token = ++generation
                    show(selected.copy(phase=RestartPhase.IDLE).start().ready())
                    runCatching { live.start(selected.target, { delta -> ui.post { if(token == generation) show(session.copy(translated=session.translated+delta)) } }, { message -> ui.post { if(token == generation) { live.closeSession(); show(session.fail(message)) } } }, { ui.post { if(token == generation) show(session.copy(phase=RestartPhase.COMPLETE)) } }) }.onFailure { live.closeSession(); show(session.fail(it.message ?: "Error")) }
                    return
                }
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
    override fun close() { generation++; prepared.cancel(); task?.cancel(true); live.close(); speech.close(); text.close(); worker.shutdownNow() }
}
