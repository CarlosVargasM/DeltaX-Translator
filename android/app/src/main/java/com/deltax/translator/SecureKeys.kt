package com.deltax.translator

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** API keys encrypted with a key that never leaves Android Keystore. */
class SecureKeys(context: Context) : Keys, Preferences {
    private val stored = context.getSharedPreferences("credentials", Context.MODE_PRIVATE)
    private val cache = java.util.concurrent.ConcurrentHashMap<Provider, String>()
    // "api" is the name already used by earlier versions for the OpenAI key.
    private fun name(provider: Provider) = if (provider == Provider.OPENAI) "api" else "api_google"

    private fun master(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey("translator-api", null) as? SecretKey)?.let { return it }
        return KeyGenerator.getInstance("AES", "AndroidKeyStore").apply {
            init(KeyGenParameterSpec.Builder("translator-api", KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes("GCM").setEncryptionPaddings("NoPadding").build())
        }.generateKey()
    }

    override fun get(provider: Provider): String = cache.getOrPut(provider) {
        runCatching {
            val value = stored.getString(name(provider), null) ?: return@runCatching ""
            val bytes = Base64.decode(value, Base64.DEFAULT)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, master(), GCMParameterSpec(128, bytes.copyOfRange(0, 12)))
            String(cipher.doFinal(bytes.copyOfRange(12, bytes.size)), Charsets.UTF_8)
        }.getOrDefault("")
    }

    override fun set(provider: Provider, value: String) {
        if (value.isEmpty()) stored.edit().remove(name(provider)).commit()
        else {
            val cipher = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.ENCRYPT_MODE, master()) }
            val encrypted = Base64.encodeToString(cipher.iv + cipher.doFinal(value.toByteArray(Charsets.UTF_8)), Base64.NO_WRAP)
            check(stored.edit().putString(name(provider), encrypted).commit())
        }
        cache[provider] = value
    }

    override fun get(name: String): String = stored.getString("pref_$name", "") ?: ""
    override fun put(name: String, value: String) { stored.edit().putString("pref_$name", value).apply() }
}
