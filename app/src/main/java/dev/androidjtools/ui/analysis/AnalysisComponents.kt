package dev.androidjtools.ui.analysis

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

@Composable
fun AnalysisAssistantContent(
    state: AnalysisAssistantUiState,
    acceptanceEnabled: Boolean,
    onAction: (AnalysisUiAction) -> Unit,
    modifier: Modifier = Modifier,
    /** Why accepting is off, when it is. Shown instead of a bare disabled button. */
    acceptDisabledReason: String? = null,
    /** The last answer to a deliberate gesture on this screen (an analysis request, an accept, an add as cues). */
    notice: String? = null,
    requestInFlight: Boolean = false,
) {
    LazyColumn(
        modifier = modifier.testTag("analysis-screen"),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("Preparation assistant", style = MaterialTheme.typography.headlineMedium)
                Text(state.trackTitle, style = MaterialTheme.typography.titleMedium)
                Text(
                    "Suggestions are advisory. Nothing on the server changes until you accept one, and your library shows it after the next sync.",
                    style = MaterialTheme.typography.bodySmall,
                )
                if (state.offline) {
                    AssistChip(onClick = {}, label = { Text("Offline · cached intelligence") })
                }
                state.preview.reason?.takeUnless { state.preview.enabled }?.let { reason ->
                    Text(
                        "Preview unavailable: $reason",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.error,
                        modifier = Modifier.testTag("preview-unavailable-reason"),
                    )
                }
            }
        }

        item { RequestSection(state.request, state.trackId, notice, requestInFlight, onAction) }

        if (state.safetyFindings.isNotEmpty()) {
            item { SafetySection(state.safetyFindings) }
        }

        state.failureMessage?.let { message ->
            item {
                OutlinedCard(Modifier.fillMaxWidth().testTag("analysis-failure")) {
                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text("Analysis unavailable", fontWeight = FontWeight.SemiBold)
                        Text(message)
                        OutlinedButton(onClick = { onAction(AnalysisUiAction.Refresh(state.trackId)) }) { Text("Retry analysis") }
                    }
                }
            }
        }

        item { CapabilityStrip(state.capabilities, state.partialFailure) }
        item { JobSection(state.jobs) }

        if (!state.hasSuggestions) {
            item {
                OutlinedCard(Modifier.fillMaxWidth().testTag("analysis-empty")) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("No analysis suggestions yet", style = MaterialTheme.typography.titleMedium)
                        Text("The track remains fully usable. Analysis never starts by itself; keep preparing manually.")
                    }
                }
            }
        } else {
            state.candidateGroups.forEach { group ->
                item(key = "group-${group.kind}") {
                    CandidateGroupCard(group, state.offline, acceptanceEnabled, onAction, previewEnabled = state.preview.enabled, acceptDisabledReason = acceptDisabledReason)
                }
            }
        }

        if (state.timelineItems.isNotEmpty()) {
            item { TimelineAnalysisCard(state.timelineItems, onAction, previewEnabled = state.preview.enabled) }
        }
    }
}

/**
 * The one place analysis can be started, and only when the server offered it. Otherwise a single line says why not.
 * Nothing here runs by itself: both buttons are deliberate, and "Check for results" is an ordinary refresh.
 */
@Composable
fun RequestSection(
    request: AnalysisRequestUi,
    trackId: String,
    notice: String?,
    inFlight: Boolean,
    onAction: (AnalysisUiAction) -> Unit,
) {
    Column(Modifier.fillMaxWidth().testTag("analysis-request-section"), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        if (request.offered) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(
                    onClick = { onAction(AnalysisUiAction.RequestAnalysis(trackId)) },
                    enabled = !inFlight,
                    modifier = Modifier.testTag("analysis-request"),
                ) { Text(if (inFlight) "Asking the server…" else "Analyse this track") }
                OutlinedButton(
                    onClick = { onAction(AnalysisUiAction.Refresh(trackId)) },
                    modifier = Modifier.testTag("analysis-check-results"),
                ) { Text("Check for results") }
            }
        } else {
            request.note?.let { Text(it, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.testTag("analysis-request-unavailable")) }
            OutlinedButton(
                onClick = { onAction(AnalysisUiAction.Refresh(trackId)) },
                modifier = Modifier.testTag("analysis-check-results"),
            ) { Text("Check for results") }
        }
        notice?.let { Text(it, style = MaterialTheme.typography.bodySmall, modifier = Modifier.testTag("analysis-notice")) }
    }
}

