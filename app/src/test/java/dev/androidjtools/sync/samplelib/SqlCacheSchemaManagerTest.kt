package dev.androidjtools.sync.samplelib

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class SqlCacheSchemaManagerTest {
    private fun legacy(db: JdbcSqlDatabase, marker: String? = "1") {
        db.transaction { conn ->
            conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
            if (marker != null) conn.execute("INSERT INTO meta VALUES ('schema_version', ?)", marker)
            conn.execute("INSERT INTO meta VALUES ('cursor', 'saved-cursor')")
            conn.execute(
                "CREATE TABLE entities (entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, " +
                    "revision TEXT NOT NULL, schema_id TEXT NOT NULL, value_json TEXT NOT NULL, " +
                    "PRIMARY KEY (entity_type, entity_id))",
            )
            conn.execute("INSERT INTO entities VALUES ('asset', 'a1', 'r1', 's', '{\"value\":1}')")
        }
    }

    private fun snapshot(db: JdbcSqlDatabase): Pair<List<Pair<String?, String?>>, List<String?>> =
        db.transaction { conn ->
            val meta = conn.query("SELECT key, value FROM meta ORDER BY key") {
                it.string(0) to it.string(1)
            }
            val entities = conn.query("SELECT value_json FROM entities") { it.string(0) }
            meta to entities
        }

    @Test fun v1SchemaReopenIsAnIdempotentNoOp() {
        JdbcSqlDatabase().use { db ->
            legacy(db)
            val before = snapshot(db)
            db.transaction { SqlCacheSchemaManager().ensure(it) }
            db.transaction { SqlCacheSchemaManager().ensure(it) }
            assertEquals(before, snapshot(db))
        }
    }

    @Test fun simulatedFutureStepPreservesCacheAndCursor() {
        JdbcSqlDatabase().use { db ->
            legacy(db)
            val schema = SqlCacheSchemaManager(2, listOf(SqlCacheMigration(1, 2) {
                it.execute("ALTER TABLE entities ADD COLUMN extra TEXT DEFAULT 'kept'")
            }))
            db.transaction { schema.ensure(it) }
            val snap = snapshot(db)
            assertEquals(listOf("{\"value\":1}"), snap.second)
            assertTrue(snap.first.contains("cursor" to "saved-cursor"))
            assertTrue(snap.first.contains("schema_version" to "2"))
            db.transaction { schema.ensure(it) }
            assertEquals(snap, snapshot(db))
        }
    }

    @Test fun migrationFailureRollsBackAllDDLAndMetadataWrites() {
        JdbcSqlDatabase().use { db ->
            legacy(db)
            val before = snapshot(db)
            val schema = SqlCacheSchemaManager(2, listOf(SqlCacheMigration(1, 2) { conn ->
                conn.execute("ALTER TABLE entities ADD COLUMN transient_column TEXT")
                error("migration failed")
            }))
            assertThrows(IllegalStateException::class.java) {
                db.transaction { schema.ensure(it) }
            }
            assertEquals(before, snapshot(db))
            val columns = db.transaction { conn ->
                conn.query("PRAGMA table_info(entities)") { it.string(1) }
            }
            assertTrue("transient_column" !in columns)
        }
    }

    @Test fun missingStepAndFutureMarkerFailWithoutDataLoss() {
        for (marker in listOf("0", "2", "bogus", "1")) {
            JdbcSqlDatabase().use { db ->
                legacy(db, marker)
                val before = snapshot(db)
                val schema = if (marker == "1") SqlCacheSchemaManager(2) else SqlCacheSchemaManager()
                assertThrows(IllegalStateException::class.java) {
                    db.transaction { schema.ensure(it) }
                }
                assertEquals(before, snapshot(db))
            }
        }
    }

    @Test fun missingVersionMarkerButExistingDataFailsClosed() {
        JdbcSqlDatabase().use { db ->
            legacy(db, null)
            val before = snapshot(db)
            assertThrows(IllegalStateException::class.java) {
                db.transaction { SqlCacheSchemaManager().ensure(it) }
            }
            assertEquals(before, snapshot(db))
        }
    }

    @Test fun freshDatabaseIsInitializedOnce() {
        JdbcSqlDatabase().use { db ->
            db.transaction { SqlCacheSchemaManager().ensure(it) }
            assertTrue(SqlLibraryCache(db).entities("asset").isEmpty())
        }
    }
}
