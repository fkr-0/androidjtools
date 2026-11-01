package dev.androidjtools.sync.samplelib

/**
 * A forward-only, explicitly registered SQLite cache schema transition.
 * The production schema remains v1; future releases must register actual migrations
 * before increasing CURRENT_VERSION. Any missing step fails closed.
 */
internal data class SqlCacheMigration(
    val fromVersion: Int,
    val toVersion: Int,
    val migrate: (SqlConnection) -> Unit,
) {
    init {
        require(toVersion == fromVersion + 1) { "schema migrations must advance exactly one version" }
        require(fromVersion >= 1) { "unrecognised legacy schema; do not guess a migration" }
    }
}

/**
 * Called INSIDE a SqlDatabase.transaction, so all DDL, meta changes and data
 * conversions either commit together or roll back together.
 */
internal class SqlCacheSchemaManager(
    private val targetVersion: Int = CURRENT_VERSION,
    migrations: List<SqlCacheMigration> = emptyList(),
) {
    private val steps = migrations.associateBy { it.fromVersion }

    init {
        require(targetVersion >= 1)
        require(steps.size == migrations.size) { "duplicate SQL migration step" }
        require(migrations.all { it.toVersion <= targetVersion }) { "migration past target schema" }
    }

    fun ensure(connection: SqlConnection) {
        connection.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
        val marker = connection.query("SELECT value FROM meta WHERE key = ?", SCHEMA_KEY) {
            it.string(0)
        }.singleOrNull()
        if (marker == null) {
            val preexistingCache = connection.query(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'entities'",
            ) { it.string(0) }.isNotEmpty()
            val preexistingMetadata = connection.query("SELECT key FROM meta LIMIT 1") {
                it.string(0)
            }.isNotEmpty()
            check(!preexistingCache && !preexistingMetadata) {
                "Unversioned SQL cache contains data; refusing to assume a compatible schema"
            }
            // Fresh install: only the current deployed v1 layout is defined today.
            check(targetVersion == CURRENT_VERSION) { "future schema must define its fresh-install layout" }
            connection.execute(CREATE_ENTITIES)
            connection.execute("INSERT INTO meta (key, value) VALUES (?, ?)", SCHEMA_KEY, targetVersion.toString())
            return
        }

        val stored = marker.toIntOrNull() ?: error("Unsupported SQL cache schema version: " + marker)
        check(stored >= 1 && stored <= targetVersion) {
            "Unsupported SQL cache schema version: " + marker
        }
        var current = stored
        while (current < targetVersion) {
            val migration = steps[current]
                ?: error("Missing SQL cache migration from v" + current + " to v" + (current + 1))
            migration.migrate(connection)
            current = migration.toVersion
            connection.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                SCHEMA_KEY, current.toString(),
            )
        }
        // A missing entities table on an existing versioned store is corruption, not a fresh install.
        check(connection.query(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'entities'",
        ) { it.string(0) }.isNotEmpty()) { "Versioned SQL cache is missing its entities table" }
    }

    companion object {
        const val CURRENT_VERSION = 1
        const val SCHEMA_KEY = "schema_version"
        private const val CREATE_ENTITIES =
            "CREATE TABLE entities (" +
                "entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, revision TEXT NOT NULL, " +
                "schema_id TEXT NOT NULL, value_json TEXT NOT NULL, PRIMARY KEY (entity_type, entity_id))"
    }
}
