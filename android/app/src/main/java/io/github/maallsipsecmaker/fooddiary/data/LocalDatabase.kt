package io.github.maallsipsecmaker.fooddiary.data

import android.content.Context
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Room
import androidx.room.RoomDatabase
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "cached_profiles")
data class CachedProfile(
    @PrimaryKey val id: String,
    val name: String,
    val sortOrder: Int
)

@Entity(tableName = "cached_entries")
data class CachedEntry(
    @PrimaryKey val id: String,
    val profileId: String,
    val type: String,        // "meal" | "symptom" | "stool"
    val at: String,          // "YYYY-MM-DDTHH:MM"
    val byUser: String,
    val createdAt: Long,
    val dataJson: String,    // Teljes szerver-kompatibilis JSON
    val pendingSync: Boolean = false
)

@Entity(tableName = "cached_phases")
data class CachedPhase(
    @PrimaryKey val id: String,
    val profileId: String,
    val kind: String,        // "elim" | "reintro" | "treat"
    val subject: String,
    val start: String,
    val end: String,
    val notes: String,
    val pendingSync: Boolean = false
)

@Entity(tableName = "outbox_ops")
data class OutboxOp(
    @PrimaryKey(autoGenerate = true) val seq: Long = 0,
    val opId: String,
    val entity: String,      // "entry" | "phase"
    val action: String,      // "upsert" | "delete"
    val targetId: String,    // 16-char hex ID
    val profileId: String,
    val payloadJson: String, // JSON object for upsert, "{}" for delete
    val createdAt: Long,
    /** A szerver elutasította (hibaüzenet). Nem küldjük újra; a tétel szerkesztése vagy törlése váltja ki. */
    val failedError: String? = null
)

@Dao
interface DiaryDao {
    // Profiles
    @Query("SELECT * FROM cached_profiles ORDER BY sortOrder ASC")
    fun observeProfiles(): Flow<List<CachedProfile>>

    @Query("SELECT * FROM cached_profiles ORDER BY sortOrder ASC")
    suspend fun getProfiles(): List<CachedProfile>

    @Query("DELETE FROM cached_profiles")
    suspend fun clearProfiles()

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertProfiles(items: List<CachedProfile>)

    // Entries
    @Query("SELECT * FROM cached_entries WHERE profileId = :profileId ORDER BY at DESC, createdAt DESC")
    fun observeEntries(profileId: String): Flow<List<CachedEntry>>

    @Query("SELECT * FROM cached_entries WHERE id = :id LIMIT 1")
    suspend fun getEntryById(id: String): CachedEntry?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertEntry(item: CachedEntry)

    @Query("DELETE FROM cached_entries WHERE id = :id")
    suspend fun deleteEntryById(id: String)

    @Query("DELETE FROM cached_entries WHERE pendingSync = 0")
    suspend fun clearSyncedEntries()

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertEntries(items: List<CachedEntry>)

    // Phases
    @Query("SELECT * FROM cached_phases WHERE profileId = :profileId ORDER BY start DESC")
    fun observePhases(profileId: String): Flow<List<CachedPhase>>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertPhase(item: CachedPhase)

    @Query("DELETE FROM cached_phases WHERE id = :id")
    suspend fun deletePhaseById(id: String)

    @Query("DELETE FROM cached_phases WHERE pendingSync = 0")
    suspend fun clearSyncedPhases()

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertPhases(items: List<CachedPhase>)

    // Outbox
    @Query("SELECT COUNT(*) FROM outbox_ops WHERE failedError IS NULL")
    fun observeOutboxCount(): Flow<Int>

    @Query("SELECT COUNT(*) FROM outbox_ops WHERE failedError IS NOT NULL")
    fun observeFailedCount(): Flow<Int>

    @Query("SELECT * FROM outbox_ops ORDER BY seq ASC")
    suspend fun getAllOutboxOps(): List<OutboxOp>

    /** Feltöltendő műveletek (a szerver által elutasítottak nélkül). */
    @Query("SELECT * FROM outbox_ops WHERE failedError IS NULL ORDER BY seq ASC")
    suspend fun getPendingOps(): List<OutboxOp>

    @Query("UPDATE outbox_ops SET failedError = :error WHERE opId = :opId")
    suspend fun markOpFailed(opId: String, error: String)

    /** Ugyanarra a tételre vonatkozó korábbi (függő vagy elutasított) műveletek: az új mentés felváltja őket. */
    @Query("DELETE FROM outbox_ops WHERE entity = :entity AND targetId = :targetId")
    suspend fun deleteOpsForTarget(entity: String, targetId: String)

    @Query("DELETE FROM cached_entries")
    suspend fun clearAllEntries()

    @Query("DELETE FROM cached_phases")
    suspend fun clearAllPhases()

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun enqueueOp(op: OutboxOp)

    @Query("DELETE FROM outbox_ops WHERE opId IN (:opIds)")
    suspend fun deleteOpsById(opIds: List<String>)

    @Query("DELETE FROM outbox_ops")
    suspend fun clearAllOutbox()
}

@Database(
    entities = [CachedProfile::class, CachedEntry::class, CachedPhase::class, OutboxOp::class],
    version = 2,
    exportSchema = false
)
abstract class AppDatabase : RoomDatabase() {
    abstract fun dao(): DiaryDao

    companion object {
        @Volatile private var INSTANCE: AppDatabase? = null

        fun get(context: Context): AppDatabase {
            return INSTANCE ?: synchronized(this) {
                INSTANCE ?: Room.databaseBuilder(
                    context.applicationContext,
                    AppDatabase::class.java,
                    "food_diary_cache.db"
                ).fallbackToDestructiveMigrationFrom(1).build().also { INSTANCE = it }
            }
        }
    }
}
