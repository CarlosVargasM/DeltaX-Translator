package com.deltax.translator

import android.content.Context
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import java.io.File
import ai.onnxruntime.OnnxTensor
import java.nio.FloatBuffer
import java.nio.LongBuffer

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

    @Synchronized fun features(pcm16k: FloatArray): Array<FloatArray> {
        require(pcm16k.size >= 400)
        load()
        OnnxTensor.createTensor(environment, FloatBuffer.wrap(pcm16k), longArrayOf(1, pcm16k.size.toLong())).use { input ->
            sessions.getValue("hubert.onnx").run(mapOf("audio" to input)).use { result ->
                @Suppress("UNCHECKED_CAST")
                val output = result[0].value as Array<Array<FloatArray>>
                return output[0].map { it.copyOf() }.toTypedArray()
            }
        }
    }

    @Synchronized fun pitchSalience(logMel: FloatArray, frames: Int): Array<FloatArray> {
        require(frames > 0 && frames % 32 == 0 && logMel.size == 128 * frames)
        load()
        OnnxTensor.createTensor(environment, FloatBuffer.wrap(logMel), longArrayOf(1,128,frames.toLong())).use { input ->
            sessions.getValue("rmvpe.onnx").run(mapOf("input" to input)).use { result ->
                @Suppress("UNCHECKED_CAST")
                val output = result[0].value as Array<Array<FloatArray>>
                return output[0].map { it.copyOf() }.toTypedArray()
            }
        }
    }

    @Synchronized fun generate(phone: FloatArray, pitch: LongArray, pitchf: FloatArray, noise: FloatArray, speaker: Long = 0): FloatArray {
        val n = pitch.size
        require(n > 0 && phone.size == n * 768 && pitchf.size == n && noise.size == 192 * n)
        load()
        val t = n.toLong()
        val inputs = linkedMapOf<String, OnnxTensor>()
        try {
            inputs["phone"] = OnnxTensor.createTensor(environment, FloatBuffer.wrap(phone), longArrayOf(1,t,768))
            inputs["phone_lengths"] = OnnxTensor.createTensor(environment, LongBuffer.wrap(longArrayOf(t)), longArrayOf(1))
            inputs["pitch"] = OnnxTensor.createTensor(environment, LongBuffer.wrap(pitch), longArrayOf(1,t))
            inputs["pitchf"] = OnnxTensor.createTensor(environment, FloatBuffer.wrap(pitchf), longArrayOf(1,t))
            inputs["ds"] = OnnxTensor.createTensor(environment, LongBuffer.wrap(longArrayOf(speaker)), longArrayOf(1))
            inputs["rnd"] = OnnxTensor.createTensor(environment, FloatBuffer.wrap(noise), longArrayOf(1,192,t))
            val session = sessions.getValue("sean_connery.onnx")
            session.run(inputs.filterKeys { it in session.inputNames }).use { result ->
                @Suppress("UNCHECKED_CAST")
                val output = result[0].value as Array<Array<FloatArray>>
                return output[0][0].copyOf()
            }
        } finally {
            inputs.values.forEach { it.close() }
        }
    }

    @Synchronized override fun close() {
        sessions.values.forEach { it.close() }
        sessions.clear()
    }
}
