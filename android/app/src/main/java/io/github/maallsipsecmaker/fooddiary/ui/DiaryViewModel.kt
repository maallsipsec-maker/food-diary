package io.github.maallsipsecmaker.fooddiary.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import io.github.maallsipsecmaker.fooddiary.data.AppDatabase
import io.github.maallsipsecmaker.fooddiary.data.CachedEntry
import io.github.maallsipsecmaker.fooddiary.data.CachedPhase
import io.github.maallsipsecmaker.fooddiary.data.CachedProfile
import io.github.maallsipsecmaker.fooddiary.data.DomainConstants
import io.github.maallsipsecmaker.fooddiary.data.EntryData
import io.github.maallsipsecmaker.fooddiary.data.OutboxOp
import io.github.maallsipsecmaker.fooddiary.data.Prefs
import io.github.maallsipsecmaker.fooddiary.data.ThemeMode
import io.github.maallsipsecmaker.fooddiary.sync.ApiClient
import io.github.maallsipsecmaker.fooddiary.sync.SyncWorker
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.util.UUID

class DiaryViewModel(app: Application) : AndroidViewModel(app) {
    private val dao = AppDatabase.get(app).dao()

    val isPaired = MutableStateFlow(Prefs.isPaired())
    val selectedProfileId = MutableStateFlow(Prefs.selectedProfileId())
    val syncStatusTick = MutableStateFlow(0)
    val language = MutableStateFlow(Prefs.language())
    val themeMode = MutableStateFlow(Prefs.themeMode())

    fun setLanguage(code: String) {
        Prefs.setLanguage(code)
        language.value = code
    }

    fun setThemeMode(mode: ThemeMode) {
        Prefs.setThemeMode(mode)
        themeMode.value = mode
    }

