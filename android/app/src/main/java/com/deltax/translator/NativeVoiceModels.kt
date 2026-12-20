package com.deltax.translator

import android.content.Context
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import java.io.File
import ai.onnxruntime.OnnxTensor
import java.nio.FloatBuffer
import java.nio.LongBuffer

class NativeVoiceModels(private val context: Context) : AutoCloseable {
    private val directory = File(context.filesDir, "rvc")
    private val environment = OrtEnvironment.getEnvironment()
    private val sessions = mutableMapOf<String, OrtSession>()
    private val retrieval by lazy { RvcRetrieval(File(directory, "sean_connery_vectors.bin")) }
    private val required = listOf("hubert.onnx", "rmvpe.onnx", "sean_connery.onnx")

    private val allFiles = required + "sean_connery_vectors.bin"
    fun missingModels(): List<String> {
        val assets = context.assets.list("rvc")?.toSet() ?: emptySet()
        return allFiles.filter { name ->
            !File(directory,name).let { it.isFile && it.length()>0 } && name !in assets
        }
    }
    private fun installModels() {
        directory.mkdirs()
        for (name in allFiles) {
            val target = File(directory,name)
            if (target.isFile && target.length()>0) continue
            val temp = File(directory,"$name.tmp")
            try {
                context.assets.open(name.let { "rvc/$it" }).use { input ->
                    temp.outputStream().use { output -> input.copyTo(output) }
                }
                check(temp.length()>0 && temp.renameTo(target)) { "Cannot install $name" }
            } finally { temp.delete() }
        }
    }

    @Synchronized fun load() {
        check(missingModels().isEmpty()) { "Missing RVC models: " + missingModels().joinToString() }
        try {
            installModels()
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

    @Synchronized fun convert(pcm16k: FloatArray): FloatArray {
        val (mel, frames) = RvcMel.compute(pcm16k)
        return convert(pcm16k, mel, frames)
    }

    @Synchronized fun convert(pcm16k: FloatArray, logMel: FloatArray, melFrames: Int): FloatArray {
        val features = features(pcm16k).map { retrieval.blend(it) }.toTypedArray()
        val salience = pitchSalience(logMel, melFrames)
        val n = minOf(features.size * 2, salience.size, pcm16k.size / 160)
        require(n > 0)
        val phone = FloatArray(n * 768)
        val pitch = LongArray(n)
        val pitchf = FloatArray(n)
        for (i in 0 until n) {
            features[i / 2].copyInto(phone, i * 768)
            val row = salience[i]
            val peak = row.indices.maxByOrNull { row[it] } ?: 0
            var sum = 0.0
            var weighted = 0.0
            for (j in maxOf(0,peak-4)..minOf(row.lastIndex,peak+4)) {
                sum += row[j]
                weighted += row[j] * (1997.3794084376191 + 20.0*j)
            }
            val hz = if (row[peak] > 0.03f && sum > 0) 10.0 * Math.pow(2.0, weighted / sum / 1200.0) else 0.0
            pitchf[i] = hz.toFloat()
            val mel = 1127.0 * kotlin.math.ln(1.0 + hz / 700.0)
            val low = 1127.0 * kotlin.math.ln(1.0 + 50.0 / 700.0)
            val high = 1127.0 * kotlin.math.ln(1.0 + 1100.0 / 700.0)
            pitch[i] = Math.round((mel-low)*254.0/(high-low)+1.0).coerceIn(1L,255L)
        }
        val random = java.util.Random()
        val noise = FloatArray(192*n) { random.nextGaussian().toFloat() }
        return generate(phone,pitch,pitchf,noise)
    }

    @Synchronized override fun close() {
        sessions.values.forEach { it.close() }
        sessions.clear()
    }
}
