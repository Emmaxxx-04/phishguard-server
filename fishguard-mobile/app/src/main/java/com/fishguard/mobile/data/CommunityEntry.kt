package com.fishguard.mobile.data

import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Transaction
import kotlinx.coroutines.flow.Flow

/**
 * Copie locale de la liste noire communautaire du site (GET /api/liste-noire) :
 * liens et numéros confirmés par au moins trois comptes ou par la modération.
 * Gardée sur le téléphone pour filtrer un appel avant qu'il sonne, même hors ligne.
 *
 * `kind` : "numero" (valeur au format +22890123456) ou "lien" (nom de domaine,
 * ou domaine + chemin pour un raccourcisseur).
 */
@Entity(tableName = "community_entries", primaryKeys = ["kind", "value"])
data class CommunityEntryEntity(
    val kind: String,
    val value: String,
    val category: String?,
    val categoryLabel: String?,
    val reports: Int,
    val lastReportAt: String?
)

@Dao
abstract class CommunityDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    abstract suspend fun insertAll(entries: List<CommunityEntryEntity>)

    @Query("DELETE FROM community_entries")
    abstract suspend fun clear()

    /** Remplace toute la liste : une fiche retirée du site disparaît aussi du téléphone. */
    @Transaction
    open suspend fun replaceAll(entries: List<CommunityEntryEntity>) {
        clear()
        insertAll(entries)
    }

    @Query("SELECT * FROM community_entries WHERE kind = :kind AND value IN (:values)")
    abstract suspend fun find(kind: String, values: List<String>): List<CommunityEntryEntity>

    @Query("SELECT COUNT(*) FROM community_entries WHERE kind = :kind")
    abstract fun observeCount(kind: String): Flow<Int>

    @Query("SELECT * FROM community_entries WHERE value LIKE '%' || :query || '%' ORDER BY reports DESC LIMIT 30")
    abstract suspend fun search(query: String): List<CommunityEntryEntity>
}
