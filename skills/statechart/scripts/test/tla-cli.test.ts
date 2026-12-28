import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { once } from "node:events";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { setTimeout as sleep } from "node:timers/promises";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const entry = path.join(here, "../statechart.ts");
const skipTlc = !process.env.TLA2TOOLS && "set TLA2TOOLS to the path of tla2tools.jar to run TLC";

function fixture(tmp: string, name: string, config: string) {
  const spec = path.join(tmp, `${name}.tla`);
  const cfg = path.join(tmp, `${name}.cfg`);
  fs.writeFileSync(
    spec,
    [
      `---- MODULE ${name} ----`,
      "EXTENDS Naturals",
      "VARIABLE x",
      "Init == x = 0",
      "Next == x < 2 /\\ x' = x + 1",
      "TypeOK == x \\in 0..2",
      "Bad == x < 2",
      "====",
      "",
    ].join("\n"),
  );
  fs.writeFileSync(cfg, config);
  return { spec, cfg };
}

function runCli(args: string[], env: NodeJS.ProcessEnv = process.env) {
  return spawnSync(process.execPath, [entry, ...args], { encoding: "utf8", env });
}

test("TLA clean results publish a chart and report", { skip: skipTlc }, () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "statechart-tla-clean-"));
  try {
    const { spec, cfg } = fixture(tmp, "CleanTla", "INIT Init\nNEXT Next\nINVARIANT TypeOK\nCHECK_DEADLOCK FALSE\n");
    const out = path.join(tmp, "out");
    const result = runCli([spec, "--config", cfg, "--out", out]);
    assert.equal(result.stderr, "");
    assert.equal(result.status, 0);
    assert.ok(fs.existsSync(path.join(out, "chart.mmd")));
    assert.ok(fs.existsSync(path.join(out, "report.md")));
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test("TLA findings publish their report with exit code 1", { skip: skipTlc }, () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "statechart-tla-finding-"));
  try {
    const { spec, cfg } = fixture(tmp, "FindingTla", "INIT Init\nNEXT Next\nINVARIANT Bad\nCHECK_DEADLOCK FALSE\n");
    const out = path.join(tmp, "out");
    const result = runCli([spec, "--config", cfg, "--out", out]);
    assert.equal(result.stderr, "");
    assert.equal(result.status, 1);
    assert.match(fs.readFileSync(path.join(out, "report.md"), "utf8"), /Bad/);
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test("TLA errors leave the output destination unpublished", { skip: skipTlc }, () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "statechart-tla-error-"));
  try {
    const spec = path.join(tmp, "Broken.tla");
    const cfg = path.join(tmp, "Broken.cfg");
    const out = path.join(tmp, "out");
    fs.writeFileSync(spec, "not a TLA module\n");
    fs.writeFileSync(cfg, "INIT Init\nNEXT Next\n");
    const result = runCli([spec, "--config", cfg, "--out", out]);
    assert.equal(result.status, 2);
    assert.equal(fs.existsSync(out), false);
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test(
  "TLA SIGTERM kills the worker group and leaves output unpublished",
  { skip: skipTlc || process.platform === "win32" },
  async () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "statechart-tla-signal-"));
    try {
      const { spec, cfg } = fixture(tmp, "SignalTla", "INIT Init\nNEXT Next\nINVARIANT TypeOK\n");
      const java = path.join(tmp, "java");
      const marker = path.join(tmp, "java-started");
      const out = path.join(tmp, "out");
      fs.writeFileSync(java, `#!/bin/sh\nprintf started > "${marker}"\nexec sleep 30\n`);
      fs.chmodSync(java, 0o755);
      const child = spawn(process.execPath, [entry, spec, "--config", cfg, "--out", out], {
        env: { ...process.env, JAVA: java },
        stdio: ["ignore", "ignore", "pipe"],
      });
      let stderr = "";
      child.stderr?.on("data", (chunk: Buffer) => (stderr += chunk));
      const deadline = Date.now() + 5000;
      while (!fs.existsSync(marker) && Date.now() < deadline) await sleep(10);
      assert.ok(fs.existsSync(marker), "Java test process did not start");
      child.kill("SIGTERM");
      const [code] = (await once(child, "close")) as [number | null, NodeJS.Signals | null];
      assert.equal(code, 143);
      assert.match(stderr, /SIGTERM stopped the check/);
      assert.equal(fs.existsSync(out), false);
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  },
);
