import assert from "node:assert/strict";
import createIck from "./ick.mjs";
const sources = [
  ["DO .1 <- #1\nDO ABSTAIN FROM (30)\n(20) PLEASE DO COME FROM (10)\nDO READ OUT .1\n(30) DO ABSTAIN FROM (20)\nDO REINSTATE (30)\n(10) PLEASE DO .1 <- #2\nDO GIVE UP\n", true, /if \(!ICKABSTAINED\(\d+\)\) \{\s*goto C\d+;/],
  ["DO .1 <- #42\nPLEASE READ OUT .1\nDO GIVE UP\nDO GIVE UP\n", true],
  ["DO .1 <- #2\nPLEASE DO .2 <- #3\nDO (1000) NEXT\nDO READ OUT .3\nDO GIVE UP\n", true],
  ["DO (4999) NEXT\nPLEASE DO GIVE UP\nDO GIVE UP\nDO GIVE UP\n", false],
];
for (const [source, good, guard] of sources) {
  console.log("emitter case",JSON.stringify(source));
  let stderr = "";
  const m = await createIck({noInitialRun:true, printErr:s=>stderr+=s+"\n", print:()=>{}});
  m.FS.writeFile("/program.i",source);
  let status;
  try { status=m.callMain(guard ? ["-b","-OfN","-c","/program.i"] : ["-b","-c","/program.i"]); }
  catch (e) { if(typeof e.status!=="number"){ console.error(stderr); throw e; } status=e.status; }
  if (good) {
    assert.equal(status,0,stderr);
    const generated = m.FS.readFile("/program.c",{encoding:"utf8"});
    assert.match(generated,/int main\(/);
    if (guard) {
      assert.match(generated, guard);
      assert.doesNotMatch(generated, /guarded native flow/);
    }
  } else {
    assert.notEqual(status,0);
    assert.ok(stderr);
    // Emscripten Node glue records the expected guest failure in the host.
    // Clear only after validating the negative case; assertion failures still fail CI.
    process.exitCode=0;
  }
}
console.log("WASM native C-INTERCAL emitter contract passed");
