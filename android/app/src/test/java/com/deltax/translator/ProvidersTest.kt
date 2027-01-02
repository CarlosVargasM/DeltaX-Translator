package com.deltax.translator

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.io.IOException

/** No keys, one, both, invalid, exhausted and offline; simulated services. */
class ProvidersTest {
    private class Memory(vararg initial: Pair<Provider, String>) : Keys, Preferences {
        val keys = initial.toMap().toMutableMap()
        val prefs = mutableMapOf<String, String>()
        override fun get(provider: Provider) = keys[provider] ?: ""
        override fun set(provider: Provider, value: String) { if (value.isEmpty()) keys.remove(provider) else keys[provider] = value }
        override fun get(name: String) = prefs[name] ?: ""
        override fun put(name: String, value: String) { prefs[name] = value }
    }

    /** The key decides the case: "bad", "spent", "offline" or valid. */
    private val seen = mutableListOf<Provider>()
    private val services = Transport { url, headers, _ ->
        val google = "generativelanguage" in url
        val key = headers["x-goog-api-key"] ?: headers["Authorization"]!!.removePrefix("Bearer ")
        seen.add(if (google) Provider.GOOGLE else Provider.OPENAI)
        fun reply(status: Int, body: String) = HttpReply(status, body.byteInputStream()) {}
        when {
            key == "offline" -> throw IOException("no network")
            key == "bad" -> if (google) reply(400, """{"error":{"details":[{"reason":"API_KEY_INVALID"}]}}""") else reply(401, "{}")
            "models?" in url || url.endsWith("/models") -> reply(200, """{"models":[{"name":"models/gemini-9-flash","supportedGenerationMethods":["generateContent"]}]}""")
            key == "spent" -> reply(429, """{"error":{"code":"insufficient_quota"}}""")
            url.endsWith(":generateContent") -> reply(200, """{"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"Hello from Google"}]}}]}""")
            else -> reply(200, """{"choices":[{"finish_reason":"stop","message":{"content":"Hello from OpenAI"}}]}""")
        }
    }
    private fun manager(memory: Memory) = ProviderManager(memory, memory, services)
    private val writing = RestartSession(original = "Hola")
    private fun translate(m: ProviderManager, mode: RestartMode = RestartMode.WRITING) =
        RestartTextEngine(m, services).use { it.request(writing.copy(mode = mode)) }
    private fun failure(block: () -> Unit): ProviderFailure =
        try { block(); throw AssertionError("expected a failure") } catch (e: ProviderFailure) { e }

    @Test fun noKeys() {
        val m = manager(Memory())
        assertTrue(m.order().isEmpty())
        assertEquals(ProviderState.MISSING, failure { translate(m) }.state)
        assertTrue(seen.isEmpty())
    }

    @Test fun oneKeyIsEnoughInEveryTextMode() {
        for (provider in Provider.values()) {
            seen.clear()
            val m = manager(Memory(provider to "good"))
            assertEquals(provider, m.primary)
            for (mode in RestartMode.values()) assertEquals("Hello from ${provider.label}", translate(m, mode))
            assertEquals(ProviderState.OK, m.state(provider))
            assertEquals(setOf(provider), seen.toSet())
        }
    }

    @Test fun savingValidatesEachKeyAndDeletingKeepsTheOther() {
        val memory = Memory()
        val m = manager(memory)
        for (p in Provider.values()) assertEquals(ProviderState.INVALID, m.save(p, "bad"))
        assertTrue(memory.keys.isEmpty())
        assertEquals(ProviderState.OK, m.save(Provider.GOOGLE, " good "))
        assertEquals(Provider.GOOGLE, m.primary)
        assertEquals(ProviderState.OFFLINE, m.save(Provider.OPENAI, "offline"))
        assertEquals(ProviderState.INVALID, m.save(Provider.GOOGLE, "bad"))
        assertEquals("good", memory.keys[Provider.GOOGLE])
        m.delete(Provider.GOOGLE)
        assertEquals(mapOf(Provider.OPENAI to "offline"), memory.keys)
        assertEquals(Provider.OPENAI, manager(memory).primary)
    }

    @Test fun switchesOnlyWhenAuthorised() {
        for (first in Provider.values()) for (case in listOf("spent", "offline")) {
            val second = Provider.values().first { it != first }
            val m = manager(Memory(first to case, second to "good"))
            m.primary = first
            m.secondary = second
            seen.clear()
            val stopped = failure { translate(m) }
            assertEquals(first, stopped.provider)
            assertTrue(second !in seen)
            m.automatic = true
            m.newSession()
            assertEquals("Hello from ${second.label}", translate(m))
            assertEquals(second, m.active)
            assertEquals(if (case == "spent") ProviderState.QUOTA else ProviderState.OFFLINE, m.state(first))
        }
    }

    @Test fun invalidKeyNeverSwitchesAndTwoExhaustedStop() {
        val invalid = manager(Memory(Provider.GOOGLE to "good", Provider.OPENAI to "bad"))
        invalid.secondary = Provider.GOOGLE
        invalid.automatic = true
        assertEquals(ProviderState.INVALID, failure { translate(invalid) }.state)
        val spent = manager(Memory(Provider.GOOGLE to "spent", Provider.OPENAI to "spent"))
        spent.secondary = Provider.GOOGLE
        spent.automatic = true
        assertEquals(ProviderState.QUOTA, failure { translate(spent) }.state)
    }

    @Test fun liveMessagesOfBothProviders() {
        for (p in Provider.values()) {
            val setup = LiveProtocol.setup(p, "en").toString()
            assertTrue("\"en\"" in setup)
            assertTrue(JSONObject(LiveProtocol.audio(p, ByteArray(4))).length() > 0)
        }
        val google = LiveProtocol.parse(Provider.GOOGLE, """{"serverContent":{"modelTurn":{"parts":[{"inlineData":{"data":"AAA="}}]},"outputTranscription":{"text":"hi"}}}""")
        assertEquals(2, google.size)
        assertTrue(LiveProtocol.parse(Provider.OPENAI, """{"type":"session.updated"}""").single() is LiveEvent.Ready)
        val spent = LiveProtocol.parse(Provider.OPENAI, """{"type":"error","error":{"code":"insufficient_quota"}}""").single() as LiveEvent.Error
        assertEquals(ProviderState.QUOTA, spent.state)
        assertEquals(ProviderState.QUOTA, LiveProtocol.failure(null, "You exceeded your current quota"))
        assertEquals(ProviderState.OFFLINE, LiveProtocol.failure(null, "timeout"))
    }

    @Test fun modelTakenFromTheAccount() {
        fun models(vararg n: String) = n.map { it to "generateContent" }
        assertEquals("gemini-3.8-flash", chooseModel(models("gemini-2.5-flash", "gemini-3.8-flash", "gemini-3.8-flash-lite-tts")))
        assertEquals("gemini-helium", chooseModel(models("gemini-4-live-translate", "gemini-helium")))
    }

    @Test fun openAiVoiceMessages() {
        assertEquals(3, RealtimeVoice.messages("Hola").size)
        val audio = java.io.ByteArrayOutputStream()
        assertFalse(RealtimeVoice.receive("""{"type":"response.output_audio.delta","delta":"AAA="}""", audio))
        assertTrue(RealtimeVoice.receive("""{"type":"response.done","response":{"status":"completed"}}""", audio))
        assertEquals(2, audio.size())
        assertEquals(ProviderState.QUOTA, failure { RealtimeVoice.receive("""{"type":"error","error":{"code":"insufficient_quota"}}""", audio) }.state)
    }
}
