import { threadTypeLabel } from "./message-normalize.js";

/**
 * A zca-js `undo` event (a message taken back for everyone) -> a live-buffer entry of type "chat.undo", or `null` when
 * it names no message. `targetMsgId` is the message that was taken back; its text is not repeated here.
 * @param {object} undo - zca-js Undo { data, threadId, isSelf, isGroup }
 * @param {number} [timestamp] - receive time in ms (defaults to Date.now())
 * @returns {object|null}
 */
export function normalizeUndo(undo, timestamp = Date.now()) {
    const d = undo?.data || {};
    const target = d.content?.globalMsgId;
    if (!undo?.threadId || !target) return null;
    return {
        id: d.msgId ? String(d.msgId) : `u${target}`,
        threadId: undo.threadId,
        threadType: threadTypeLabel(undo.isGroup ? 1 : 0),
        senderId: d.uidFrom || null,
        senderName: d.dName || null,
        isSelf: undo.isSelf === true,
        text: null,
        timestamp: Number(d.ts) || timestamp,
        type: "chat.undo",
        attachment: null,
        replyTo: null,
        targetMsgId: String(target),
    };
}
