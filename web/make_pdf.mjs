// Makes the quote PDF outside the browser:  node web/make_pdf.mjs quote.json out.pdf
import { readFileSync, writeFileSync } from "node:fs";
import { quotePdf } from "./src/quote-pdf.mjs";

const [source, target] = process.argv.slice(2);
if (!source || !target) {
  console.error("Use: node web/make_pdf.mjs quote.json out.pdf");
  process.exit(2);
}
writeFileSync(target, quotePdf(JSON.parse(readFileSync(source, "utf8"))));