    val profiles: StateFlow<List<CachedProfile>> = dao.observeProfiles()
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    val outboxCount: StateFlow<Int> = dao.observeOutboxCount()
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), 0)

    val failedCount: StateFlow<Int> = dao.observeFailedCount()
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), 0)

    @OptIn(ExperimentalCoroutinesApi::class)
    val entries: StateFlow<List<CachedEntry>> = selectedProfileId.flatMapLatest { pid ->
        if (pid.isBlank()) flowOf(emptyList()) else dao.observeEntries(pid)
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    @OptIn(ExperimentalCoroutinesApi::class)
    val phases: StateFlow<List<CachedPhase>> = selectedProfileId.flatMapLatest { pid ->
        if (pid.isBlank()) flowOf(emptyList()) else dao.observePhases(pid)
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    fun selectProfile(pid: String) {
        Prefs.setSelectedProfileId(pid)
        selectedProfileId.value = pid
    }

    /** Párosítás + első szinkronizáció (nem standalone: élő szerver nélkül nem lép tovább). */
    fun pairServer(url: String, user: String, pass: String, onResult: (Result<Unit>) -> Unit) {
        viewModelScope.launch {
            val res = withContext(Dispatchers.IO) {
                runCatching {
                    ApiClient.pairAndLogin(url, user, pass)
                    val syncRes = ApiClient.sync(dao.getPendingOps())
                    if (syncRes.profiles.isNotEmpty()) {
                        dao.clearProfiles()
                        dao.insertProfiles(syncRes.profiles)
                        val activePid = Prefs.selectedProfileId().takeIf { id -> syncRes.profiles.any { it.id == id } }
                            ?: syncRes.profiles.first().id
                        Prefs.setSelectedProfileId(activePid)
                        selectedProfileId.value = activePid
                    }
                    dao.deleteOpsById(syncRes.appliedOpIds)
                    for ((opId, err) in syncRes.rejected) dao.markOpFailed(opId, err)
                    val remaining = dao.getAllOutboxOps().map { it.targetId }.toSet()
                    dao.clearSyncedEntries()
                    dao.insertEntries(syncRes.entries.filter { it.id !in remaining })
                    dao.clearSyncedPhases()
                    dao.insertPhases(syncRes.phases.filter { it.id !in remaining })
                    Prefs.setSyncSuccess(System.currentTimeMillis())
                }
            }
            if (res.isSuccess) {
                isPaired.value = true
                syncStatusTick.value++
            }
            onResult(res)
        }
    }

    /** Új vagy módosított bejegyzés mentése (0 ms offline cache + Outbox sorba állítás). */
    fun saveEntry(existingId: String?, data: EntryData) {
        val pid = selectedProfileId.value.ifBlank { profiles.value.firstOrNull()?.id ?: return }
        viewModelScope.launch(Dispatchers.IO) {
            val id = existingId ?: DomainConstants.newHexId16()
            val now = System.currentTimeMillis()
            val jsonStr = data.toServerJson().toString()

            dao.upsertEntry(
                CachedEntry(
                    id = id,
                    profileId = pid,
                    type = data.type,
                    at = data.at,
                    byUser = Prefs.username().ifBlank { "én" },
                    createdAt = now,
                    dataJson = jsonStr,
                    pendingSync = true
                )
            )
            dao.deleteOpsForTarget("entry", id)
            dao.enqueueOp(
                OutboxOp(
                    opId = UUID.randomUUID().toString(),
                    entity = "entry",
                    action = "upsert",
                    targetId = id,
                    profileId = pid,
                    payloadJson = jsonStr,
                    createdAt = now
                )
            )
            syncStatusTick.value++
            SyncWorker.enqueue(getApplication())
        }
    }

    fun deleteEntry(id: String) {
        val pid = selectedProfileId.value
        viewModelScope.launch(Dispatchers.IO) {
            dao.deleteEntryById(id)
            dao.deleteOpsForTarget("entry", id)
            dao.enqueueOp(
                OutboxOp(
                    opId = UUID.randomUUID().toString(),
                    entity = "entry",
                    action = "delete",
                    targetId = id,
                    profileId = pid,
                    payloadJson = "{}",
                    createdAt = System.currentTimeMillis()
                )
            )
            syncStatusTick.value++
            SyncWorker.enqueue(getApplication())
        }
    }

    fun savePhase(kind: String, subject: String, start: String, end: String, notes: String) {
        val pid = selectedProfileId.value.ifBlank { profiles.value.firstOrNull()?.id ?: return }
        viewModelScope.launch(Dispatchers.IO) {
            val id = DomainConstants.newHexId16()
            val now = System.currentTimeMillis()
            val obj = JSONObject()
                .put("kind", kind)
                .put("subject", subject.trim())
                .put("start", start.trim())
                .put("end", end.trim())
                .put("notes", notes.trim())
            val jsonStr = obj.toString()

            dao.upsertPhase(
                CachedPhase(
                    id = id,
                    profileId = pid,
                    kind = kind,
                    subject = subject.trim(),
                    start = start.trim(),
                    end = end.trim(),
                    notes = notes.trim(),
                    pendingSync = true
                )
            )
            dao.deleteOpsForTarget("phase", id)
            dao.enqueueOp(
                OutboxOp(
                    opId = UUID.randomUUID().toString(),
                    entity = "phase",
                    action = "upsert",
                    targetId = id,
                    profileId = pid,
                    payloadJson = jsonStr,
                    createdAt = now
                )
            )
            syncStatusTick.value++
            SyncWorker.enqueue(getApplication())
        }
    }

    fun deletePhase(id: String) {
        val pid = selectedProfileId.value
        viewModelScope.launch(Dispatchers.IO) {
            dao.deletePhaseById(id)
            dao.deleteOpsForTarget("phase", id)
            dao.enqueueOp(
                OutboxOp(
                    opId = UUID.randomUUID().toString(),
                    entity = "phase",
                    action = "delete",
                    targetId = id,
                    profileId = pid,
                    payloadJson = "{}",
                    createdAt = System.currentTimeMillis()
                )
            )
            syncStatusTick.value++
            SyncWorker.enqueue(getApplication())
        }
    }

    fun triggerManualSync() {
        syncStatusTick.value++
        SyncWorker.enqueue(getApplication())
    }

    fun unpairAndClear() {
        viewModelScope.launch(Dispatchers.IO) {
            dao.clearAllOutbox()
            dao.clearAllEntries()
            dao.clearAllPhases()
            dao.clearProfiles()
            Prefs.clearPairing()
            selectedProfileId.value = ""
            isPaired.value = false
        }
    }
}
