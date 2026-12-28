/**
 * Send a real Zalo sticker picked by mood or by keyword. Backs the `zalo_send_sticker` tool.
 *
 * A model cannot know Zalo's sticker ids, so it names a mood ("thanks") or a few words. The words go to Zalo's own
 * sticker suggestions (`getStickers`), the ids to `getStickersDetail` (sending needs the pack id and the type), and
 * one of the first few is sent, picked at random so the same mood does not always give the same picture.
 *
 * The moods and the order "ask for the exact words, then fall back to words known to have stickers" come from the
 * TOHA owner's earlier OpenClaw bot, where they were used on live Zalo chats.
 */

/** Mood -> the words to look up, best first. The later ones are common words that always have stickers. */
export const STICKER_MOODS = {
    hello: ["xin chào", "hello"],
    goodbye: ["tạm biệt", "hello"],
    thanks: ["cảm ơn", "thank"],
    agree: ["ok", "like"],
    happy: ["vui", "haha"],
    laugh: ["haha", "vui"],
    love: ["yêu", "love"],
    cute: ["cute", "yêu"],
    wow: ["wow", "vui"],
    celebrate: ["chúc mừng", "wow", "vui"],
    encouragement: ["cố lên", "ok", "vui"],
    tease: ["haha", "vui"],
    sad: ["buồn", "khóc"],
    sorry: ["xin lỗi", "sorry", "buồn"],
    angry: ["giận", "buồn"],
};

const PICK_FROM = 5; // the first suggestions fit the words best
const CACHE_TTL_MS = 60 * 60 * 1000;
const CACHE_MAX = 100;
const cache = new Map(); // words -> { at, stickers }

const usable = (s) => Number(s?.id) > 0 && Number(s?.cateId) > 0 && Number(s?.type) > 0;

/**
 * The words to try for a request, without repeats: the caller's own first, then the mood's.
 * @param {{ mood?: string, keyword?: string }} args
 * @returns {string[]}
 */
export function stickerWords({ mood, keyword }) {
    const own = String(keyword ?? "")
        .trim()
        .replace(/\s+/g, " ")
        .toLowerCase()
        .slice(0, 80);
    const known = STICKER_MOODS[String(mood ?? "").trim().toLowerCase()] ?? [];
    return [...new Set([own, ...known])].filter(Boolean);
}

async function findStickers(api, words, now) {
    const kept = cache.get(words);
    if (kept && now - kept.at < CACHE_TTL_MS) return kept.stickers;
    const ids = (await api.getStickers(words)) ?? [];
    const details = ids.length ? await api.getStickersDetail(ids.slice(0, PICK_FROM)) : [];
    const stickers = (details ?? []).filter(usable).map(({ id, cateId, type }) => ({ id, cateId, type }));
    if (stickers.length) {
        if (cache.size >= CACHE_MAX) cache.delete(cache.keys().next().value);
        cache.set(words, { at: now, stickers });
    }
    return stickers;
}

/**
 * Find a sticker and send it once. A failed send is never retried with another sticker: it may have arrived.
 * @param {object} api - zca-js API instance (getStickers, getStickersDetail, sendSticker)
 * @param {{ threadId: string, threadType?: number, mood?: string, keyword?: string }} args
 * @param {{ random?: () => number, now?: () => number }} [opts]
 * @returns {Promise<{ success: true, messageId: string|null, stickerId: number, keyword: string }>}
 * @throws {Error} no mood or keyword, nothing found, or Zalo refused the send
 */
export async function sendStickerByMood(api, args, { random = Math.random, now = Date.now } = {}) {
    const words = stickerWords(args);
    if (!words.length) {
        throw new Error(`Give a keyword or a mood, one of: ${Object.keys(STICKER_MOODS).join(", ")}`);
    }
    for (const w of words) {
        const stickers = await findStickers(api, w, now());
        if (!stickers.length) continue;
        const sticker = stickers[Math.floor(random() * stickers.length)];
        const result = await api.sendSticker(sticker, args.threadId, Number(args.threadType ?? 0));
        const messageId = result?.msgId ?? result?.message?.msgId ?? null;
        return {
            success: true,
            messageId: messageId === null ? null : String(messageId),
            stickerId: sticker.id,
            keyword: w,
        };
    }
    throw new Error(`No Zalo sticker found for: ${words.join(", ")}`);
}

/** Forget looked-up stickers (tests). */
export function clearStickerCache() {
    cache.clear();
}