@Composable
fun SafetySection(findings: List<SafetyFindingUi>) {
    Card(
        modifier = Modifier.fillMaxWidth().testTag("safety-section"),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.errorContainer,
            contentColor = MaterialTheme.colorScheme.onErrorContainer,
        ),
    ) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Audio safety", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            Text("Safety findings are separate from musical ranking. Check material warnings before loud headphone preview.")
            findings.forEachIndexed { index, finding ->
                if (index > 0) HorizontalDivider()
                Column(Modifier.testTag("safety-${finding.id}"), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text("${finding.title} · ${finding.severity.uppercase()}", fontWeight = FontWeight.SemiBold)
                    Text(finding.message)
                    Text(
                        buildString {
                            append(finding.provenance.label)
                            if (finding.stale) append(" · STALE")
                        },
                        style = MaterialTheme.typography.labelSmall,
                    )
                }
            }
        }
    }
}

@Composable
fun CapabilityStrip(capabilities: List<CapabilityUi>, partialFailure: Boolean) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text("Capabilities", style = MaterialTheme.typography.titleMedium)
            if (partialFailure) Text("Partial backend availability", style = MaterialTheme.typography.labelMedium)
        }
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).testTag("capability-strip"),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            capabilities.forEach { capability ->
                FilterChip(
                    selected = capability.availability == CapabilityAvailability.AVAILABLE,
                    onClick = {},
                    label = { Text("${capability.label}: ${capability.availability.name.lowercase()}") },
                    modifier = Modifier.testTag("capability-${capability.id}"),
                )
            }
        }
    }
}

@Composable
fun JobSection(jobs: List<AnalysisJobUi>) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.testTag("analysis-jobs")) {
        Text("Analysis jobs", style = MaterialTheme.typography.titleMedium)
        jobs.forEach { job ->
            OutlinedCard(Modifier.fillMaxWidth().testTag("job-${job.id}")) {
                Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(job.label, fontWeight = FontWeight.SemiBold)
                        Text(job.state.name.replace('_', ' '), style = MaterialTheme.typography.labelMedium)
                    }
                    job.progress?.let { progress ->
                        LinearProgressIndicator(progress = { progress.coerceIn(0f, 1f) }, modifier = Modifier.fillMaxWidth())
                    }
                    job.detail?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
                }
            }
        }
    }
}

@Composable
fun CandidateGroupCard(
    group: CandidateGroupUi,
    offline: Boolean,
    acceptanceEnabled: Boolean,
    onAction: (AnalysisUiAction) -> Unit,
    previewEnabled: Boolean = true,
    acceptDisabledReason: String? = null,
) {
    OutlinedCard(Modifier.fillMaxWidth().testTag("candidate-group-${group.kind.name}")) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Column {
                Text(group.label, style = MaterialTheme.typography.titleMedium)
                if (group.competing) {
                    Text("${group.candidates.size} competing candidates · compare below", style = MaterialTheme.typography.labelMedium)
                }
            }
            group.candidates.forEachIndexed { index, candidate ->
                if (index > 0) HorizontalDivider()
                CandidateCard(candidate, offline, acceptanceEnabled, onAction, previewEnabled, acceptDisabledReason)
            }
        }
    }
}

