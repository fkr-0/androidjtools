package dev.androidjtools.sync.analysis

import dev.androidjtools.sync.samplelib.ANALYSIS_SUGGESTION_SCHEMA
import dev.androidjtools.sync.samplelib.AnalysisSuggestions
import dev.androidjtools.sync.samplelib.CachedEntity
import dev.androidjtools.sync.samplelib.SuggestionData
import dev.androidjtools.sync.samplelib.SuggestionWireKind
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** Fixture for the active sample-lib.analysis-suggestion/v1 pull format, not the retired CandidateDTO reader. */
class StemSuggestionWireTest {
    private fun wire(data: String, kind: String = "stem", assetId: String = "track-7", confidence: String = "null") =
        CachedEntity(
            "analysis_suggestion", "run-9:stem:track-7", "rev-9", ANALYSIS_SUGGESTION_SCHEMA,
            """{"kind":"$kind","asset_id":"$assetId","analysis_run_id":"run-9","tool":"demucs","tool_version":"4","confidence":$confidence,"data":$data}""",
        )

    @Test
    fun stemSuggestionDecodesNameSourceModelTrackReferenceAndOptionalConfidence() {
        val record = AnalysisSuggestions.parse(wire("""{"stem":"vocals","source_model":"htdemucs"}"""))!!
        assertEquals(SuggestionWireKind.STEM, record.kind)
        assertEquals("track-7", record.assetId)
        assertEquals("run-9", record.analysisRunId)
        assertEquals("demucs", record.tool)
        assertEquals("4", record.toolVersion)
        assertNull(record.confidence)
        assertEquals(SuggestionData.Stem("vocals", null, "htdemucs"), record.data)

        val registered = AnalysisSuggestions.parse(
            wire("""{"stem":"drums","source_model":"htdemucs","media_ref":"stem://resource-drums"}""", confidence = "0.91"),
        )!!
        assertEquals(0.91, registered.confidence!!, 0.0)
        assertEquals(SuggestionData.Stem("drums", "stem://resource-drums", "htdemucs"), registered.data)
    }

    @Test
    fun incompleteStemAndUnknownKindsStillFailClosed() {
        assertNull(AnalysisSuggestions.parse(wire("{}")))
        assertNull(AnalysisSuggestions.parse(wire("""{"stem":"   "}""")))
        assertNull(AnalysisSuggestions.parse(wire("""{"stem":"bass"}""", assetId = "")))
        assertNull(AnalysisSuggestions.parse(wire("""{"stem":"bass"}""", kind = "future_stem")))
    }
}
