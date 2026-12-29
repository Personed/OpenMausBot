// pdf.js asks for a character map by name (for Japanese, Chinese and Korean text) and for a standard font by
// file name (for PDFs that use the 14 base fonts without embedding them). Both ship inside pdfjs-dist; the build emits
// each as its own asset, so the viewer reads them from the app and never from the network.
import { serverFetch } from "./relay-server";

const cMaps = import.meta.glob<string>("/node_modules/pdfjs-dist/cmaps/*.bcmap", { eager: true, query: "?url&no-inline", import: "default" });
const standardFonts = import.meta.glob<string>("/node_modules/pdfjs-dist/standard_fonts/*.{pfb,ttf}", { eager: true, query: "?url&no-inline", import: "default" });
// The character maps (Adobe, BSD), Foxit fonts (BSD) and Liberation fonts (OFL) ask that their notices travel with them.
const licenses = import.meta.glob<string>(["/node_modules/pdfjs-dist/cmaps/LICENSE", "/node_modules/pdfjs-dist/standard_fonts/LICENSE_*"], { eager: true, query: "?url&no-inline", import: "default" });

function byFileName(files: Record<string, string>): Map<string, string> {
  return new Map(Object.entries(files).map(([path, url]) => [path.slice(path.lastIndexOf("/") + 1), url]));
}

const cMapUrls = byFileName(cMaps);
const standardFontUrls = byFileName(standardFonts);

async function readBundled(urls: Map<string, string>, name: string): Promise<Uint8Array> {
  const url = urls.get(name);
  if (!url) throw new Error(`pdf.js asked for a file the app does not ship: ${name}`);
  const response = await serverFetch(url);
  if (!response.ok) throw new Error(`Could not read ${name}: ${response.status}`);
  return new Uint8Array(await response.arrayBuffer());
}

// pdf.js calls the factory's `fetch`; written as a field, so the bare-fetch guard (relay-server-callers.test.ts)
// does not read the method as a call to the global.
const bundledBinaryData: Record<string, Map<string, string>> = { cMapUrl: cMapUrls, standardFontDataUrl: standardFontUrls };

/** pdf.js `BinaryDataFactory`: the character maps and standard fonts bundled with the app. */
export class BundledBinaryData {
  fetch = async ({ kind, filename }: { kind: string; filename: string }): Promise<Uint8Array> => {
    const urls = bundledBinaryData[kind];
    if (!urls) throw new Error(`pdf.js asked for a kind of file the app does not ship: ${kind}`);
    return readBundled(urls, filename);
  };
}

export const bundledPdfAssetCounts = { cMaps: cMapUrls.size, standardFonts: standardFontUrls.size, licenses: Object.keys(licenses).length };
