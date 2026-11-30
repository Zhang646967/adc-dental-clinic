// Convert an Astah EMF export while keeping Unicode label text inside the PDF.
// Supply the entry point of the pinned @s8fy/emf2svg 1.3.2 package explicitly.
const fs = require("node:fs");
const path = require("node:path");

const [converter, input, output] = process.argv.slice(2);
if (!converter || !input || !output) throw new Error("Usage: node export_emf.cjs converter emf svg");

const {emf2svg} = require(path.resolve(converter));
const emf = fs.readFileSync(input);
if (emf.readUInt32LE(0) !== 1 || emf.readUInt32LE(40) !== 0x464d4520) {
  throw new Error("Input must be a Windows enhanced metafile");
}
const [left, top, right, bottom] = [8, 12, 16, 20].map(offset => emf.readInt32LE(offset));
const margin = 12;
const width = right - left + 2 * margin;
const height = bottom - top + 2 * margin;
if (width <= 2 * margin || height <= 2 * margin) throw new Error("Invalid source drawing bounds");
const svg = emf2svg(emf);
const converted = svg.replace(/<svg\b[^>]*?\sviewBox="[^"]+"/,
  tag => tag.replace(/\s(?:width|height|viewBox)="[^"]+"/g, "")
    + ` width="${width}" height="${height}" viewBox="${left - margin} ${top - margin} ${width} ${height}"`);
if (converted === svg || !/<text\b/.test(converted)) {
  throw new Error("The export must retain its vector viewport and searchable labels");
}
fs.writeFileSync(output, converted);
