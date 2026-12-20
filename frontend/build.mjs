import { build } from "esbuild";
import { copyFileSync } from "node:fs";
await build({
  entryPoints: ["app.jsx"],
  bundle: true,
  minify: true,
  outdir: "dist",
  loader: { ".woff2": "file" },
  define: { "process.env.NODE_ENV": '"production"' },
});
copyFileSync("index.html", "dist/index.html");
