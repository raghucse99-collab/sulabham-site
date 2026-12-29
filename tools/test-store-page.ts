// Static regression checks for the public Premium Store.
// These checks protect the existing product catalogue and legacy purchase path;
// they do not replace browser testing or live payment-provider tests.
const html = await Deno.readTextFile("store.html");
const checks: Array<[string, boolean]> = [
  ["store page has a document title", /<title>[^<]+<\/title>/i.test(html)],
  ["English and Telugu language controls exist", /data-lang=["']en["']/.test(html) && /data-lang=["']te["']/.test(html)],
  ["category filters exist", /data-filter=["']appsc["']/.test(html) && /data-filter=["']teaching["']/.test(html)],
  ["six product cards remain present", (html.match(/<article\s+class=["']card["']/g) ?? []).length === 6],
  ["Group 1 and 2 prelims pack remains listed", /Group 1 & 2 Prelims Pack/.test(html) && /<div class=["']price["']>₹499/.test(html)],
  ["Group 2 complete pack remains listed", /Group 2 Complete Pack/.test(html) && /<div class=["']price["']>₹549/.test(html)],
  ["ASO Paper II remains listed", /ASO Paper II Course/.test(html) && /<div class=["']price["']>₹299/.test(html)],
  ["DSC SGT remains listed", /DSC SGT Complete Course/.test(html) && /href=["']dsc-sgt\.html["']/.test(html)],
  ["AEE course remains listed", /AEE Complete Course/.test(html) && /href=["']aee\.html["']/.test(html)],
  ["monthly current affairs pack remains listed", /Monthly Current Affairs Pack/.test(html) && /<div class=["']price["']>₹29/.test(html)],
  ["product cards link to existing course pages", /href=["']prelims\.html["']/.test(html) && /href=["']group2-pack\.html["']/.test(html) && /href=["']aso\.html["']/.test(html) && /href=["']dsc-sgt\.html["']/.test(html) && /href=["']aee\.html["']/.test(html) && /href=["']ca\.html["']/.test(html)],
  ["legacy UPI/device unlock notice remains visible", /existing UPI and device-specific unlock process/.test(html)],
  ["automated checkout is not advertised as enabled", /Automated online checkout and account-based access are not enabled yet/.test(html)],
  ["no payment checkout function is called by the store", !/functions\.invoke\(["']create-checkout["']/.test(html)],
];
const failures = checks.filter(([, ok]) => !ok).map(([label]) => label);
if (failures.length) {
  console.error("Store regression checks failed:");
  for (const failure of failures) console.error("- " + failure);
  Deno.exit(1);
}
console.log("Store regression checks passed (" + checks.length + " checks).");
