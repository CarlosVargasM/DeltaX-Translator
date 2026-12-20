package com.deltax.translator

import java.io.File
import java.nio.ByteOrder
import java.nio.channels.FileChannel

class RvcRetrieval(file: File) {
    private val dimensions = 768
    private val vectors: java.nio.FloatBuffer
    private val count: Int
    init {
        require(file.isFile && file.length() % (dimensions * 4L) == 0L)
        count = (file.length() / (dimensions * 4L)).toInt()
        require(count >= 8)
        vectors = file.inputStream().channel.use {
            it.map(FileChannel.MapMode.READ_ONLY,0,file.length()).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
        }
    }
    fun blend(feature: FloatArray, rate: Float = 0.75f): FloatArray {
        require(feature.size == dimensions && rate in 0f..1f)
        val distances = DoubleArray(8) { Double.POSITIVE_INFINITY }
        val indices = IntArray(8)
        for (i in 0 until count) {
            var d = 0.0
            for (k in 0 until dimensions) {
                val delta = feature[k] - vectors.get(i*dimensions+k)
                d += delta.toDouble()*delta
                if (d >= distances[7]) break
            }
            if (d < distances[7]) {
                var p = 7
                while (p > 0 && d < distances[p-1]) {
                    distances[p] = distances[p-1]; indices[p] = indices[p-1]; p--
                }
                distances[p] = d; indices[p] = i
            }
        }
        val weights = DoubleArray(8) { 1.0 / kotlin.math.max(distances[it],1e-8).let { d -> d*d } }
        val total = weights.sum()
        return FloatArray(dimensions) { k ->
            var value = 0.0
            for (j in 0..7) value += weights[j]/total*vectors.get(indices[j]*dimensions+k)
            (feature[k]*(1-rate)+value*rate).toFloat()
        }
    }
}
