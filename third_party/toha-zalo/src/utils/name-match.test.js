import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { matchName, normalizeName, pickBest, rankFriends, strongest } from "./name-match.js";

/** TOHA issue #2061: a private message went to someone whose name only contained the name the owner gave. */
describe("name-match", () => {
    it("normalizes accents, đ, case and punctuation", () => {
        assert.equal(normalizeName("  Đặng   Quý - QV. "), "dang quy qv");
        assert.equal(normalizeName(null), "");
    });

    it("tells a whole name, whole words and a piece of a word apart", () => {
        assert.equal(matchName("Nguyễn Thanh Quý", "nguyen thanh quy"), "exact");
        assert.equal(matchName("Quý", "Nguyễn Thanh Quý"), "words");
        assert.equal(matchName("thanh quy", "Nguyễn Thanh Quý"), "words");
        assert.equal(matchName("Quy", "Quỳnh"), "partial");
        assert.equal(matchName("Quý", "Lan"), null);
        assert.equal(matchName("", "Lan"), null);
        assert.equal(matchName("...", "Lan"), null);
    });

    it("keeps the strongest of several matches", () => {
        assert.equal(strongest([null, "partial", "words"]), "words");
        assert.equal(strongest([null, null]), null);
    });

    it("picks the only exact match, else the only whole-word match, else nobody", () => {
        const h = (name, match) => ({ name, match });
        assert.equal(pickBest([h("Quý", "exact"), h("Nguyễn Thanh Quý", "words")]).name, "Quý");
        assert.equal(pickBest([h("Nguyễn Thanh Quý", "words"), h("Quỳnh", "partial")]).name, "Nguyễn Thanh Quý");
        assert.equal(pickBest([h("Quý", "exact"), h("Quỳ", "exact")]), null);
        assert.equal(pickBest([h("Thanh Quý", "words"), h("Quý Lan", "words")]), null);
        assert.equal(pickBest([h("Quỳnh", "partial")]), null);
        assert.equal(pickBest([]), null);
    });

    it("ranks friends whole-word first, matching either name", () => {
        const friends = [
            { userId: "1", displayName: "Quỳnh", zaloName: "quynh" },
            { userId: "2", displayName: "Nguyễn Thanh Quý", zaloName: "ntq" },
            { userId: "3", displayName: "Lan", zaloName: "Quý Lan" },
            { userId: "4", displayName: "Hà", zaloName: "ha" },
        ];
        const got = rankFriends(friends, "quy");
        assert.deepEqual(
            got.map((f) => [f.userId, f.match]),
            [
                ["3", "words"],
                ["2", "words"],
                ["1", "partial"],
            ],
        );
        assert.equal(got[0].displayName, "Lan");
    });
});
