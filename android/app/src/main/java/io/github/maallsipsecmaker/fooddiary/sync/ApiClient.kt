package io.github.maallsipsecmaker.fooddiary.sync

import io.github.maallsipsecmaker.fooddiary.data.CachedEntry
import io.github.maallsipsecmaker.fooddiary.data.CachedPhase
import io.github.maallsipsecmaker.fooddiary.data.CachedProfile
import io.github.maallsipsecmaker.fooddiary.data.OutboxOp
import io.github.maallsipsecmaker.fooddiary.data.Prefs
import io.github.maallsipsecmaker.fooddiary.i18n.I18n
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.TimeUnit

class AuthExpiredException(msg: String) : Exception(msg)
class ServerException(msg: String) : Exception(msg)

data class SyncResult(
    val appliedOpIds: List<String>,
    /** opId -> a szerver hibaüzenete (az adat nem került be; a művelet a telefonon marad, javításra vár) */
    val rejected: Map<String, String>,
    val profiles: List<CachedProfile>,
    val entries: List<CachedEntry>,
    val phases: List<CachedPhase>
)

object ApiClient {
    /** Hibaüzenet a felület nyelvén */
    private fun msg(key: String, vararg p: Pair<String, Any?>) = I18n.t(Prefs.language(), key, *p)

    private val JSON_MEDIA = "application/json; charset=utf-8".toMediaType()

    private val client = OkHttpClient.Builder()
        .connectTimeout(12, TimeUnit.SECONDS)
        .readTimeout(25, TimeUnit.SECONDS)
        .writeTimeout(25, TimeUnit.SECONDS)
        .build()

    /** Párosítás és belépés a szerverre (nem standalone: élő szerverkapcsolat kell hozzá). */
    fun pairAndLogin(rawUrl: String, username: String, password: String): String {
        val baseUrl = rawUrl.trim().trimEnd('/')
        if (!baseUrl.startsWith("https://")) {
            throw ServerException(msg("and.errHttps"))
        }

        // 1. Healthcheck
        val healthReq = Request.Builder().url("$baseUrl/healthz").get().build()
        client.newCall(healthReq).execute().use { resp ->
            if (!resp.isSuccessful) {
                throw ServerException(msg("and.errHealth", "code" to resp.code))
            }
        }

        // 2. POST /api/login
        val body = JSONObject()
            .put("username", username.trim())
            .put("password", password)
            .put("remember", true)
            .toString()
            .toRequestBody(JSON_MEDIA)

        val loginReq = Request.Builder()
            .url("$baseUrl/api/login")
            .post(body)
            .build()

        client.newCall(loginReq).execute().use { resp ->
            val respText = resp.body?.string().orEmpty()
            // a szerver magyar hibaszövege helyett a státuszkód szerinti fordítás (mint a webes belépésnél)
            if (resp.code == 429) throw ServerException(msg("login.err.tooMany"))
            if (resp.code == 401) throw ServerException(msg("login.err.bad"))
            if (!resp.isSuccessful) throw ServerException(msg("login.err.failed") + " (HTTP ${resp.code})")

            // Set-Cookie fejlécből a naplo_sid süti kinyerése (authMode=none esetén "none-session")
            val cookies = resp.headers("Set-Cookie")
            val sidCookie = cookies.firstOrNull { it.startsWith("naplo_sid=") }
                ?.substringBefore(";")
                ?: "auth_mode=none"

            Prefs.savePairing(baseUrl, username, sidCookie)
            return sidCookie
        }
    }

    /** Csak olvasható megosztó link az orvosnak (POST /api/shares): a teljes URL és a lejárat (ms). */
    fun createShare(days: Int, profileId: String): Pair<String, Long> {
        val baseUrl = Prefs.serverUrl()
        val cookie = Prefs.sessionCookie()
        if (baseUrl.isBlank() || cookie.isBlank()) throw AuthExpiredException(msg("and.errNoServer"))
        val body = JSONObject().put("days", days).put("profile", profileId).toString().toRequestBody(JSON_MEDIA)
        val req = Request.Builder().url("$baseUrl/api/shares").post(body)
        if (cookie.startsWith("naplo_sid=")) req.header("Cookie", cookie)
        client.newCall(req.build()).execute().use { resp ->
            if (resp.code == 401) throw AuthExpiredException(msg("and.errSession"))
            if (!resp.isSuccessful) throw ServerException(msg("share.createFailed") + " (HTTP ${resp.code})")
            val o = JSONObject(resp.body?.string().orEmpty())
            return "$baseUrl/r/" + o.getString("token") to o.getLong("exp")
        }
    }

