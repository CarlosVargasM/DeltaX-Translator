package com.deltax.translator

import org.json.JSONObject
import java.io.IOException
import java.io.InputStream
import java.net.URL
import java.util.concurrent.ConcurrentHashMap
import javax.net.ssl.HttpsURLConnection

enum class Provider(val label: String) { GOOGLE("Google"), OPENAI("OpenAI") }

/** `switches`: only these failures move on to the secondary provider. */
enum class ProviderState(val label: String, val switches: Boolean = false) {
    MISSING("Sin clave"), SAVED("Clave guardada"), OK("Conectado"), INVALID("Clave no válida"),
    QUOTA("Sin cuota o saldo", true), DENIED("Sin acceso"), OFFLINE("Sin conexión", true), UNAVAILABLE("No disponible", true)
}

class ProviderFailure(val state: ProviderState, val provider: Provider) : Exception(message(state, provider)) {
    private companion object {
        fun message(state: ProviderState, provider: Provider): String = when (state) {
            ProviderState.MISSING -> "Falta una clave. Ábrela en Proveedores de IA."
            ProviderState.INVALID -> "La clave de ${provider.label} no es válida."
            ProviderState.QUOTA -> "La cuenta de ${provider.label} llegó a su límite de uso o no tiene saldo."
            ProviderState.DENIED -> "Tu cuenta de ${provider.label} no tiene acceso a esta función."
            ProviderState.OFFLINE -> "Sin conexión con ${provider.label}."
            else -> "${provider.label} no está disponible en este momento."
        }
    }
}

class HttpError(val code: Int, val body: String) : Exception("Error HTTP $code")

class HttpReply(val status: Int, val body: InputStream, private val release: () -> Unit) : AutoCloseable {
    override fun close() { runCatching { body.close() }; release() }
    /** Returns itself when successful; otherwise closes and throws. */
    fun checked(): HttpReply {
        if (status in 200..299) return this
        val text = runCatching { body.bufferedReader().readText() }.getOrDefault("")
        close()
        throw HttpError(status, text)
    }
    fun json(): JSONObject = checked().use { JSONObject(it.body.bufferedReader(Charsets.UTF_8).readText()) }
}

fun interface Transport { fun open(url: String, headers: Map<String, String>, body: ByteArray?): HttpReply }

val https = Transport { url, headers, body ->
    val c = URL(url).openConnection() as HttpsURLConnection
    c.connectTimeout = 15000
    c.readTimeout = 60000
    headers.forEach { (name, value) -> c.setRequestProperty(name, value) }
    try {
        if (body != null) {
            c.requestMethod = "POST"
            c.doOutput = true
            c.setRequestProperty("Content-Type", "application/json")
            c.outputStream.use { it.write(body) }
        }
        val status = c.responseCode
        val stream = if (status in 200..299) c.inputStream else c.errorStream ?: "".byteInputStream()
        HttpReply(status, stream) { c.disconnect() }
    } catch (t: Throwable) { c.disconnect(); throw t }
}

interface Preferences {
    fun get(name: String): String
    fun put(name: String, value: String)
}

interface Keys {
    fun get(provider: Provider): String
    fun set(provider: Provider, value: String)
}

fun authHeaders(provider: Provider, key: String): Map<String, String> =
    if (provider == Provider.GOOGLE) mapOf("x-goog-api-key" to key) else mapOf("Authorization" to "Bearer $key")

fun stateOf(code: Int, body: String = ""): ProviderState? = when {
    code == 401 || (code == 400 && ("API_KEY_INVALID" in body || "API key not valid" in body)) -> ProviderState.INVALID
    code == 429 -> ProviderState.QUOTA
    code == 403 || code == 404 -> ProviderState.DENIED
    code >= 500 -> ProviderState.UNAVAILABLE
    else -> null
}

fun classify(error: Throwable, provider: Provider): ProviderFailure? = when (error) {
    is ProviderFailure -> error
    is HttpError -> stateOf(error.code, error.body)?.let { ProviderFailure(it, provider) }
    is IOException -> ProviderFailure(ProviderState.OFFLINE, provider)
    else -> null
}

