import AppKit
import CryptoKit
import Darwin

struct LauncherError: LocalizedError {
    let message: String
    var errorDescription: String? { message }
}

struct OBSRequestError: LocalizedError {
    let code: Int
    let message: String
    var errorDescription: String? { message }
}

final class OBSController {
    private let session: URLSession
    private let socket: URLSessionWebSocketTask
    private let password: String

    init() throws {
        let file = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/obs-studio/plugin_config/obs-websocket/config.json")
        guard let config = try JSONSerialization.jsonObject(with: Data(contentsOf: file)) as? [String: Any],
              config["server_enabled"] as? Bool == true,
              config["auth_required"] as? Bool == true,
              let port = config["server_port"] as? Int,
              let password = config["server_password"] as? String, !password.isEmpty else {
            throw LauncherError(message: "Enable the WebSocket server and authentication in OBS → Tools → WebSocket Server Settings, then try again.")
        }
        self.password = password
        let configuration = URLSessionConfiguration.ephemeral
        configuration.connectionProxyDictionary = [:]
        configuration.timeoutIntervalForRequest = 5
        configuration.timeoutIntervalForResource = 35
        session = URLSession(configuration: configuration)
        socket = session.webSocketTask(with: URL(string: "ws://127.0.0.1:\(port)")!)
    }
    func close() {
        socket.cancel(with: .normalClosure, reason: nil)
        session.invalidateAndCancel()
    }
    private func receive() async throws -> [String: Any] {
        try Task.checkCancellation()
        let message = try await socket.receive()
        let data: Data
        switch message {
        case .string(let text): data = Data(text.utf8)
        case .data(let bytes): data = bytes
        @unknown default: throw LauncherError(message: "OBS sent an unsupported response.")
        }
        guard let result = try JSONSerialization.jsonObject(with: data) as? [String: Any] else {
            throw LauncherError(message: "OBS sent an invalid response.")
        }
        return result
    }
    private func send(_ object: [String: Any]) async throws {
        try Task.checkCancellation()
        let bytes = try JSONSerialization.data(withJSONObject: object)
        try await socket.send(.string(String(decoding: bytes, as: UTF8.self)))
    }
    func connect() async throws {
        socket.resume()
        let hello = try await receive()
        guard hello["op"] as? Int == 0, let data = hello["d"] as? [String: Any],
              let authentication = data["authentication"] as? [String: String],
              let salt = authentication["salt"], let challenge = authentication["challenge"] else {
            throw LauncherError(message: "OBS’s control server must have password authentication enabled.")
        }
        func hash(_ string: String) -> String {
            Data(SHA256.hash(data: Data(string.utf8))).base64EncodedString()
        }
        let response = hash(hash(password + salt) + challenge)
        try await send(["op": 1, "d": ["rpcVersion": 1, "eventSubscriptions": 0, "authentication": response]])
        let identified = try await receive()
        guard identified["op"] as? Int == 2 else {
            throw LauncherError(message: "Could not authenticate with OBS.")
        }
    }
    @discardableResult
    func call(_ type: String, _ data: [String: Any] = [:]) async throws -> [String: Any] {
        let id = UUID().uuidString
        try await send(["op": 6, "d": ["requestType": type, "requestId": id, "requestData": data]])
        while true {
            let response = try await receive()
            guard response["op"] as? Int == 7, let body = response["d"] as? [String: Any], body["requestId"] as? String == id else { continue }
            guard let status = body["requestStatus"] as? [String: Any], status["result"] as? Bool == true else {
                let status = body["requestStatus"] as? [String: Any]
                throw OBSRequestError(code: status?["code"] as? Int ?? 0, message: "\(type): \(status?["comment"] as? String ?? "OBS could not complete the request.")")
            }
            return body["responseData"] as? [String: Any] ?? [:]
        }
    }
}

@MainActor
final class LauncherDelegate: NSObject, NSApplicationDelegate {
    private var workflow: Task<Void, Never>?
    private var timeout: Timer?
    private var controller: OBSController?
    private var lockFile: Int32 = -1
    private var finished = false
    private let profile = Bundle.main.object(forInfoDictionaryKey: "OBSProfile") as? String ?? "Meeting Capture"
    private let collection = Bundle.main.object(forInfoDictionaryKey: "OBSCollection") as? String ?? "Meeting Capture"
    private let obsURL = URL(fileURLWithPath: "/Applications/OBS.app")

