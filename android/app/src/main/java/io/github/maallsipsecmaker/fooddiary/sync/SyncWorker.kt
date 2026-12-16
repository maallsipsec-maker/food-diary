package io.github.maallsipsecmaker.fooddiary.sync

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import io.github.maallsipsecmaker.fooddiary.data.AppDatabase
import io.github.maallsipsecmaker.fooddiary.data.Prefs
import io.github.maallsipsecmaker.fooddiary.i18n.I18n
import java.util.concurrent.TimeUnit

class SyncWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        if (!Prefs.isPaired()) return Result.success()
        val dao = AppDatabase.get(applicationContext).dao()

        return try {
            val pending = dao.getPendingOps()
            val res = ApiClient.sync(pending)

            if (res.appliedOpIds.isNotEmpty()) {
                dao.deleteOpsById(res.appliedOpIds)
            }
            // Elutasított művelet: nem dobjuk el (az adat elveszne), hanem megjelöljük; a felület jelzi
            for ((opId, err) in res.rejected) {
                dao.markOpFailed(opId, err)
            }

            // Friss szerverállapot mentése a helyi cache-be
            if (res.profiles.isNotEmpty()) {
                dao.clearProfiles()
                dao.insertProfiles(res.profiles)
                if (Prefs.selectedProfileId().isBlank() || res.profiles.none { it.id == Prefs.selectedProfileId() }) {
                    Prefs.setSelectedProfileId(res.profiles.first().id)
                }
            }

            // A még fel nem töltött (időközben létrehozott) elemek megmaradnak, a szinkronizáltak frissülnek
            val remainingTargetIds = dao.getAllOutboxOps().map { it.targetId }.toSet()
            dao.clearSyncedEntries()
            dao.insertEntries(res.entries.filter { it.id !in remainingTargetIds })

            dao.clearSyncedPhases()
            dao.insertPhases(res.phases.filter { it.id !in remainingTargetIds })

            Prefs.setSyncSuccess(System.currentTimeMillis())
            if (res.rejected.isNotEmpty()) {
                Prefs.setSyncError(I18n.t(Prefs.language(), "and.rejected", "e" to res.rejected.values.first()))
            }
            Result.success()
        } catch (e: AuthExpiredException) {
            Prefs.setSyncError(e.message ?: I18n.t(Prefs.language(), "and.errSession"), authFailed = true)
            Result.failure()
        } catch (e: Exception) {
            Prefs.setSyncError(e.message ?: I18n.t(Prefs.language(), "and.errNetwork"), authFailed = false)
            Result.retry()
        }
    }

    companion object {
        private const val UNIQUE_NAME = "food_diary_outbox_sync"

        fun enqueue(context: Context) {
            val req = OneTimeWorkRequestBuilder<SyncWorker>()
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(NetworkType.CONNECTED)
                        .build()
                )
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 20, TimeUnit.SECONDS)
                .build()

            WorkManager.getInstance(context).enqueueUniqueWork(
                UNIQUE_NAME,
                ExistingWorkPolicy.APPEND_OR_REPLACE,
                req
            )
        }
    }
}