@Composable
fun CandidateCard(
    candidate: CandidateUi,
    offline: Boolean,
    acceptanceEnabled: Boolean,
    onAction: (AnalysisUiAction) -> Unit,
    previewEnabled: Boolean = true,
    acceptDisabledReason: String? = null,
) {
    var chosenBpm by remember(candidate.id, candidate.primaryBpm) { mutableStateOf(candidate.primaryBpm) }
    Column(Modifier.testTag("candidate-${candidate.id}"), verticalArrangement = Arrangement.spacedBy(5.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(candidate.value, fontWeight = FontWeight.SemiBold)
            Text(candidate.reviewState.name.replace('_', ' '), style = MaterialTheme.typography.labelMedium)
        }
        candidate.detail?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
        Text(
            // The tool always; the confidence only when the run recorded one.
            listOfNotNull(candidate.provenance.label, candidate.confidenceLabel).joinToString(" · "),
            style = MaterialTheme.typography.labelSmall,
            modifier = Modifier.testTag("provenance-${candidate.id}"),
        )
        Text(
            buildString {
                append(if (candidate.stale) "STALE" else "Fresh")
                candidate.inputRevision?.let { append(" · input revision ").append(it) }
                append(" · generated ")
                append(candidate.generatedAt)
            },
            style = MaterialTheme.typography.labelSmall,
            modifier = Modifier.testTag("freshness-${candidate.id}"),
        )
        if (candidate.stale) {
            Text("Source input changed. Refresh this proposal before accepting; stale input never creates a mutation intent.", style = MaterialTheme.typography.bodySmall)
        }
        candidate.acceptance?.let { acceptance ->
            Text(
                "${acceptance.label} · ${acceptance.detail}",
                style = MaterialTheme.typography.bodySmall,
                modifier = Modifier.testTag("acceptance-${candidate.id}"),
            )
        }
        when (candidate.reviewState) {
            CandidateReviewState.PROPOSED -> {
                val tempoChoices = candidate.tempoChoices
                if (tempoChoices.isNotEmpty() && candidate.acceptance?.onlyDismiss != true) {
                    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        tempoChoices.forEachIndexed { index, bpm ->
                            FilterChip(
                                selected = chosenBpm?.let { kotlin.math.abs(it - bpm) < 1e-9 } == true,
                                onClick = { chosenBpm = bpm },
                                label = { Text("%.2f".format(bpm)) },
                                modifier = Modifier.testTag("tempo-choice-${candidate.id}-$index"),
                            )
                        }
                    }
                }
                Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (candidate.timelineStartMs != null) {
                        OutlinedButton(
                            onClick = { onAction(AnalysisUiAction.Preview(candidate.id)) },
                            enabled = previewEnabled,
                        ) { Text("Preview") }
                    }
                    val onlyDismiss = candidate.acceptance?.onlyDismiss == true
                    when {
                        onlyDismiss -> Unit
                        candidate.kind == dev.androidjtools.core.model.SuggestionKind.STEM -> Unit
                        candidate.stale -> OutlinedButton(
                            onClick = { onAction(AnalysisUiAction.Refresh(candidate.trackId)) },
                            modifier = Modifier.testTag("refresh-stale-${candidate.id}"),
                        ) { Text("Refresh stale") }
                        candidate.cuePointsMs.isNotEmpty() -> Button(
                            onClick = { onAction(AnalysisUiAction.AddAsCues(candidate.id)) },
                            modifier = Modifier.testTag("add-cues-${candidate.id}"),
                        ) { Text("Add as cues") }
                        else -> Button(
                            onClick = {
                                candidate.acceptanceIntent(offline, chosenBpm)?.let { onAction(AnalysisUiAction.QueueAcceptance(it)) }
                            },
                            enabled = acceptanceEnabled,
                            modifier = Modifier.testTag("accept-${candidate.id}"),
                        ) { Text(if (offline) "Queue accept" else "Accept") }
                    }
                    OutlinedButton(
                        onClick = { onAction(AnalysisUiAction.Reject(candidate.id)) },
                        modifier = Modifier.testTag("reject-${candidate.id}"),
                    ) { Text("Dismiss") }
                }
                if (candidate.kind == dev.androidjtools.core.model.SuggestionKind.STEM) {
                    Text("Stem results are for review only; there is no server acceptance action.", style = MaterialTheme.typography.labelSmall)
                } else if (!acceptanceEnabled && candidate.cuePointsMs.isEmpty()) {
                    Text(acceptDisabledReason ?: "Accepting is not available right now.", style = MaterialTheme.typography.labelSmall)
                }
            }
            CandidateReviewState.QUEUED -> Text("Queued in the normal mutation journal; not canonical until an authoritative receipt arrives.")
            CandidateReviewState.ACCEPTED ->
                Text(if (candidate.acceptance != null) "Accepted. Your library shows it after the next sync." else "Already in your library.")
            CandidateReviewState.REJECTED -> Text("Dismissed on this device; nothing on the server was changed.")
            CandidateReviewState.SUPERSEDED -> Text("Superseded by newer analysis; retained for provenance.")
        }
    }
}

@Composable
fun TimelineAnalysisCard(
    items: List<TimelineAnalysisItemUi>,
    onAction: (AnalysisUiAction) -> Unit,
    previewEnabled: Boolean = true,
) {
    OutlinedCard(Modifier.fillMaxWidth().testTag("analysis-timeline")) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text("Timeline candidates", style = MaterialTheme.typography.titleMedium)
            Text("Compact cue, loop, region and phrase markers for waveform/list integration.", style = MaterialTheme.typography.bodySmall)
            items.forEach { item ->
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Column(Modifier.weight(1f)) {
                        Text("${formatTimelineTime(item.startMs)} · ${item.label}")
                        Text(
                            buildString {
                                append(item.kind.name.replace('_', ' '))
                                item.endMs?.let { append(" → ${formatTimelineTime(it)}") }
                                if (item.stale) append(" · STALE")
                            },
                            style = MaterialTheme.typography.labelSmall,
                        )
                    }
                    OutlinedButton(
                        onClick = { onAction(AnalysisUiAction.Preview(item.id)) },
                        enabled = previewEnabled,
                    ) { Text("Preview") }
                }
            }
        }
    }
}

private fun formatTimelineTime(ms: Long): String {
    val seconds = ms.coerceAtLeast(0) / 1000
    return "%d:%02d".format(seconds / 60, seconds % 60)
}

