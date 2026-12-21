package com.deltax.translator

enum class RestartMode { WRITING, CONVERSATION, LIVE_DISCOURSE, PREPARED_DISCOURSE, MEETING }
enum class RestartLanguage(val code: String) { SPANISH("es"), ENGLISH("en"), QUECHUA("qu"), NAHUATL("nah"), HAITIAN("ht") }
enum class RestartPhase { IDLE, PREPARING, ACTIVE, PAUSED, COMPLETE, ERROR }
data class RestartSession(
    val mode: RestartMode = RestartMode.WRITING,
    val source: RestartLanguage = RestartLanguage.SPANISH,
    val target: RestartLanguage = RestartLanguage.ENGLISH,
    val phase: RestartPhase = RestartPhase.IDLE,
    val original: String = "",
    val translated: String = "",
    val error: String? = null
) {
    val supported: Boolean get() = source != target &&
        (source == RestartLanguage.SPANISH || target == RestartLanguage.SPANISH) &&
        (mode == RestartMode.WRITING || setOf(source,target) == setOf(RestartLanguage.SPANISH,RestartLanguage.ENGLISH))
    fun start(): RestartSession {
        require(phase == RestartPhase.IDLE || phase == RestartPhase.COMPLETE || phase == RestartPhase.ERROR)
        require(supported)
        return copy(phase = RestartPhase.PREPARING, error = null, translated = "")
    }
    fun ready(): RestartSession { require(phase == RestartPhase.PREPARING); return copy(phase = RestartPhase.ACTIVE) }
    fun pause(): RestartSession { require(phase == RestartPhase.ACTIVE); return copy(phase = RestartPhase.PAUSED) }
    fun resume(): RestartSession { require(phase == RestartPhase.PAUSED); return copy(phase = RestartPhase.ACTIVE) }
    fun stop(): RestartSession = copy(phase = RestartPhase.IDLE)
    fun finish(): RestartSession { require(phase == RestartPhase.ACTIVE); return copy(phase = RestartPhase.COMPLETE) }
    fun fail(message: String): RestartSession = copy(phase = RestartPhase.ERROR, error = message)
}
