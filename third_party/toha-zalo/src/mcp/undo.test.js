import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { normalizeUndo } from "./undo.js";

const undo = (content) => ({
    threadId: "g1",
    isGroup: true,
    isSelf: false,
    data: { msgId: "900", uidFrom: "u1", dName: "Lan", ts: "1797600000000", content },
});

describe("normalizeUndo", () => {
    it("names the message that was taken back, without any text", () => {
        const e = normalizeUndo(undo({ globalMsgId: 202, cliMsgId: 101, deleteMsg: 1 }));
        assert.deepEqual([e.id, e.threadId, e.threadType, e.type], ["900", "g1", "group", "chat.undo"]);
        assert.deepEqual([e.targetMsgId, e.text, e.timestamp], ["202", null, 1797600000000]);
    });

    it("is null when no message is named", () => {
        assert.equal(normalizeUndo(undo({ deleteMsg: 1 })), null);
        assert.equal(normalizeUndo({}), null);
    });
});