    func applicationDidFinishLaunching(_ notification: Notification) {
        let support = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/OBS Mode Launchers")
        do { try FileManager.default.createDirectory(at: support, withIntermediateDirectories: true) }
        catch { showError(error.localizedDescription); return }
        lockFile = open(support.appendingPathComponent("launch.lock").path, O_CREAT | O_RDWR, S_IRUSR | S_IWUSR)
        guard lockFile >= 0, flock(lockFile, LOCK_EX | LOCK_NB) == 0 else {
            finish(); return
        }
        guard FileManager.default.fileExists(atPath: obsURL.path) else {
            showError("OBS could not be found at /Applications/OBS.app."); return
        }
        timeout = Timer.scheduledTimer(withTimeInterval: 40, repeats: false) { [weak self] _ in
            Task { @MainActor in
                self?.controller?.close()
                self?.workflow?.cancel()
                self?.showError("OBS took too long to respond. Check OBS to see whether recording started, then try again.")
            }
        }
        workflow = Task {
            do { try await run() }
            catch {
                if !finished { showError(error.localizedDescription) }
            }
        }
    }
    private func run() async throws {
        let wasRunning = NSRunningApplication.runningApplications(withBundleIdentifier: "com.obsproject.obs-studio").first != nil
        if !wasRunning {
            let configuration = NSWorkspace.OpenConfiguration()
            configuration.arguments = ["--profile", profile, "--collection", collection]
            configuration.activates = true
            try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
                NSWorkspace.shared.openApplication(at: obsURL, configuration: configuration) { _, error in
                    if let error { continuation.resume(throwing: error) }
                    else { continuation.resume() }
                }
            }
        }
        var connected: OBSController?
        for _ in 0..<24 {
            try Task.checkCancellation()
            let client = try OBSController()
            controller = client
            do { try await client.connect(); connected = client; break }
            catch {
                client.close()
                try await Task.sleep(nanoseconds: 300_000_000)
            }
        }
        guard let client = connected else {
            throw LauncherError(message: "Could not connect to OBS. Check Tools → WebSocket Server Settings: enable the server and password authentication, then try again.")
        }
        var profiles: [String: Any] = [:]
        var collections: [String: Any] = [:]
        var ready = false
        for _ in 0..<100 {
            do {
                profiles = try await client.call("GetProfileList")
                collections = try await client.call("GetSceneCollectionList")
                ready = true; break
            } catch let error as OBSRequestError where error.code == 207 {
                try await Task.sleep(nanoseconds: 200_000_000)
            }
        }
        guard ready else { throw LauncherError(message: "OBS did not finish loading. Try the shortcut again once OBS is ready.") }
        guard (profiles["profiles"] as? [String] ?? []).contains(profile),
              (collections["sceneCollections"] as? [String] ?? []).contains(collection) else {
            throw LauncherError(message: "The \(profile) profile or \(collection) scene collection is missing from OBS.")
        }
        let sameMode = profiles["currentProfileName"] as? String == profile && collections["currentSceneCollectionName"] as? String == collection
        let recording = try await client.call("GetRecordStatus")
        if recording["outputActive"] as? Bool == true {
            activateOBS()
            if sameMode { finish() }
            else {
                showNotice("OBS is recording", "Your current recording is still running. Stop it in OBS, then click this shortcut again to switch to \(profile).")
            }
            return
        }
        if !sameMode {
            for type in ["GetStreamStatus", "GetReplayBufferStatus", "GetVirtualCamStatus"] {
                do {
                    if try await client.call(type)["outputActive"] as? Bool == true {
                        activateOBS()
                        showNotice("OBS has an active output", "Stop streaming, the replay buffer, or the virtual camera in OBS before switching recording modes.")
                        return
                    }
                } catch let error as OBSRequestError where type == "GetReplayBufferStatus" && error.code == 604 {
                    // OBS returns this when the optional replay buffer is disabled.
                }
            }
        }
        if profiles["currentProfileName"] as? String != profile {
            try await client.call("SetCurrentProfile", ["profileName": profile])
        }
        if collections["currentSceneCollectionName"] as? String != collection {
            try await client.call("SetCurrentSceneCollection", ["sceneCollectionName": collection])
        }
        // Confirm both choices before creating a recording.
        var modeReady = false
        for _ in 0..<30 {
            let actualProfile = try await client.call("GetProfileList")
            let actualCollection = try await client.call("GetSceneCollectionList")
            if actualProfile["currentProfileName"] as? String == profile && actualCollection["currentSceneCollectionName"] as? String == collection {
                modeReady = true; break
            }
            try await Task.sleep(nanoseconds: 100_000_000)
        }
        guard modeReady else { throw LauncherError(message: "OBS did not finish switching to \(profile). Recording was not started.") }
        // A second click must never toggle or stop a recording.
        if try await client.call("GetRecordStatus")["outputActive"] as? Bool != true {
            try await client.call("StartRecord")
        }
        var recordingStarted = false
        for _ in 0..<30 {
            if try await client.call("GetRecordStatus")["outputActive"] as? Bool == true {
                recordingStarted = true; break
            }
            try await Task.sleep(nanoseconds: 100_000_000)
        }
        guard recordingStarted else { throw LauncherError(message: "OBS switched to \(profile), but recording did not start. Check OBS for an error.") }
        activateOBS()
        finish()
    }
    private func activateOBS() {
        NSRunningApplication.runningApplications(withBundleIdentifier: "com.obsproject.obs-studio").first?.activate(options: [.activateAllWindows])
    }
    private func showNotice(_ title: String, _ text: String) {
        guard !finished else { return }
        timeout?.invalidate()
        controller?.close()
        NSApp.activate(ignoringOtherApps: true)
        let alert = NSAlert()
        alert.messageText = title
        alert.informativeText = text
        alert.addButton(withTitle: "OK")
        alert.runModal()
        activateOBS()
        finish()
    }
    private func showError(_ text: String) {
        showNotice("Could not start OBS recording", text)
    }
    private func finish() {
        guard !finished else { return }
        finished = true
        timeout?.invalidate()
        controller?.close()
        if lockFile >= 0 { flock(lockFile, LOCK_UN); close(lockFile); lockFile = -1 }
        NSApp.terminate(nil)
    }
}
@main
struct Main {
    @MainActor static func main() {
        let app = NSApplication.shared
        let delegate = LauncherDelegate()
        app.delegate = delegate
        app.setActivationPolicy(.accessory)
        withExtendedLifetime(delegate) { app.run() }
    }
}
