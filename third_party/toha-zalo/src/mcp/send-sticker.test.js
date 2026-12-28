import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { clearStickerCache, sendStickerByMood, STICKER_MOODS, stickerWords } from "./send-sticker.js";
import { registerTools } from "./mcp-tools.js";

/** `found`: words -> sticker ids. Sticker 999 comes back without a pack, as Zalo sometimes does. */
function fakeApi(calls, found, { sendFails = false } = {}) {
    return {
        getStickers: async (words) => (calls.push(["find", words]), found[words] ?? []),
        getStickersDetail: async (ids) => (
            calls.push(["detail", ids]),
            ids.map((id) => ({ id, cateId: id === 999 ? 0 : 10, type: 7, text: "x", stickerUrl: "u" }))
        ),
        sendSticker: async (sticker, threadId, type) => {
            calls.push(["send", sticker, threadId, type]);
            if (sendFails) throw new Error("refused");
            return { msgId: 777 };
        },
    };
}

const sends = (calls) => calls.filter((c) => c[0] === "send");

beforeEach(clearStickerCache);

describe("stickerWords", () => {
    it("tries the caller's words first, then the mood's, each once", () => {
        assert.deepEqual(stickerWords({ mood: "Thanks", keyword: "  Cảm  ơn " }), STICKER_MOODS.thanks);
        assert.deepEqual(stickerWords({ mood: "hello", keyword: "mèo" }), ["mèo", ...STICKER_MOODS.hello]);
    });
    it("is empty for an unknown mood without words", () => {
        assert.deepEqual(stickerWords({ mood: "banana" }), []);
    });
});

describe("sendStickerByMood", () => {
    it("sends one sticker with the id, pack and type Zalo needs", async () => {
        const calls = [];
        const api = fakeApi(calls, { "cảm ơn": [1, 2, 3] });
        const r = await sendStickerByMood(api, { threadId: "9", threadType: 1, mood: "thanks" }, { random: () => 0.5 });
        assert.deepEqual(r, { success: true, messageId: "777", stickerId: 2, keyword: "cảm ơn" });
        assert.deepEqual(sends(calls), [["send", { id: 2, cateId: 10, type: 7 }, "9", 1]]);
    });

    it("falls back to the next words when the first have no sticker", async () => {
        const calls = [];
        const r = await sendStickerByMood(fakeApi(calls, { thank: [5] }), { threadId: "9", mood: "thanks" });
        assert.equal(r.keyword, "thank");
        assert.equal(sends(calls).length, 1);
    });

    it("skips a sticker without a pack id, which Zalo would refuse", async () => {
        const calls = [];
        const r = await sendStickerByMood(fakeApi(calls, { ok: [999, 4] }), { threadId: "9", mood: "agree" });
        assert.equal(r.stickerId, 4);
    });

    it("looks the same words up once", async () => {
        const calls = [];
        const api = fakeApi(calls, { ok: [4] });
        await sendStickerByMood(api, { threadId: "1", mood: "agree" });
        await sendStickerByMood(api, { threadId: "2", mood: "agree" });
        assert.equal(calls.filter((c) => c[0] === "find").length, 1);
        assert.equal(sends(calls).length, 2);
    });

    it("sends nothing when no words have a sticker, and says so", async () => {
        const calls = [];
        await assert.rejects(sendStickerByMood(fakeApi(calls, {}), { threadId: "9", mood: "sad" }), /No Zalo sticker/);
        await assert.rejects(sendStickerByMood(fakeApi(calls, {}), { threadId: "9", mood: "banana" }), /one of: hello/);
        assert.equal(sends(calls).length, 0);
    });

    it("a refused send is not tried again with another sticker", async () => {
        const calls = [];
        const api = fakeApi(calls, { ok: [4, 5], like: [6] }, { sendFails: true });
        await assert.rejects(sendStickerByMood(api, { threadId: "9", mood: "agree" }), /refused/);
        assert.equal(sends(calls).length, 1);
    });
});

describe("zalo_send_sticker tool", () => {
    it("is registered, sends, and reports an error instead of throwing", async () => {
        const handlers = {};
        const calls = [];
        const api = fakeApi(calls, { ok: [4] });
        registerTools({ registerTool: (name, _s, fn) => (handlers[name] = fn) }, api, {}, {}, {}, null, null, null);
        const good = await handlers.zalo_send_sticker({ threadId: "1", mood: "agree", threadType: 0 });
        assert.equal(JSON.parse(good.content[0].text).stickerId, 4);
        const bad = await handlers.zalo_send_sticker({ threadId: "1", threadType: 0 });
        assert.equal(bad.isError, true);
    });
});
