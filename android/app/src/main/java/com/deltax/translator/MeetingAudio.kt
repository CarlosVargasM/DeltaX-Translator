package com.deltax.translator

import android.content.Context
import android.media.AudioManager
import android.media.AudioDeviceInfo
import android.os.Build

class MeetingAudio(context: Context) {
    private val manager = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
    data class Device(val id: Int, val label: String)
    private var previousMode = AudioManager.MODE_NORMAL
    private var active = false
    var selectedId: Int? = null
        private set
    private fun endpoints(): List<AudioDeviceInfo> {
        if (Build.VERSION.SDK_INT < 31) return emptyList()
        return runCatching { manager.availableCommunicationDevices }.getOrDefault(emptyList())
    }
    fun devices(): List<Device> = endpoints().map { d ->
        val type = when(d.type) {
            AudioDeviceInfo.TYPE_BUILTIN_SPEAKER -> "Altavoz del teléfono"
            AudioDeviceInfo.TYPE_BUILTIN_EARPIECE -> "Auricular del teléfono"
            AudioDeviceInfo.TYPE_USB_DEVICE, AudioDeviceInfo.TYPE_USB_HEADSET -> "USB"
            AudioDeviceInfo.TYPE_BLUETOOTH_SCO, AudioDeviceInfo.TYPE_BLE_HEADSET, AudioDeviceInfo.TYPE_BLE_SPEAKER -> "Bluetooth"
            AudioDeviceInfo.TYPE_WIRED_HEADSET, AudioDeviceInfo.TYPE_WIRED_HEADPHONES -> "Auriculares"
            else -> "Audio"
        }
        val external = d.type != AudioDeviceInfo.TYPE_BUILTIN_SPEAKER && d.type != AudioDeviceInfo.TYPE_BUILTIN_EARPIECE
        val name = d.productName.toString().trim()
        Device(d.id, if (external && name.isNotBlank() && name != type) "$type · $name" else type)
    }
    fun select(id: Int): Boolean {
        if (active || endpoints().none { it.id == id }) return false
        selectedId = id
        return true
    }
    fun chosenLabel(): String? = devices().firstOrNull { it.id == selectedId }?.label
    fun start(): Boolean {
        if (Build.VERSION.SDK_INT < 31) return false
        val available = endpoints()
        val preferred = selectedId?.let { id -> available.firstOrNull { it.id == id } }
        if (selectedId != null && preferred == null) return false
        val endpoint = preferred ?: available.firstOrNull {
            it.type == AudioDeviceInfo.TYPE_USB_HEADSET || it.type == AudioDeviceInfo.TYPE_USB_DEVICE ||
            it.type == AudioDeviceInfo.TYPE_BLUETOOTH_SCO || it.type == AudioDeviceInfo.TYPE_BLE_HEADSET ||
            it.type == AudioDeviceInfo.TYPE_WIRED_HEADSET
        } ?: available.firstOrNull { it.type == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER } ?: return false
        previousMode = manager.mode
        return try {
            manager.mode = AudioManager.MODE_IN_COMMUNICATION
            active = manager.setCommunicationDevice(endpoint)
            if (active) selectedId = endpoint.id else manager.mode = previousMode
            active
        } catch (_: RuntimeException) { runCatching { manager.mode = previousMode }; false }
    }
    fun stop() {
        if (active && Build.VERSION.SDK_INT >= 31) {
            runCatching { manager.clearCommunicationDevice() }
            runCatching { manager.mode = previousMode }
        }
        active = false
    }
}
