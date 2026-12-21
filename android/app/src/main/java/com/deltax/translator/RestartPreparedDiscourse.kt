package com.deltax.translator

import java.util.concurrent.Future
import java.util.concurrent.atomic.AtomicLong

class RestartPreparedDiscourse(private val engine: RestartTextEngine) {
    private val generation = AtomicLong()
    @Volatile private var pending: Future<*>? = null
    fun cancel() { generation.incrementAndGet(); pending?.cancel(true); pending = null }
    fun translate(session: RestartSession, progress: (Int, Int, String) -> Unit, complete: (Result<String>) -> Unit) {
        cancel()
        val token = generation.get()
        val paragraphs = session.original.trim().split(Regex("\\r?\\n\\s*\\r?\\n")).filter { it.isNotBlank() }
        if (paragraphs.isEmpty()) { complete(Result.failure(IllegalArgumentException("Texto vacío"))); return }
        val output = mutableListOf<String>()
        fun next(index: Int) {
            if (generation.get() != token) return
            if (index == paragraphs.size) { complete(Result.success(output.joinToString("\n\n"))); return }
            pending = engine.translate(session.copy(original = paragraphs[index])) { result ->
                if (generation.get() == token) {
                    result.fold(onSuccess = {
                        output.add(it)
                        progress(output.size, paragraphs.size, output.joinToString("\n\n"))
                        next(index + 1)
                    }, onFailure = { complete(Result.failure(it)) })
                }
            }
        }
        next(0)
    }
}