/** Keys, primary and optional secondary provider, validation and authorised failover. */
class ProviderManager(
    private val keys: Keys, private val prefs: Preferences,
    private val transport: Transport = https, private val clock: () -> Long = System::currentTimeMillis
) {
    private val states = ConcurrentHashMap<Provider, ProviderState>()
    private val failedAt = ConcurrentHashMap<Provider, Long>()
    private val models = ConcurrentHashMap<Provider, List<Pair<String, String>>>()
    @Volatile private var used: Provider? = null
    var onChange: () -> Unit = {}

    init { adjust() }

    fun key(provider: Provider): String = keys.get(provider).trim()

    var primary: Provider
        get() = Provider.values().firstOrNull { it.name == prefs.get("primary") } ?: Provider.OPENAI
        set(value) {
            prefs.put("primary", value.name)
            if (prefs.get("secondary") == value.name) prefs.put("secondary", "")
            used = null; failedAt.clear(); onChange()
        }

    var secondary: Provider?
        get() = Provider.values().firstOrNull { it.name == prefs.get("secondary") && it != primary }
        set(value) { prefs.put("secondary", if (value == null || value == primary) "" else value.name); onChange() }

    var automatic: Boolean
        get() = prefs.get("automatic") == "true"
        set(value) { prefs.put("automatic", value.toString()); onChange() }

    /** With a single registered key that provider becomes the primary one. */
    private fun adjust() {
        val registered = Provider.values().filter { key(it).isNotEmpty() }
        if (registered.isNotEmpty() && primary !in registered) {
            if (prefs.get("secondary") == registered[0].name) prefs.put("secondary", "")
            prefs.put("primary", registered[0].name)
        }
    }

    fun order(): List<Provider> {
        val list = listOfNotNull(primary, if (automatic) secondary else null).filter { key(it).isNotEmpty() }
        return list.sortedBy { p -> failedAt[p]?.let { clock() - it < 300_000 } ?: false }
    }

    val active: Provider get() { val order = order(); return used?.takeIf { it in order } ?: order.firstOrNull() ?: primary }

    fun state(provider: Provider): ProviderState =
        if (key(provider).isEmpty()) states[provider]?.takeIf { it == ProviderState.INVALID } ?: ProviderState.MISSING
        else states[provider] ?: ProviderState.SAVED

    fun newSession() { failedAt.clear() }

    fun works(provider: Provider) { used = provider; states[provider] = ProviderState.OK; failedAt.remove(provider); onChange() }

    /** Records a failure and returns the provider that should continue, if any. */
    fun failed(failure: ProviderFailure): Provider? {
        states[failure.provider] = failure.state
        var next: Provider? = null
        if (failure.state.switches) {
            failedAt[failure.provider] = clock()
            next = order().firstOrNull { it != failure.provider }
            if (next != null) used = next
        }
        onChange()
        return next
    }

    fun <T> run(block: (Provider, String) -> T): T {
        val order = order()
        if (order.isEmpty()) throw ProviderFailure(ProviderState.MISSING, primary)
        var last: ProviderFailure? = null
        for (provider in order) {
            try {
                return block(provider, key(provider)).also { works(provider) }
            } catch (error: Exception) {
                val failure = classify(error, provider) ?: throw error
                failed(failure)
                last = failure
                if (!failure.state.switches) break
            }
        }
        throw last!!
    }

    /** Lists the models of the account: free of charge. */
    private fun list(provider: Provider, key: String): ProviderState = try {
        val url = if (provider == Provider.GOOGLE) "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000"
        else "https://api.openai.com/v1/models"
        val data = transport.open(url, authHeaders(provider, key), null).json()
        val array = data.optJSONArray("models") ?: data.optJSONArray("data")
        if (array != null) models[provider] = (0 until array.length()).map { i ->
            val model = array.getJSONObject(i)
            model.optString("name").substringAfterLast('/') to (model.optJSONArray("supportedGenerationMethods")?.toString() ?: "generateContent")
        }
        ProviderState.OK
    } catch (error: Exception) { classify(error, provider)?.state ?: ProviderState.UNAVAILABLE }

    /** A rejected key never replaces the stored one. */
    fun save(provider: Provider, value: String): ProviderState {
        val key = value.trim()
        if (key.isEmpty()) return ProviderState.MISSING
        val state = list(provider, key)
        if (state == ProviderState.INVALID) {
            if (key(provider).isEmpty()) states[provider] = state
        } else {
            keys.set(provider, key)
            forget(provider)
            states[provider] = state
            adjust()
        }
        onChange()
        return state
    }

    fun delete(provider: Provider) { keys.set(provider, ""); forget(provider); models.remove(provider); adjust(); onChange() }

    fun test(provider: Provider): ProviderState {
        val key = key(provider)
        if (key.isNotEmpty()) states[provider] = list(provider, key)
        onChange()
        return state(provider)
    }

    private fun forget(provider: Provider) { states.remove(provider); failedAt.remove(provider); if (used == provider) used = null }

    /** Chosen among the models the account declares, so that no retired name is hard coded. */
    fun googleModel(key: String): String {
        if (models[Provider.GOOGLE] == null) list(Provider.GOOGLE, key)
        return chooseModel(models[Provider.GOOGLE].orEmpty())
    }
}

fun chooseModel(models: List<Pair<String, String>>): String {
    val names = models.filter { "generateContent" in it.second }.map { it.first }
    if ("gemini-flash-latest" in names) return "gemini-flash-latest"
    for (pattern in listOf(Regex("gemini-([\\d.]+)-flash"), Regex("gemini-([\\d.]+)-flash-lite"))) {
        val found = names.mapNotNull { name -> pattern.matchEntire(name)?.let { name to it.groupValues[1].split(".").fold(0) { total, part -> total * 100 + (part.toIntOrNull() ?: 0) } * (if ("." in it.groupValues[1]) 1 else 100) } }
        if (found.isNotEmpty()) return found.maxByOrNull { it.second }!!.first
    }
    return names.firstOrNull { it.startsWith("gemini") && !Regex("tts|live|image|embedding|audio|robotics").containsMatchIn(it) } ?: "gemini-flash-latest"
}
