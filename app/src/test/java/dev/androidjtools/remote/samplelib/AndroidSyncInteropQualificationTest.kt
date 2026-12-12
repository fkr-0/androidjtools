package dev.androidjtools.remote.samplelib

import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.InetAddress
import java.net.ServerSocket
import java.net.Socket
import java.net.SocketException
import java.util.concurrent.LinkedBlockingQueue
import kotlin.concurrent.thread
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test

/**
 * Actual HTTP parsing boundary, not a mocked SampleLibTransport.
 * Loopback only; no paired Android device, service credentials or user media.
 */
class AndroidSyncInteropQualificationTest {
    private lateinit var server: ServerSocket
    private val responses = LinkedBlockingQueue<Pair<Int, String>>()
    private val seen = LinkedBlockingQueue<String>()
    private val credential = MobileCredential.issued("test-credential")

    @Before fun start() {
        server = ServerSocket(0, 5, InetAddress.getByName("127.0.0.1"))
        thread(isDaemon = true, name = "android-sync-http-qualification") {
            while (!server.isClosed) {
                val client = try { server.accept() } catch (_: SocketException) { return@thread }
                client.use(::handle)
            }
        }
    }

    private fun handle(socket: Socket) {
        val reader = BufferedReader(InputStreamReader(socket.getInputStream(), Charsets.ISO_8859_1))
        val request = reader.readLine() ?: return
        var bodySize = 0
        while (true) {
            val line = reader.readLine()
            if (line.isNullOrEmpty()) break
            if (line.startsWith("Content-Length:", ignoreCase = true)) {
                bodySize = line.substringAfter(':').trim().toInt()
            }
        }
        repeat(bodySize) { reader.read() }
        seen.offer(request.split(' ')[1])
        val (status, payload) = responses.poll() ?: (500 to "")
        val bytes = payload.toByteArray(Charsets.UTF_8)
        socket.getOutputStream().apply {
            write("HTTP/1.1 $status Contract\r\nContent-Type: application/json\r\nContent-Length: ${bytes.size}\r\nConnection: close\r\n\r\n".toByteArray(Charsets.ISO_8859_1))
            write(bytes)
            flush()
        }
    }

    @After fun stop() = server.close()
    private fun transport() = SampleLibHttpTransport("http://127.0.0.1:${server.localPort}/proxy")
    private fun respond(status: Int, body: String) { responses.offer(status to body) }

    @Test fun proxyHtml401StillMeansAuthenticationRequired() = runBlocking {
        for (body in listOf(
            "<html>unauthorized</html>",
            """{"detail":{"type":{},"error":{"code":[]}}}""",
        )) {
            respond(401, body)
            try {
                transport().hello(credential, HelloRequest("android-dj-tools", "installation"))
                fail("Expected auth failure")
            } catch (_: SampleLibFailure.AuthRequired) {}
            assertEquals("/proxy/v1/sync/hello", seen.poll())
        }
    }

    @Test fun missingPairingCodeIsRejectedEvenWithNonJsonBody() = runBlocking {
        respond(401, "Unauthorized")
        try {
            transport().pair(PairingRequest("android-dj-tools", "installation", PairingCode.entered("000000")))
            fail("Expected pairing rejection")
        } catch (_: SampleLibFailure.PairingRejected) {}
    }

    @Test fun unsupportedProtocol426DoesNotBecomeJsonParseFailure() = runBlocking {
        for (body in listOf(
            "Unsupported protocol",
            """{"detail":{"type":[],"requested_versions":[{},42],"supported_versions":[null]}}""",
        )) {
            respond(426, body)
            try {
                transport().hello(credential, HelloRequest("android-dj-tools", "installation"))
                fail("Expected protocol incompatibility")
            } catch (e: SampleLibFailure.Incompatible) {
                assertEquals(emptyList<String>(), e.requested)
                assertEquals(emptyList<String>(), e.supported)
            }
        }
    }

    @Test fun fastApiNested426RetainsNegotiatedVersions() = runBlocking {
        respond(426, """{"detail":{"type":"hello_incompatible","requested_versions":["2"],"supported_versions":["1"]}}""")
        try {
            transport().hello(credential, HelloRequest("android-dj-tools", "installation"))
            fail("Expected protocol incompatibility")
        } catch (failure: SampleLibFailure.Incompatible) {
            assertEquals(listOf("2"), failure.requested)
            assertEquals(listOf("1"), failure.supported)
        }
    }

    @Test fun scopeForbiddenRetainsItsDistinctMeaning() = runBlocking {
        respond(403, """{"error":{"code":"scope_forbidden","message":"test"}}""")
        try {
            transport().pull(credential, null, setOf("library"), 2)
            fail("Expected scope failure")
        } catch (_: SampleLibFailure.ScopeForbidden) {}
    }

    @Test fun aSuccessfulMalformedResponseIsNeverAccepted() = runBlocking {
        respond(200, "not-json")
        try {
            transport().hello(credential, HelloRequest("android-dj-tools", "installation"))
            fail("Expected response failure")
        } catch (_: SampleLibFailure.InvalidResponse) {}
    }

    @Test fun anExpiredCursorIsTypedAndReportsAuthorityGeneration() = runBlocking {
        respond(409, """{"type":"pull_cursor_expired","authority_generation":"gen-reset"}""")
        try {
            transport().pull(credential, "opaque-cursor", setOf("library"), 2)
            fail("Expected expired cursor")
        } catch (failure: SampleLibFailure.CursorExpired) {
            assertEquals("gen-reset", failure.authorityGeneration)
        }
    }
}
