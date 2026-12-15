package io.github.maallsipsecmaker.fooddiary.data

import android.content.Context
import android.content.SharedPreferences

object Prefs {
    private lateinit var sp: SharedPreferences

    fun init(context: Context) {
        sp = context.applicationContext.getSharedPreferences("food_diary_prefs", Context.MODE_PRIVATE)
    }

    fun serverUrl(): String = sp.getString("server_url", "")?.trim()?.trimEnd('/') ?: ""
    fun username(): String = sp.getString("username", "") ?: ""
    fun sessionCookie(): String = sp.getString("session_cookie", "") ?: ""
    fun selectedProfileId(): String = sp.getString("selected_profile", "") ?: ""
    fun lastSyncAt(): Long = sp.getLong("last_sync_at", 0L)
    fun lastSyncError(): String = sp.getString("last_sync_error", "") ?: ""
    fun authExpired(): Boolean = sp.getBoolean("auth_expired", false)

    fun isPaired(): Boolean = serverUrl().isNotBlank() && sessionCookie().isNotBlank()

    fun savePairing(url: String, user: String, cookie: String) {
        sp.edit()
            .putString("server_url", url.trim().trimEnd('/'))
            .putString("username", user.trim())
            .putString("session_cookie", cookie)
            .putBoolean("auth_expired", false)
            .putString("last_sync_error", "")
            .apply()
    }

    fun updateCookie(cookie: String) {
        sp.edit().putString("session_cookie", cookie).putBoolean("auth_expired", false).apply()
    }

    fun setSelectedProfileId(id: String) {
        sp.edit().putString("selected_profile", id).apply()
    }

    fun setSyncSuccess(ts: Long) {
        sp.edit()
            .putLong("last_sync_at", ts)
            .putString("last_sync_error", "")
            .putBoolean("auth_expired", false)
            .apply()
    }

    fun setSyncError(msg: String, authFailed: Boolean = false) {
        sp.edit()
            .putString("last_sync_error", msg)
            .putBoolean("auth_expired", authFailed)
            .apply()
    }

    fun clearPairing() {
        sp.edit().clear().apply()
    }
}
