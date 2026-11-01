package dev.androidjtools.sync.samplelib

import dev.androidjtools.offline.download.OfflineAsset
import dev.androidjtools.offline.download.OfflineDownloadPhase
import dev.androidjtools.offline.download.OfflineDownloadStore
import dev.androidjtools.remote.samplelib.MobileCredential
import dev.androidjtools.sync.journal.DurableMutationJournal
import dev.androidjtools.sync.journal.FileMutationJournalStorage
import dev.androidjtools.sync.journal.JournalMutation
import dev.androidjtools.sync.journal.JournalMutationState
import java.io.File
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

/**
 * JVM storage upgrade integration: reopen an old v1 SQLite cache and convert the pre-receipt
 * v1 file journal to v2 while retaining the independently stored credential and download state.
 * Not a simulated Android package-manager or Android Keystore upgrade.
 */
class UpgradePreservationTest {
    @get:Rule val temp = TemporaryFolder()

    @Test
    fun priorPersistentStateSurvivesReopenAndJournalFormatUpgrade() {
        val root = temp.newFolder("upgrade")
        val sqliteFile = File(root, "library.sqlite")
        val jdbc = "jdbc:sqlite:" + sqliteFile.absolutePath

        // Old deployed SQL v1 schema, populated without calling today's cache initializer.
        JdbcSqlDatabase(jdbc).use { db ->
            db.transaction { conn ->
                conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
                conn.execute("INSERT INTO meta (key, value) VALUES ('schema_version', '1')")
                conn.execute("INSERT INTO meta (key, value) VALUES ('cursor', 'opaque-cursor')")
                conn.execute("INSERT INTO meta (key, value) VALUES ('authority_generation', 'gen-legacy')")
                conn.execute("INSERT INTO meta (key, value) VALUES ('server_id', 'server-old')")
                conn.execute(
                    "CREATE TABLE entities (" +
                        "entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, revision TEXT NOT NULL, " +
                        "schema_id TEXT NOT NULL, value_json TEXT NOT NULL, PRIMARY KEY (entity_type, entity_id))",
                )
                conn.execute(
                    "INSERT INTO entities VALUES (?, ?, ?, ?, ?)",
                    "asset", "asset-old", "opaque-rev", "sample-lib.asset/v1", "{\"title\":\"kept\"}",
                )
            }
        }

        val journalFile = File(root, "mutation-journal.txt")
        val originalMutation = JournalMutation(
            sequence = 1,
            mutationId = "upgrade-intent-001",
            entityType = "asset",
            entityId = "asset-old",
            baseRevision = "opaque-rev",
            operation = "asset.metadata.patch",
            canonicalPayload = "{\"title\":\"offline edit\"}",
            canonicalProvenance = "{\"origin\":\"user\"}",
            canonicalRequestBody = "",
            createdAtEpochMillis = 123456,
        )
        journalFile.writeText(FileMutationJournalStorage.encodeV1ForMigrationTest(originalMutation))

        val profileDir = File(root, "pairing")
        val profile = SampleLibProfile("https://server.example/sync", "server-old", "principal-1", "install-1")
        SampleLibProfileStore(profileDir, FakeCipher()).save(
            profile, MobileCredential.issued("persistent-secret"),
        )
        val encryptedCredential = File(profileDir, "samplelib-credential.bin").readBytes()
        assertFalse(String(encryptedCredential, Charsets.UTF_8).contains("persistent-secret"))

        val downloadDir = File(root, "downloads")
        val asset = OfflineAsset(
            assetId = "audio-old",
            resourceUri = "original://audio-old",
            contentSha256 = "ab".repeat(32),
            contentLength = 100,
            advertisedEtag = "\"etag-1\"",
        )
        OfflineDownloadStore(downloadDir) { 1000L }.apply {
            ensure(asset)
            update(asset.assetId) { it.copy(
                phase = OfflineDownloadPhase.DOWNLOADING,
                bytesDownloaded = 37,
                pinOwners = setOf("track:asset-old"),
            ) }
        }

        // After an app restart / process upgrade, each independently owned store is re-opened.
        JdbcSqlDatabase(jdbc).use { db ->
            val cache = SqlLibraryCache(db)
            assertEquals(CacheMeta("opaque-cursor", "gen-legacy", "server-old"), cache.meta())
            assertEquals("opaque-rev", cache.entities("asset").single().revision)
            assertEquals("{\"title\":\"kept\"}", cache.entities("asset").single().valueJson)
        }

        val journal = DurableMutationJournal(FileMutationJournalStorage(journalFile))
        assertEquals(JournalMutationState.PENDING, journal.mutation("upgrade-intent-001")?.state)
        assertEquals(originalMutation.canonicalPayload, journal.mutation("upgrade-intent-001")?.canonicalPayload)
        journal.markApplying("upgrade-intent-001")  // Converts file header from v1 to v2.
        assertTrue(journalFile.readText().startsWith("androidjtools-mutation-journal\t2\n"))
        val recovered = DurableMutationJournal(FileMutationJournalStorage(journalFile))
        assertEquals(JournalMutationState.PENDING, recovered.mutation("upgrade-intent-001")?.state)
        assertEquals("opaque-rev", recovered.mutation("upgrade-intent-001")?.baseRevision)

        assertArrayEquals(encryptedCredential, File(profileDir, "samplelib-credential.bin").readBytes())
        val session = SampleLibProfileStore(profileDir, FakeCipher()).load() as StoredSessionResult.Loaded
        assertEquals(profile, session.session.profile)
        assertEquals("persistent-secret", session.session.credential.bearerValue())

        val saved = OfflineDownloadStore(downloadDir).get(asset.assetId)!!
        assertEquals(OfflineDownloadPhase.DOWNLOADING, saved.phase)
        assertEquals(37L, saved.bytesDownloaded)
        assertEquals(setOf("track:asset-old"), saved.pinOwners)
        assertEquals("\"etag-1\"", saved.currentEtag)
    }
}
