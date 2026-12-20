import { build } from "esbuild";
import { copyFileSync } from "node:fs";
const api = process.env.PUBLIC_API_ORIGIN || "";
const test = !process.env.VERCEL && /^http:\/\/127\.0\.0\.1:\d+$/.test(api);
if (!test && !/^https:\/\/[a-z0-9-]+\.onrender\.com$/.test(api))
  throw Error("Set PUBLIC_API_ORIGIN to your Render HTTPS origin without a trailing slash");
await build({
  entryPoints: { app: "app.jsx" },
  bundle: true,
  minify: true,
  outdir: "public-dist",
  loader: { ".woff2": "file" },
  define: { PUBLIC_API_ORIGIN: JSON.stringify(api), "process.env.NODE_ENV": '"production"' },
});
copyFileSync("index.html", "public-dist/index.html");
copyFileSync("dist/utilities.css", "public-dist/utilities.css");
