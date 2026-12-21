package com.deltax.translator

import android.annotation.SuppressLint
import android.media.AudioRecord
import android.media.AudioFormat
import android.media.MediaRecorder
import android.util.Base64
import okhttp3.*
import org.json.JSONObject
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.concurrent.thread

class RestartLiveEngine(private val credential: () -> String, private val playback: RestartPlayback) : AutoCloseable {
    private val client = OkHttpClient.Builder().readTimeout(0,TimeUnit.SECONDS).build()
    private val active = AtomicBoolean(false)
    private val paused = AtomicBoolean(false)
    private val capturing = AtomicBoolean(false)
    private val queue = LinkedBlockingQueue<ByteArray>(128)
    @Volatile private var socket: WebSocket? = null
    @Volatile private var recorder: AudioRecord? = null
    @SuppressLint("MissingPermission")
    fun start(target: RestartLanguage, transcript: (String)->Unit, error: (String)->Unit, done: ()->Unit) {
        require(target == RestartLanguage.SPANISH || target == RestartLanguage.ENGLISH)
        check(active.compareAndSet(false,true))
        queue.clear(); paused.set(false); capturing.set(false)
        val key = credential().trim()
        if(key.isEmpty()) { active.set(false); error("Falta clave API"); return }
        val req = Request.Builder().url("wss://api.openai.com/v1/realtime/translations?model=gpt-realtime-translate").header("Authorization","Bearer "+key).build()
        socket = client.newWebSocket(req,object: WebSocketListener() {
            override fun onOpen(ws: WebSocket,response: Response) {
                ws.send(JSONObject().put("type","session.update").put("session",JSONObject().put("audio",JSONObject().put("output",JSONObject().put("language",target.code)))).toString())
            }
            override fun onMessage(ws: WebSocket,message: String) {
                try {
                    val e = JSONObject(message)
                    when(e.getString("type")) {
                        "session.updated" -> if(active.get() && capturing.compareAndSet(false,true)) {
                            thread { runCatching { playback.play(sequence { while(active.get() || queue.isNotEmpty()) { val b=queue.poll(100,TimeUnit.MILLISECONDS); if(b!=null) yield(b) } }) }.onFailure { if(active.get()) error(it.message ?: "Audio") } }
                            thread { capture(ws,error) }
                        }
                        "session.output_audio.delta" -> if(!queue.offer(Base64.decode(e.getString("delta"),Base64.DEFAULT))) { error("Cola de audio llena"); closeSession() }
                        "session.output_transcript.delta" -> transcript(e.getString("delta"))
                        "session.closed" -> { active.set(false); done() }
                        "error" -> { error(e.optJSONObject("error")?.optString("message") ?: "Error de sesión"); closeSession() }
                    }
                } catch(t: Throwable) { error(t.message ?: "Error"); closeSession() }
            }
            override fun onFailure(ws: WebSocket,t: Throwable,response: Response?) { if(active.getAndSet(false)) error(t.message ?: "Conexión interrumpida"); playback.stop() }
        })
    }
    @SuppressLint("MissingPermission")
    private fun capture(ws: WebSocket,error: (String)->Unit) {
        try {
            val min = AudioRecord.getMinBufferSize(24000,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT)
            check(min>0)
            val rec=AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION,24000,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT,maxOf(min,9600))
            recorder=rec
            try {
                check(rec.state==AudioRecord.STATE_INITIALIZED); rec.startRecording()
                val b=ByteArray(9600)
                repeat(5) {
                    if(active.get()) {
                        check(ws.send(JSONObject().put("type","session.input_audio_buffer.append").put("audio",Base64.encodeToString(b,Base64.NO_WRAP)).toString()))
                        Thread.sleep(200)
                    }
                }
                while(active.get()) {
                    val n=rec.read(b,0,b.size)
                    if(n>0 && !paused.get()) check(ws.send(JSONObject().put("type","session.input_audio_buffer.append").put("audio",Base64.encodeToString(b,0,n,Base64.NO_WRAP)).toString()))
                    if(n<0) throw IllegalStateException("Lectura de micrófono: $n")
                }
            } finally { runCatching { rec.stop() }; rec.release(); recorder=null; capturing.set(false) }
        } catch(t: Throwable) { if(active.get()) { error(t.message ?: "Micrófono"); closeSession() } }
    }
    fun pause() { paused.set(true); playback.pause() }
    fun resume() { paused.set(false); playback.resume() }
    fun closeSession() { active.set(false); socket?.cancel(); socket=null; queue.clear(); playback.stop() }
    override fun close() { closeSession(); client.dispatcher.executorService.shutdown() }
}
