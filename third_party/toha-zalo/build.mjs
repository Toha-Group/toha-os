/**
 * Đóng gói `src/` cùng mọi thư viện thành MỘT tệp `toha-zalo.mjs`, để máy cài TOHA không phải tải gì thêm.
 *
 *     npm ci --ignore-scripts && npm test && npm run build
 *
 * Sửa `src/` hay đổi bản thư viện xong thì chạy lại, commit cả ba tệp sinh ra. Cùng đầu vào thì ra cùng kết quả.
 */
import { build } from "esbuild";
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const { name, version } = JSON.parse(readFileSync(join(HERE, "package.json"), "utf8"));
const OUT = join(HERE, "toha-zalo.mjs");
const PKG_READ = /JSON\.parse\(readFileSync\(join\(__dirname, [^)]*package\.json"\), "utf8"\)\)/;

const result = await build({
    absWorkingDir: HERE,
    entryPoints: ["src/index.js"],
    outfile: OUT,
    bundle: true,
    platform: "node",
    format: "esm",
    target: "node20",
    minifyWhitespace: true,
    minifySyntax: true,
    legalComments: "none", // toàn văn giấy phép nằm ở THIRD-PARTY-LICENSES.txt
    metafile: true,
    // Vài thư viện còn gọi require() lúc chạy.
    banner: { js: 'import { createRequire as __cr } from "node:module"; const require = __cr(import.meta.url);' },
    plugins: [
        {
            // Mã đọc tên và số bản từ package.json; tệp gộp đứng một mình nên ghi thẳng hai giá trị đó vào.
            name: "inline-package-json",
            setup(b) {
                b.onLoad({ filter: /\.js$/ }, ({ path }) => {
                    if (path.includes("node_modules")) return undefined;
                    const text = readFileSync(path, "utf8");
                    return { contents: text.replace(PKG_READ, JSON.stringify({ name, version })), loader: "js" };
                });
            },
        },
    ],
});

// Giấy phép của đúng những thư viện có mã trong tệp gộp.
const dirs = new Set();
for (const file of Object.keys(result.metafile.inputs)) {
    const m = file.match(/^(.*node_modules\/(?:@[^/]+\/)?[^/]+)\//);
    if (m) dirs.add(m[1]);
}
const parts = [...dirs].sort().map((dir) => {
    const pkg = JSON.parse(readFileSync(join(HERE, dir, "package.json"), "utf8"));
    const files = readdirSync(join(HERE, dir)).filter((f) => /^(licen[cs]e|copying|notice)/i.test(f)).sort();
    const text = files.map((f) => readFileSync(join(HERE, dir, f), "utf8").replace(/\r\n/g, "\n").trim()).join("\n\n");
    const author = typeof pkg.author === "string" ? pkg.author : pkg.author?.name || "";
    const license = pkg.license || (pkg.licenses || []).map((l) => l.type).join(", ");
    if (!license) throw new Error(`${pkg.name}: không ghi giấy phép`);
    return `${pkg.name} ${pkg.version} (${license})\n\n${text || `Tác giả: ${author || "xem gói trên npm"}. Gói không kèm tệp giấy phép.`}`;
});
writeFileSync(join(HERE, "THIRD-PARTY-LICENSES.txt"), parts.join(`\n\n${"=".repeat(80)}\n\n`) + "\n");

// Mã băm của mọi thứ quyết định nội dung tệp gộp: kiểm thử dùng nó để báo khi sửa nguồn mà quên đóng gói lại.
const walk = (dir) =>
    readdirSync(join(HERE, dir), { withFileTypes: true }).flatMap((e) =>
        e.isDirectory() ? walk(`${dir}/${e.name}`) : [`${dir}/${e.name}`],
    );
const inputs = [...walk("src").filter((f) => f.endsWith(".js") && !f.endsWith(".test.js")), "package-lock.json"].sort();
const h = createHash("sha256");
for (const f of inputs) h.update(f + "\0").update(readFileSync(join(HERE, f), "utf8").replace(/\r\n/g, "\n")).update("\0");
if (!existsSync(OUT)) throw new Error("không thấy tệp gộp");
const bundle = createHash("sha256").update(readFileSync(OUT)).digest("hex");
writeFileSync(join(HERE, "BUILD.json"), JSON.stringify({ name, version, source: h.digest("hex"), bundle }, null, 2) + "\n");
console.log(`${name} ${version}: ${dirs.size} thư viện`);