    /** Kötegelt Outbox feltöltés + teljes állapot letöltése (/api/sync). */
    fun sync(ops: List<OutboxOp>): SyncResult {
        val baseUrl = Prefs.serverUrl()
        val cookie = Prefs.sessionCookie()
        if (baseUrl.isBlank() || cookie.isBlank()) {
            throw AuthExpiredException(msg("and.errNoServer"))
        }

        val opsArr = JSONArray()
        for (op in ops) {
            val item = JSONObject()
                .put("opId", op.opId)
                .put("entity", op.entity)
                .put("action", op.action)
                .put("id", op.targetId)
                .put("profile", op.profileId)
                .put("createdAt", op.createdAt)
            if (op.action == "upsert") {
                item.put("data", JSONObject(op.payloadJson))
            }
            opsArr.put(item)
        }

        val reqJson = JSONObject().put("ops", opsArr).toString()
        val reqBuilder = Request.Builder()
            .url("$baseUrl/api/sync")
            .post(reqJson.toRequestBody(JSON_MEDIA))
        if (cookie.startsWith("naplo_sid=")) {
            reqBuilder.header("Cookie", cookie)
        }

        client.newCall(reqBuilder.build()).execute().use { resp ->
            if (resp.code == 401) {
                throw AuthExpiredException(msg("and.errSession"))
            }
            val text = resp.body?.string().orEmpty()
            if (!resp.isSuccessful) {
                throw IOException(msg("and.errSync", "code" to resp.code))
            }

            val root = JSONObject(text)
            val appliedArr = root.optJSONArray("applied") ?: JSONArray()
            val rejectedArr = root.optJSONArray("rejected") ?: JSONArray()
            val appliedIds = mutableListOf<String>()
            for (i in 0 until appliedArr.length()) {
                appliedIds.add(appliedArr.getString(i))
            }
            val rejected = mutableMapOf<String, String>()
            for (i in 0 until rejectedArr.length()) {
                val rObj = rejectedArr.optJSONObject(i) ?: continue
                val rId = rObj.optString("opId")
                if (rId.isNotBlank()) rejected[rId] = rObj.optString("error").ifBlank { "elutasítva" }
            }

            val profilesArr = root.optJSONArray("profiles") ?: JSONArray()
            val profiles = (0 until profilesArr.length()).map { idx ->
                val p = profilesArr.getJSONObject(idx)
                CachedProfile(
                    id = p.getString("id"),
                    name = p.getString("name"),
                    sortOrder = idx
                )
            }

            val defaultProfileId = profiles.firstOrNull()?.id ?: ""
            val entriesArr = root.optJSONArray("entries") ?: JSONArray()
            val entries = (0 until entriesArr.length()).map { idx ->
                val e = entriesArr.getJSONObject(idx)
                val id = e.getString("id")
                val profileId = e.optString("profile", "").ifBlank { defaultProfileId }
                val type = e.optString("type", "meal")
                val at = e.optString("at", "")
                val by = e.optString("by", "")
                val created = e.optLong("createdAt", 0L)
                CachedEntry(
                    id = id,
                    profileId = profileId,
                    type = type,
                    at = at,
                    byUser = by,
                    createdAt = created,
                    dataJson = e.toString(),
                    pendingSync = false
                )
            }

            val phasesArr = root.optJSONArray("phases") ?: JSONArray()
            val phases = (0 until phasesArr.length()).map { idx ->
                val ph = phasesArr.getJSONObject(idx)
                CachedPhase(
                    id = ph.getString("id"),
                    profileId = ph.optString("profile", "").ifBlank { defaultProfileId },
                    kind = ph.optString("kind", "elim"),
                    subject = ph.optString("subject", ""),
                    start = ph.optString("start", ""),
                    end = ph.optString("end", ""),
                    notes = ph.optString("notes", ""),
                    pendingSync = false
                )
            }

            return SyncResult(
                appliedOpIds = appliedIds,
                rejected = rejected,
                profiles = profiles,
                entries = entries,
                phases = phases
            )
        }
    }
}
