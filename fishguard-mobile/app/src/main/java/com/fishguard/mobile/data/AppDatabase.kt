package com.fishguard.mobile.data

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

@Database(
    entities = [ThreatEntity::class, ScamNumberEntity::class, CommunityEntryEntity::class],
    version = 4,
    exportSchema = false
)
abstract class AppDatabase : RoomDatabase() {
    abstract fun threatDao(): ThreatDao
    abstract fun scamNumberDao(): ScamNumberDao
    abstract fun communityDao(): CommunityDao

    companion object {
        @Volatile private var INSTANCE: AppDatabase? = null

        /** 3 → 4 : liste noire communautaire. Garde l'historique et les numéros signalés. */
        val MIGRATION_3_4 = object : Migration(3, 4) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL(
                    "CREATE TABLE IF NOT EXISTS `community_entries` (`kind` TEXT NOT NULL, `value` TEXT NOT NULL, " +
                        "`category` TEXT, `categoryLabel` TEXT, `reports` INTEGER NOT NULL, `lastReportAt` TEXT, " +
                        "PRIMARY KEY(`kind`, `value`))"
                )
            }
        }

        fun getInstance(context: Context): AppDatabase {
            return INSTANCE ?: synchronized(this) {
                INSTANCE ?: Room.databaseBuilder(
                    context.applicationContext,
                    AppDatabase::class.java,
                    "fishguard.db"
                )
                    .addMigrations(MIGRATION_3_4)
                    .fallbackToDestructiveMigration()
                    .build().also { INSTANCE = it }
            }
        }
    }
}
