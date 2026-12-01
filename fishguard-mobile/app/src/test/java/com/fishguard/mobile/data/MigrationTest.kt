package com.fishguard.mobile.data

import android.content.Context
import android.database.sqlite.SQLiteDatabase
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** La mise à jour 0.1 → 0.2 garde l'historique et les numéros signalés. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class MigrationTest {

    @Test
    fun `migration 3 vers 4`() = runBlocking {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val name = "migration-test.db"
        context.deleteDatabase(name)
        // Schéma de la version 0.1.0 (base version 3), tel que Room le créait.
        SQLiteDatabase.openOrCreateDatabase(context.getDatabasePath(name).apply { parentFile?.mkdirs() }, null).use { db ->
            db.execSQL("CREATE TABLE IF NOT EXISTS `threats` (`id` INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, `timestamp` INTEGER NOT NULL, `sourceApp` TEXT NOT NULL, `sender` TEXT NOT NULL, `messagePreview` TEXT NOT NULL, `fullMessage` TEXT NOT NULL, `score` INTEGER NOT NULL, `riskLevel` TEXT NOT NULL, `engine` TEXT NOT NULL, `signalsJson` TEXT NOT NULL)")
            db.execSQL("CREATE TABLE IF NOT EXISTS `scam_numbers` (`id` INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, `number` TEXT NOT NULL, `normalizedNumber` TEXT NOT NULL, `note` TEXT NOT NULL, `reportedAt` INTEGER NOT NULL, `source` TEXT NOT NULL, `linkedScore` INTEGER)")
            db.execSQL("INSERT INTO threats (timestamp, sourceApp, sender, messagePreview, fullMessage, score, riskLevel, engine, signalsJson) VALUES (1, 'SMS', '+22890123456', 'x', 'x', 90, 'CRITICAL', 'local', '[{\"category\":\"A\",\"explanation\":\"B\",\"weight\":30}]')")
            db.execSQL("INSERT INTO scam_numbers (number, normalizedNumber, note, reportedAt, source) VALUES ('90123456', '90123456', 'arnaque Flooz', 1, 'MANUAL')")
            db.version = 3
        }

        val room = Room.databaseBuilder(context, AppDatabase::class.java, name)
            .addMigrations(AppDatabase.MIGRATION_3_4)
            .allowMainThreadQueries()
            .build()
        // Ouvre la base et vérifie le schéma attendu par Room (lève une exception sinon).
        assertEquals(1, room.threatDao().getById(1)?.let { 1 } ?: 0)
        assertEquals("arnaque Flooz", room.scamNumberDao().findByAnyKey(Normalize.numberKeys("90 12 34 56"))?.note)
        room.communityDao().insertAll(listOf(CommunityEntryEntity("numero", "+22890000000", "mobile_money", "Mobile Money", 4, null)))
        assertEquals(1, room.communityDao().find("numero", listOf("+22890000000")).size)
        room.close()
    }
}
