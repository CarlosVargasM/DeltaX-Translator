package com.deltax.translator

import android.content.Context
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import java.io.File

class NativeVoiceModels(context: Context) : AutoCloseable {
    private val directory = File(context.filesDir, "rvc")
    private val environment = OrtEnvironment.getEnvironment()
    private val sessions = mutableMapOf<String, OrtSession>()
    private val required = listOf("hubert.onnx", "rmvpe.onnx", "sean_connery.onnx")

    fun missingModels(): List<String> = required.filter {
        !File(directory, it).let { file -> file.isFile && file.length() > 0 }
    }

    @Synchronized fun load() {
        check(missingModels().isEmpty()) { "Missing RVC models: " + missingModels().joinToString() }
        try {
            for (name in required) {
                if (name !in sessions) {
                    OrtSession.SessionOptions().use { options ->
                        sessions[name] = environment.createSession(File(directory, name).absolutePath, options)
                    }
                }
            }
        } catch (e: Exception) {
            close()
            throw e
        }
    }

    @Synchronized override fun close() {
        sessions.values.forEach { it.close() }
        sessions.clear()
    }
}
