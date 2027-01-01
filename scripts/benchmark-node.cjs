// Compare two Node executables against the same production build.
// Usage: node scripts/benchmark-node.cjs <baseline-node> <candidate-node>
const { spawn } = require("node:child_process");
const http = require("node:http");
const path = require("node:path");
const { performance } = require("node:perf_hooks");

const executables = process.argv.slice(2);
if (executables.length !== 2) {
  console.error("Provide baseline and candidate Node executable paths.");
  process.exit(1);
}
const ports = [43122, 43126];
const servers = [];
const agent = new http.Agent({ keepAlive: true, maxSockets: 16 });
const next = path.resolve("node_modules/next/dist/bin/next");
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function request(port, route) {
  return new Promise((resolve, reject) => {
    const req = http.get({ host: "127.0.0.1", port, path: route, agent }, (res) => {
      res.resume();
      res.on("end", () => resolve(res.statusCode));
    });
    req.setTimeout(10000, () => req.destroy(new Error("Request timed out")));
    req.on("error", reject);
  });
}

async function measure(port, route, status, count) {
  let nextIndex = 0;
  const latencies = [];
  const start = performance.now();
  await Promise.all(Array.from({ length: 16 }, async () => {
    while (nextIndex++ < count) {
      const before = performance.now();
      const actual = await request(port, route);
      if (actual !== status) throw new Error(`Unexpected HTTP ${actual} on ${route}`);
      latencies.push(performance.now() - before);
    }
  }));
  const elapsed = performance.now() - start;
  latencies.sort((a, b) => a - b);
  return { rps: count * 1000 / elapsed, p95: latencies[Math.ceil(count * 0.95) - 1] };
}

async function main() {
  try {
    for (let i = 0; i < 2; i++) {
      servers.push(spawn(executables[i], [next, "start", "-H", "127.0.0.1", "-p", String(ports[i])], {
        stdio: "ignore", windowsHide: true,
        env: { ...process.env, NEXT_TELEMETRY_DISABLED: "1" },
      }));
      for (let attempt = 0; ; attempt++) {
        if (attempt === 120 || servers[i].exitCode !== null) throw new Error("Server failed to start");
        try {
          if (await request(ports[i], "/api/auth/me") === 401) break;
        } catch {}
        await sleep(250);
      }
    }
    for (const [route, status] of [["/api/auth/me", 401], ["/auth/sign-in", 200]]) {
      for (const port of ports) await measure(port, route, status, 200);
      const results = [[], []];
      for (let round = 0; round < 5; round++) {
        for (const i of (round % 2 ? [1, 0] : [0, 1])) {
          results[i].push(await measure(ports[i], route, status, 1000));
        }
      }
      for (let i = 0; i < 2; i++) {
        const median = (key) => results[i].map((r) => r[key]).sort((a, b) => a - b)[2];
        console.log(JSON.stringify({ route, node: executables[i], rps: +median("rps").toFixed(1), p95ms: +median("p95").toFixed(2) }));
      }
    }
  } finally {
    agent.destroy();
    for (const server of servers) server.kill();
  }
}
main().catch((error) => { console.error(error); process.exitCode = 1; });
