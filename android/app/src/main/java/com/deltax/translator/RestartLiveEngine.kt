package com.deltax.translator

import android.annotation.SuppressLint
import android.media.AudioRecord
import android.media.AudioFormat
import android.media.MediaRecorder
import okhttp3.*
import okio.ByteString
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.concurrent.thread

class RestartLiveEngine(private val manager: ProviderManager, private val playback: RestartPlayback) : AutoCloseable {
    private val client = OkHttpClient.Builder().readTimeout(0,TimeUnit.SECONDS).pingInterval(20,TimeUnit.SECONDS).build()
    private val active = AtomicBoolean(false)
    private val paused = AtomicBoolean(false)
    private val queue = LinkedBlockingQueue<ByteArray>(128)
    @Volatile private var socket: WebSocket? = null
    @Volatile private var provider = Provider.OPENAI
    @Volatile private var ready = false
    @Volatile private var connection = 0
    @Volatile private var session = 0
    private var retries = 0
    private var variant = 0

    fun start(target: RestartLanguage, transcript: (String)->Unit, error: (String)->Unit, done: ()->Unit) {
        require(target == RestartLanguage.SPANISH || target == RestartLanguage.ENGLISH)
        check(active.compareAndSet(false,true))
        queue.clear(); paused.set(false); ready = false; retries = 0; variant = 0
        manager.newSession()
        if(manager.order().isEmpty()) { active.set(false); error(ProviderFailure(ProviderState.MISSING, manager.primary).message!!); return }
        provider = manager.active
        val token = ++session
        var started = false
        fun alive() = active.get() && token == session
        fun open() {
            val current = provider
            val number = ++connection
            ready = false
            val request = Request.Builder().url(LiveProtocol.url(current))
            authHeaders(current, manager.key(current)).forEach { (name,value) -> request.header(name,value) }
            fun stale() = !alive() || number != connection
            fun fail(state: ProviderState?, message: String) {
                if(stale()) return
                socket?.cancel()
                val next = state?.let { manager.failed(ProviderFailure(it, current)) }
                if(next != null) { provider = next; variant = 0; retries = 0; open(); return }
                // A dropped network is retried a few times with the same provider.
                if(state == ProviderState.OFFLINE && retries < 3) { retries++; thread { Thread.sleep(1000L * retries); if(!stale()) open() }; return }
                error(if(state == null) message else ProviderFailure(state, current).message!!)
                closeSession()
            }
            fun handle(ws: WebSocket, message: String) {
                if(stale()) return
                try {
                    for(event in LiveProtocol.parse(current, message)) when(event) {
                        is LiveEvent.Ready -> {
                            ready = true; retries = 0; manager.works(current)
                            if(!started) {
                                started = true
                                thread { runCatching { playback.play(sequence { while(alive() || (token == session && queue.isNotEmpty())) { val b=queue.poll(100,TimeUnit.MILLISECONDS); if(b!=null) yield(b) } }) }.onFailure { if(alive()) error(it.message ?: "Audio") } }
                                thread { capture(::alive, error) }
                            }
                        }
                        is LiveEvent.Audio -> if(!queue.offer(event.pcm)) { error("Cola de audio llena"); closeSession() }
                        is LiveEvent.Text -> transcript(event.delta)
                        is LiveEvent.Renew -> { ws.close(1000,null); open() }
                        is LiveEvent.Closed -> { active.set(false); done() }
                        is LiveEvent.Error -> fail(event.state, event.message)
                    }
                } catch(t: Throwable) { fail(null, t.message ?: "Error") }
            }
            fun closed(code: Int, reason: String) {
                if(stale()) return
                // Google rejects an unknown setup field with 1007: try the other documented form.
                if(code == 1007 && current == Provider.GOOGLE && !ready && variant < 2 && "key" !in reason.lowercase()) { variant++; open(); return }
                fail(LiveProtocol.failure(null, reason), reason)
            }
            socket = client.newWebSocket(request.build(), object: WebSocketListener() {
                override fun onOpen(ws: WebSocket,response: Response) { if(!stale()) ws.send(LiveProtocol.setup(current, target.code, variant).toString()) }
                override fun onMessage(ws: WebSocket,text: String) = handle(ws, text)
                override fun onMessage(ws: WebSocket,bytes: ByteString) = handle(ws, bytes.utf8())
                override fun onClosing(ws: WebSocket,code: Int,reason: String) { ws.close(1000,null); closed(code, reason) }
                override fun onFailure(ws: WebSocket,t: Throwable,response: Response?) { fail(LiveProtocol.failure(response?.code, t.message.orEmpty()), t.message ?: "Conexión interrumpida") }
            })
        }
        open()
    }

    @SuppressLint("MissingPermission")
    private fun capture(alive: ()->Boolean, error: (String)->Unit) {
        try {
            var silence = true
            while(alive()) {
                val source = provider
                val rate = LiveProtocol.rate(source)
                val size = rate / 5 * 2
                val min = AudioRecord.getMinBufferSize(rate,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT)
                check(min>0)
                val rec=AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION,rate,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT,maxOf(min,size))
                try {
                    check(rec.state==AudioRecord.STATE_INITIALIZED); rec.startRecording()
                    val b=ByteArray(size)
                    if(silence) repeat(5) {
                        if(alive()) { socket?.send(LiveProtocol.audio(source, b)); Thread.sleep(200) }
                    }
                    silence = false
                    while(alive() && provider == source) {
                        val n=rec.read(b,0,b.size)
                        if(n>0 && ready && !paused.get()) socket?.send(LiveProtocol.audio(source, b, n))
                        if(n<0) throw IllegalStateException("Lectura de micrófono: $n")
                    }
                } finally { runCatching { rec.stop() }; rec.release() }
            }
        } catch(t: Throwable) { if(alive()) { error(t.message ?: "Micrófono"); closeSession() } }
    }
    fun pause() { paused.set(true); playback.pause() }
    fun resume() { paused.set(false); playback.resume() }
    fun closeSession() { active.set(false); ready=false; socket?.cancel(); socket=null; queue.clear(); playback.stop() }
    override fun close() { closeSession(); client.dispatcher.executorService.shutdown() }
}
