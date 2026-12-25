/** Only the chats TOHA allows are kept, the list is followed live, and the QR page stays on this machine. */
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import http from "node:http";
import { networkInterfaces, tmpdir } from "node:os";
import { join } from "node:path";
import { HistoryStore } from "./history-store.js";
import { getDefaultConfig, watchThreadsFollower } from "./mcp-config.js";
import { ThreadFilter } from "./thread-filter.js";
import { startQrServer } from "../utils/qr-http-server.js";

const dir = () => mkdtempSync(join(tmpdir(), "watched-"));
const allow = (file, watchThreads) => writeFileSync(file, JSON.stringify({ watchThreads }));
const msg = (msgId, threadId, threadType) => ({ msgId, threadId, threadType, timestamp: Date.now(), text: "hi" });

describe("watched chats only", () => {
    it("keeps nothing when nobody chose a chat", () => {
        const f = new ThreadFilter(getDefaultConfig(), watchThreadsFollower(join(dir(), "none.json")));
        assert.equal(f.shouldWatch("g1", "group"), false);
        assert.equal(f.shouldWatch("u1", "dm"), false);
        assert.equal(new ThreadFilter({}).shouldWatch("g1", "group"), false);
    });

    it("follows the file without a restart, and a broken or missing file means nothing", () => {
        const file = join(dir(), "mcp-config.json");
        const f = new ThreadFilter(getDefaultConfig(), watchThreadsFollower(file));
        assert.equal(f.shouldWatch("g1", "group"), false);
        allow(file, ["group:g1"]);
        assert.equal(f.shouldWatch("g1", "group"), true);
        assert.equal(f.shouldWatch("g2", "group"), false);
        assert.equal(f.shouldWatch("g1", "dm"), false);
        allow(file, ["group:g1", "group:g2"]);
        assert.equal(f.shouldWatch("g2", "group"), true);
        writeFileSync(file, "{ broken");
        assert.equal(f.shouldWatch("g1", "group"), false);
        allow(file, ["group:g1"]);
        assert.equal(f.shouldWatch("g1", "group"), true);
        rmSync(file);
        assert.equal(f.shouldWatch("g1", "group"), false);
    });

    it("writes no private message and no unticked group to disk", () => {
        const d = dir();
        const file = join(d, "mcp-config.json");
        const filePath = join(d, "history.jsonl");
        allow(file, ["group:g1"]);
        const f = new ThreadFilter(getDefaultConfig(), watchThreadsFollower(file));
        const store = new HistoryStore(100, { filePath, accept: (id, type) => f.shouldWatch(id, type) });
        store.ingest("u1", [msg("1", "u1", "dm")]);
        store.ingest("g2", [msg("2", "g2", "group")]);
        assert.equal(existsSync(filePath), false);
        assert.equal(store.ingest("g1", [msg("3", "g1", "group")]), 1);
        assert.deepEqual(
            readFileSync(filePath, "utf8")
                .trim()
                .split("\n")
                .map((l) => JSON.parse(l).threadId),
            ["g1"],
        );
        allow(file, []);
        store.ingest("g1", [msg("4", "g1", "group")]);
        assert.equal(store.size(), 1);
    });

    it("serves the QR picture to this machine only", async () => {
        const qr = startQrServer(join(dir(), "qr.png"), 0, [0]);
        const { server } = qr;
        await new Promise((r) => (server.listening ? r() : server.once("listening", r)));
        const { address, port } = server.address();
        assert.equal(address, "127.0.0.1");
        const status = (host) =>
            new Promise((resolve) => {
                http.get({ host, port, path: "/status", timeout: 2000 }, (res) => {
                    res.resume();
                    resolve(res.statusCode);
                }).on("error", () => resolve(0));
            });
        assert.equal(await status("127.0.0.1"), 200);
        const lan = Object.values(networkInterfaces())
            .flat()
            .find((i) => i && !i.internal && i.family === "IPv4");
        if (lan) assert.equal(await status(lan.address), 0);
        qr.close();
    });
});
