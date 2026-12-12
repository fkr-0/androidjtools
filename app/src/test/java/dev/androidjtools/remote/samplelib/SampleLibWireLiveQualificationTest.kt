package dev.androidjtools.remote.samplelib

import java.time.Instant
import java.util.UUID
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import kotlinx.serialization.json.put
import org.junit.Assert.*
import org.junit.Assume.assumeTrue
import org.junit.Test

/** Actual production HTTP transport against the disposable Sample Lib seed.
 * No Android device, mocked transport, production server or model execution.
 */
class SampleLibWireLiveQualificationTest {
    private val url = System.getenv("SAMPLE_LIB_LIVE_URL").orEmpty()
    private val code = System.getenv("SAMPLE_LIB_LIVE_PAIRING_CODE").orEmpty()
    private val installation = "wire-" + UUID.randomUUID()
    private fun transport(): SampleLibHttpTransport {
        assumeTrue("disposable loopback server required", url.startsWith("http://127.0.0.1:") && code.isNotBlank())
        return SampleLibHttpTransport(url)
    }
    private fun client(t: SampleLibHttpTransport) = SampleLibClient(t, "android-dj-tools", installation)
    private suspend fun snapshot(c: SampleLibClient, s: SampleLibSession): List<EntityChange> {
        val changes = mutableListOf<EntityChange>()
        var cursor: String? = null
        repeat(30) {
            val page = c.pull(s, cursor, setOf("library", "analysis"), 100)
            changes += page.changes
            cursor = page.nextCursor
            if (!page.hasMore) return changes
        }
        error("Snapshot did not terminate")
    }

    @Test fun real426RetainsVersionLists() = runBlocking {
        val t = transport()
        val s = client(t).pair(PairingCode.entered(code))
        try {
            t.hello(s.credential, HelloRequest("android-dj-tools", installation, listOf("2")))
            fail("unsupported protocol accepted")
        } catch (e: SampleLibFailure.Incompatible) {
            assertEquals(listOf("2"), e.requested)
            assertEquals(listOf("1"), e.supported)
        }
    }

    @Test fun realAnalysisAcceptReceiptAndReplay() = runBlocking {
        val t = transport()
        val c = client(t)
        val s = c.pair(PairingCode.entered(code))
        val before = snapshot(c, s)
        val suggestion = before.single {
            it.entityType == "analysis_suggestion" && it.entityId == "wire-tempo:tempo:asset-wire"
        }
        val mutation = SampleLibMutation(
            "wire-" + UUID.randomUUID(), "analysis_suggestion", suggestion.entityId,
            suggestion.revision, MutationOperation.ANALYSIS_SUGGESTION_ACCEPT,
            buildJsonObject { put("target_interval_id", "interval-wire") },
            Instant.now(), JsonObject(emptyMap())
        )
        val receipt = (c.pushWithRecovery(s, mutation) as MutationDelivery.Confirmed).receipt
        assertEquals(ReceiptOutcome.APPLIED, receipt.outcome)
        assertEquals(receipt, c.lookupReceipt(s, mutation.mutationId))
        assertEquals(receipt, (c.pushWithRecovery(s, mutation) as MutationDelivery.Confirmed).receipt)
        val other = SampleLibClient(t, "android-dj-tools", "other-" + UUID.randomUUID())
        val otherSession = other.pair(PairingCode.entered(code))
        try {
            other.lookupReceipt(otherSession, mutation.mutationId)
            fail("receipt visible to another installation")
        } catch (_: SampleLibFailure.ReceiptNotFound) {}
    }

    @Test fun realMediaHashRangeAndWrongHashRejection() = runBlocking {
        val t = transport()
        val c = client(t)
        val s = c.pair(PairingCode.entered(code))
        val file = snapshot(c, s).single { it.entityType == "asset_file" && it.entityId == "file-original" }.value
        fun string(key: String) = file.getValue(key).jsonPrimitive.content
        val descriptor = ResourceDescriptor(
            string("resource_uri"), mediaUrl(url, "file-original")!!.toString(),
            string("sha256"), file.getValue("size_bytes").jsonPrimitive.long,
            string("mime_type"), string("etag")
        )
        val full = c.downloadResource(s, descriptor)
        assertTrue(full.bytes.isNotEmpty())
        val resumed = c.downloadResource(s, descriptor, full.bytes.copyOf(full.bytes.size / 2))
        assertTrue(resumed.resumed)
        assertArrayEquals(full.bytes, resumed.bytes)
        try {
            c.downloadResource(s, descriptor.copy(sha256 = "0".repeat(64)))
            fail("incorrect hash accepted")
        } catch (_: SampleLibFailure.IntegrityMismatch) {}
    }
}
