package com.deltax.translator

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack

class RestartPlayback : AutoCloseable {
    private val lock = Object()
    private var track: AudioTrack? = null
    private var paused = false
    private var generation = 0L
    fun play(chunks: Sequence<ByteArray>) {
        val token: Long
        val audio: AudioTrack
        synchronized(lock) {
            stop()
            token = generation
            val min = AudioTrack.getMinBufferSize(24000, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT)
            require(min > 0)
            audio = AudioTrack.Builder()
                .setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
                .setAudioFormat(AudioFormat.Builder().setSampleRate(24000).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).setEncoding(AudioFormat.ENCODING_PCM_16BIT).build())
                .setBufferSizeInBytes(maxOf(min, 9600)).setTransferMode(AudioTrack.MODE_STREAM).build()
            check(audio.state == AudioTrack.STATE_INITIALIZED)
            track = audio
            audio.play()
        }
        var frames = 0L
        try {
            for (chunk in chunks) {
                require(chunk.size % 2 == 0)
                var offset = 0
                while (offset < chunk.size) {
                    synchronized(lock) {
                        while (paused && token == generation) lock.wait()
                        if (token != generation) return
                        val n = audio.write(chunk, offset, minOf(4800, chunk.size-offset), AudioTrack.WRITE_NON_BLOCKING)
                        check(n >= 0) { "Error de audio: "+n }
                        offset += n
                        frames += n/2
                    }
                    Thread.sleep(5)
                }
            }
            while (true) {
                synchronized(lock) {
                    while (paused && token == generation) lock.wait()
                    if (token != generation) return
                    if ((audio.playbackHeadPosition.toLong() and 0xffffffffL) >= frames) return
                }
                Thread.sleep(20)
            }
        } finally {
            synchronized(lock) { if (track === audio) stop() }
        }
    }
    fun pause() = synchronized(lock) { paused = true; track?.pause(); Unit }
    fun resume() = synchronized(lock) { paused = false; track?.play(); lock.notifyAll() }
    fun stop() = synchronized(lock) {
        generation++
        paused = false
        track?.let { runCatching { it.pause(); it.flush(); it.release() } }
        track = null
        lock.notifyAll()
    }
    override fun close() { stop() }
}
