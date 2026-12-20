package com.deltax.translator

import android.media.AudioTrack
import android.media.AudioAttributes
import android.media.AudioFormat
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.*

object RvcAudio {
    fun read16k(file: File): FloatArray {
        val b = ByteBuffer.wrap(file.readBytes()).order(ByteOrder.LITTLE_ENDIAN)
        require(b.remaining() >= 12 && b.int == 0x46464952)
        b.int
        require(b.int == 0x45564157)
        var rate = 0
        var channels = 0
        var bits = 0
        var format = 0
        var pcm: FloatArray? = null
        while (b.remaining() >= 8) {
            val id = b.int
            val size = b.int
            require(size >= 0 && size <= b.remaining())
            val start = b.position()
            if (id == 0x20746d66) {
                require(size >= 16)
                format = b.short.toInt()
                channels = b.short.toInt()
                rate = b.int
                b.int; b.short
                bits = b.short.toInt()
            } else if (id == 0x61746164) {
                require(format == 1 && bits == 16 && channels > 0 && rate > 0)
                pcm = FloatArray(size / (2*channels)) {
                    var sum = 0f
                    repeat(channels) { sum += b.short.toFloat()/32768f }
                    sum/channels
                }
            }
            b.position(start+size)
            if (size % 2 == 1 && b.hasRemaining()) b.get()
        }
        val input = requireNotNull(pcm)
        require(input.isNotEmpty())
        if (rate == 16000) return input
        return FloatArray((input.size*16000L/rate).toInt()) { i ->
            val p = i*rate/16000.0
            val a = p.toInt().coerceAtMost(input.lastIndex)
            val c = (a+1).coerceAtMost(input.lastIndex)
            (input[a]*(1-(p-a))+input[c]*(p-a)).toFloat()
        }
    }
    fun play40k(pcm: FloatArray) {
        require(pcm.isNotEmpty())
        val track = AudioTrack.Builder()
            .setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
            .setAudioFormat(AudioFormat.Builder().setEncoding(AudioFormat.ENCODING_PCM_FLOAT).setSampleRate(40000).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build())
            .setTransferMode(AudioTrack.MODE_STREAM)
            .setBufferSizeInBytes(maxOf(4096,AudioTrack.getMinBufferSize(40000,AudioFormat.CHANNEL_OUT_MONO,AudioFormat.ENCODING_PCM_FLOAT)))
            .build()
        try {
            track.play()
            var offset = 0
            while(offset < pcm.size) {
                val n = track.write(pcm,offset,pcm.size-offset,AudioTrack.WRITE_BLOCKING)
                check(n > 0)
                offset += n
            }
            while(track.playbackHeadPosition.toLong() < pcm.size) Thread.sleep(20)
        } finally { track.release() }
    }
}
