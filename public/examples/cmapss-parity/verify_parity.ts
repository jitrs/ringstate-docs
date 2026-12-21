// NASA C-MAPSS FD001 x tsfresh Stream & Live parity example using ringstate-ts (WASM).
//
// Reads local `fd001_input.feather` and `fd001_oracle.feather` from this
// directory, runs RingState `StreamEngine` and `LiveEngine` across all
// 20,631 rows x 14 sensors x 25 features (350 outputs, W = 20), verifies
// row-by-row parity against the oracle, checks Stream == Live bit-exact
// parity, and prints a canonical SHA-256 digest for cross-language verification
// against `verify_parity.py`.
//
// Requirements: `ringstate`, `apache-arrow`, Bun / Node >= 22.15 (native `node:zlib` ZSTD).

import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { performance } from "node:perf_hooks";
import { zstdDecompressSync } from "node:zlib";
import {
  CompressionType,
  type Table,
  compressionRegistry,
  tableFromIPC,
} from "apache-arrow";
import { LiveEngine, StreamEngine, compile, init } from "ringstate";

compressionRegistry.set(CompressionType.ZSTD, {
  decode: (buf: Uint8Array) => new Uint8Array(zstdDecompressSync(buf)),
});

const WINDOW = 20;
const ACTIVE_SENSORS = [
  "s2",
  "s3",
  "s4",
  "s7",
  "s8",
  "s9",
  "s11",
  "s12",
  "s13",
  "s14",
  "s15",
  "s17",
  "s20",
  "s21",
] as const;

const VERIFIED_FEATURES = [
  "mean",
  "sum_values",
  "standard_deviation",
  "variance",
  "skewness",
  "kurtosis",
  "minimum",
  "maximum",
  "absolute_maximum",
  "median",
  "quantile_q25",
  "quantile_q75",
  "abs_energy",
  "root_mean_square",
  "variation_coefficient",
  "mean_change",
  "mean_abs_change",
  "absolute_sum_of_changes",
  "cid_ce",
  "mean_second_derivative_central",
  "linear_trend_slope",
  "linear_trend_intercept",
  "linear_trend_rvalue",
  "first_location_of_maximum",
  "first_location_of_minimum",
] as const;

const HIGHER_MOMENT_FEATURES = new Set<string>(["skewness", "kurtosis"]);
const STANDARD_RTOL = 1e-7;
const STANDARD_ATOL = 1e-8;
const MOMENT_RTOL = 1e-5;
const MOMENT_ATOL = 1e-6;
const ENGINE_PARITY_RTOL = 1e-11;
const ENGINE_PARITY_ATOL = 1e-11;

interface FeatureParityStats {
  feature: string;
  missingMatches: number;
  maxAbsErr: number;
  maxRelErr: number;
  mismatches: number;
  firstMismatch: string | null;
  passed: boolean;
}

interface EngineParitySummary {
  lhsName: string;
  rhsName: string;
  cellsChecked: number;
  maxAbsErr: number;
  maxRelErr: number;
  mismatches: number;
  firstMismatch: string | null;
  passed: boolean;
}

function isMissing(v: number | null | undefined): boolean {
  return v === null || v === undefined || Number.isNaN(v);
}

function tolerancesFor(feature: string): [number, number] {
  if (HIGHER_MOMENT_FEATURES.has(feature)) {
    return [MOMENT_RTOL, MOMENT_ATOL];
  }
  return [STANDARD_RTOL, STANDARD_ATOL];
}

function buildDslScript(sensors: readonly string[], window: number): string {
  const halfSpan = (window - 1) / 2.0;
  const lines: string[] = [
    "# NASA C-MAPSS FD001 x tsfresh 25-feature rolling parity script.",
    "schema {",
    "    engine_id: String",
    "    cycle: Int64",
    ...sensors.map((s) => `    ${s}: Float64`),
    "}",
    "",
    'key entity = "engine_id"',
    'key time = "cycle"',
    "",
    'fn tsfresh_skew(x, w) = (sqrt(w * (w - 1.0)) / (w - 2.0)) * rolling_skew(x, w, min_samples=w).over("engine_id")',
    'fn tsfresh_kurt(x, w) = ((w - 1.0) / ((w - 2.0) * (w - 3.0))) * ((w + 1.0) * rolling_kurt(x, w, min_samples=w).over("engine_id") + 6.0)',
    'fn tsfresh_rms(x, w) = sqrt(rolling_mean(x * x, w, min_samples=w).over("engine_id"))',
    'fn tsfresh_cid_ce(dx, w) = sqrt(rolling_sum(dx * dx, w - 1, min_samples=w - 1).over("engine_id"))',
    'fn tsfresh_mean_second_deriv(dx, w) = (dx - lag(dx, w - 2).over("engine_id")) / (2.0 * (w - 2.0))',
    'fn tsfresh_rvalue(slope, x, w) = sign(slope) * sqrt(rolling_rsquare(x, w, min_samples=w).over("engine_id"))',
    'fn tsfresh_first_loc_max(x, w) = (rolling_idxmax(x, w, min_samples=w).over("engine_id") - 1.0) / w',
    'fn tsfresh_first_loc_min(x, w) = (rolling_idxmin(x, w, min_samples=w).over("engine_id") - 1.0) / w',
    "",
    "export engine_id = $engine_id",
    "export cycle = $cycle",
    "",
  ];

  for (const s of sensors) {
    lines.push(
      `let ${s}_dx = delta($${s}, 1).over("engine_id")`,
      `let ${s}_mu = rolling_mean($${s}, ${window}, min_samples=${window}).over("engine_id")`,
      `let ${s}_sd = rolling_std($${s}, ${window}, min_samples=${window}, ddof=0).over("engine_id")`,
      `let ${s}_slope = rolling_slope($${s}, ${window}, min_samples=${window}).over("engine_id")`,
      `export ${s}__mean = ${s}_mu`,
      `export ${s}__sum_values = rolling_sum($${s}, ${window}, min_samples=${window}).over("engine_id")`,
      `export ${s}__standard_deviation = ${s}_sd`,
      `export ${s}__variance = rolling_var($${s}, ${window}, min_samples=${window}, ddof=0).over("engine_id")`,
      `export ${s}__skewness = tsfresh_skew($${s}, ${window})`,
      `export ${s}__kurtosis = tsfresh_kurt($${s}, ${window})`,
      `export ${s}__minimum = rolling_min($${s}, ${window}, min_samples=${window}).over("engine_id")`,
      `export ${s}__maximum = rolling_max($${s}, ${window}, min_samples=${window}).over("engine_id")`,
      `export ${s}__absolute_maximum = rolling_max(abs($${s}), ${window}, min_samples=${window}).over("engine_id")`,
      `export ${s}__median = rolling_median($${s}, ${window}, min_samples=${window}).over("engine_id")`,
      `export ${s}__quantile_q25 = rolling_quantile($${s}, ${window}, 0.25, min_samples=${window}).over("engine_id")`,
      `export ${s}__quantile_q75 = rolling_quantile($${s}, ${window}, 0.75, min_samples=${window}).over("engine_id")`,
      `export ${s}__abs_energy = rolling_sum($${s} * $${s}, ${window}, min_samples=${window}).over("engine_id")`,
      `export ${s}__root_mean_square = tsfresh_rms($${s}, ${window})`,
      `export ${s}__variation_coefficient = ${s}_sd / ${s}_mu`,
      `export ${s}__mean_change = ($${s} - lag($${s}, ${window - 1}).over("engine_id")) / ${(window - 1).toFixed(1)}`,
      `export ${s}__mean_abs_change = rolling_mean(abs(${s}_dx), ${window - 1}, min_samples=${window - 1}).over("engine_id")`,
      `export ${s}__absolute_sum_of_changes = rolling_sum(abs(${s}_dx), ${window - 1}, min_samples=${window - 1}).over("engine_id")`,
      `export ${s}__cid_ce = tsfresh_cid_ce(${s}_dx, ${window})`,
      `export ${s}__mean_second_derivative_central = tsfresh_mean_second_deriv(${s}_dx, ${window})`,
      `export ${s}__linear_trend_slope = ${s}_slope`,
      `export ${s}__linear_trend_intercept = ${s}_mu - ${s}_slope * ${halfSpan}`,
      `export ${s}__linear_trend_rvalue = tsfresh_rvalue(${s}_slope, $${s}, ${window})`,
      `export ${s}__first_location_of_maximum = tsfresh_first_loc_max($${s}, ${window})`,
      `export ${s}__first_location_of_minimum = tsfresh_first_loc_min($${s}, ${window})`,
      "",
    );
  }
  return lines.join("\n");
}

function cycleSliceBounds(inputTable: Table): Array<[number, number]> {
  const cycleCol = inputTable.getChild("cycle")!;
  const n = inputTable.numRows;
  if (n === 0) return [];
  const bounds: Array<[number, number]> = [];
  let start = 0;
  let prev = BigInt(cycleCol.get(0));
  for (let i = 1; i < n; i++) {
    const cur = BigInt(cycleCol.get(i));
    if (cur < prev) {
      throw new Error(`inputTable must be sorted by cycle ascending at row ${i}`);
    }
    if (cur !== prev) {
      bounds.push([start, i - start]);
      start = i;
      prev = cur;
    }
  }
  bounds.push([start, n - start]);
  return bounds;
}

function buildPerCycleRowObjects(
  inputTable: Table,
  bounds: ReadonlyArray<[number, number]>,
  sensors: readonly string[],
): Array<Array<Record<string, unknown>>> {
  const engineCol = inputTable.getChild("engine_id")!;
  const cycleCol = inputTable.getChild("cycle")!;
  const sensorCols = sensors.map((s) => inputTable.getChild(s)!);

  const perCycle: Array<Array<Record<string, unknown>>> = [];
  for (const [offset, length] of bounds) {
    const rows: Array<Record<string, unknown>> = new Array(length);
    for (let j = 0; j < length; j++) {
      const idx = offset + j;
      const obj: Record<string, unknown> = {
        engine_id: engineCol.get(idx),
        cycle: BigInt(cycleCol.get(idx)),
      };
      for (let k = 0; k < sensors.length; k++) {
        obj[sensors[k]] = sensorCols[k].get(idx);
      }
      rows[j] = obj;
    }
    perCycle.push(rows);
  }
  return perCycle;
}

function collectChunksToColumns(
  chunks: ReadonlyArray<{ table: Table; keepIndices: number[] | null }>,
  featureCols: readonly string[],
  totalRows: number,
): Map<string, Array<number | null>> {
  const out = new Map<string, Array<number | null>>();
  for (const colName of featureCols) {
    out.set(colName, new Array<number | null>(totalRows));
  }
  let cursor = 0;
  for (const { table, keepIndices } of chunks) {
    const count = keepIndices ? keepIndices.length : table.numRows;
    for (const colName of featureCols) {
      const vec = table.getChild(colName)!;
      const dst = out.get(colName)!;
      if (keepIndices) {
        for (let j = 0; j < count; j++) {
          const v = vec.get(keepIndices[j]);
          dst[cursor + j] = v === null || v === undefined ? null : Number(v);
        }
      } else {
        for (let j = 0; j < count; j++) {
          const v = vec.get(j);
          dst[cursor + j] = v === null || v === undefined ? null : Number(v);
        }
      }
    }
    cursor += count;
  }
  if (cursor !== totalRows) {
    throw new Error(`Row count mismatch: collected ${cursor}, expected ${totalRows}`);
  }
  return out;
}

function canonicalColumnsSha256(
  cols: Map<string, Array<number | null>>,
  featureCols: readonly string[],
  nRows: number,
): string {
  const hash = createHash("sha256");
  const validByte = Buffer.allocUnsafe(1);
  const f64Buf = Buffer.allocUnsafe(8);
  const qnanBuf = Buffer.alloc(8);
  qnanBuf.writeBigUInt64LE(0x7ff8000000000000n, 0);

  for (const colName of featureCols) {
    const arr = cols.get(colName)!;
    for (let i = 0; i < nRows; i++) {
      const v = arr[i];
      if (v === null) {
        validByte[0] = 0;
        hash.update(validByte);
      } else {
        validByte[0] = 1;
        hash.update(validByte);
        if (Number.isNaN(v)) {
          hash.update(qnanBuf);
        } else {
          f64Buf.writeDoubleLE(v, 0);
          hash.update(f64Buf);
        }
      }
    }
  }
  return hash.digest("hex");
}

function compareAgainstOracle(
  actualCols: Map<string, Array<number | null>>,
  oracleTable: Table,
  sensors: readonly string[],
  features: readonly string[],
  window: number,
): FeatureParityStats[] {
  const nRows = oracleTable.numRows;
  const cycleCol = oracleTable.getChild("cycle")!;
  const engineCol = oracleTable.getChild("engine_id")!;
  const cycles = new Int32Array(nRows);
  for (let i = 0; i < nRows; i++) {
    cycles[i] = Number(cycleCol.get(i));
  }

  const results: FeatureParityStats[] = [];
  for (const feature of features) {
    const [rtol, atol] = tolerancesFor(feature);
    let missingMatches = 0;
    let maxAbsErr = 0.0;
    let maxRelErr = 0.0;
    let mismatches = 0;
    let firstMismatch: string | null = null;

    for (const sensor of sensors) {
      const colName = `${sensor}__${feature}`;
      const actVals = actualCols.get(colName)!;
      const oraVec = oracleTable.getChild(colName)!;

      for (let i = 0; i < nRows; i++) {
        const cyc = cycles[i];
        const a = actVals[i];
        const rawB = oraVec.get(i);
        const b = rawB === null || rawB === undefined ? null : Number(rawB);
        const aMiss = isMissing(a);
        const bMiss = isMissing(b);

        if (cyc < window) {
          if (aMiss && bMiss) {
            missingMatches++;
          } else {
            mismatches++;
            if (firstMismatch === null) {
              firstMismatch = `${colName}[row=${i}, ${engineCol.get(i)}, cycle=${cyc}]: warmup actual=${a} oracle=${b}`;
            }
          }
          continue;
        }
        if (aMiss && bMiss) {
          missingMatches++;
          continue;
        }
        if (aMiss !== bMiss) {
          mismatches++;
          if (firstMismatch === null) {
            firstMismatch = `${colName}[row=${i}, ${engineCol.get(i)}, cycle=${cyc}]: missingness actual=${a} oracle=${b}`;
          }
          continue;
        }
        const av = a as number;
        const bv = b as number;
        const absErr = Math.abs(av - bv);
        const denom = Math.max(Math.abs(av), Math.abs(bv));
        const relErr = denom > 0.0 ? absErr / denom : absErr;
        if (absErr > maxAbsErr) maxAbsErr = absErr;
        if (relErr > maxRelErr) maxRelErr = relErr;

        if (absErr > atol + rtol * denom) {
          mismatches++;
          if (firstMismatch === null) {
            firstMismatch = `${colName}[row=${i}, ${engineCol.get(i)}, cycle=${cyc}]: actual=${av} oracle=${bv} (abs=${absErr.toExponential(3)})`;
          }
        }
      }
    }

    results.push({
      feature,
      missingMatches,
      maxAbsErr,
      maxRelErr,
      mismatches,
      firstMismatch,
      passed: mismatches === 0,
    });
  }
  return results;
}

function compareEngineColumns(
  lhs: Map<string, Array<number | null>>,
  rhs: Map<string, Array<number | null>>,
  lhsName: string,
  rhsName: string,
  featureCols: readonly string[],
  nRows: number,
): EngineParitySummary {
  let cellsChecked = 0;
  let maxAbsErr = 0.0;
  let maxRelErr = 0.0;
  let mismatches = 0;
  let firstMismatch: string | null = null;

  for (const colName of featureCols) {
    const lArr = lhs.get(colName)!;
    const rArr = rhs.get(colName)!;
    for (let i = 0; i < nRows; i++) {
      cellsChecked++;
      const a = lArr[i];
      const b = rArr[i];
      const aMiss = isMissing(a);
      const bMiss = isMissing(b);
      if (aMiss && bMiss) continue;
      if (aMiss !== bMiss) {
        mismatches++;
        if (firstMismatch === null) {
          firstMismatch = `${colName}[row=${i}]: ${lhsName}=${a} vs ${rhsName}=${b}`;
        }
        continue;
      }
      const av = a as number;
      const bv = b as number;
      const absErr = Math.abs(av - bv);
      const denom = Math.max(Math.abs(av), Math.abs(bv));
      const relErr = denom > 0.0 ? absErr / denom : absErr;
      if (absErr > maxAbsErr) maxAbsErr = absErr;
      if (relErr > maxRelErr) maxRelErr = relErr;
      if (absErr > ENGINE_PARITY_ATOL + ENGINE_PARITY_RTOL * denom) {
        mismatches++;
        if (firstMismatch === null) {
          firstMismatch = `${colName}[row=${i}]: ${lhsName}=${av} vs ${rhsName}=${bv} (abs=${absErr.toExponential(3)})`;
        }
      }
    }
  }

  return {
    lhsName,
    rhsName,
    cellsChecked,
    maxAbsErr,
    maxRelErr,
    mismatches,
    firstMismatch,
    passed: mismatches === 0,
  };
}

async function main(): Promise<void> {
  const inputTable = tableFromIPC(readFileSync("fd001_input.feather"));
  const oracleTable = tableFromIPC(readFileSync("fd001_oracle.feather"));
  const nRows = inputTable.numRows;

  await init();

  const script = buildDslScript(ACTIVE_SENSORS, WINDOW);
  const tCompile0 = performance.now();
  const plan = compile(script);
  const compileSec = (performance.now() - tCompile0) / 1000.0;

  const lean = plan.verifyLean();
  if (!lean.passed) {
    throw new Error(`Lean 4 verification failed: ${lean.issues.join("; ")}`);
  }

  const bounds = cycleSliceBounds(inputTable);
  const featureCols = ACTIVE_SENSORS.flatMap((s) =>
    VERIFIED_FEATURES.map((f) => `${s}__${f}`),
  );

  // 1. StreamEngine: 362 incremental cycle slices
  const streamChunks: Array<{ table: Table; keepIndices: number[] | null }> = [];
  const tStream0 = performance.now();
  const streamEng = StreamEngine.build(plan);
  for (const [offset, length] of bounds) {
    const slice = inputTable.slice(offset, offset + length);
    streamChunks.push({ table: streamEng.step(slice), keepIndices: null });
  }
  const streamSec = (performance.now() - tStream0) / 1000.0;
  streamEng.free();

  // 2. LiveEngine: 20,631 per-entity put() + 362 commit()
  const perCycleRows = buildPerCycleRowObjects(inputTable, bounds, ACTIVE_SENSORS);
  const liveChunks: Array<{ table: Table; keepIndices: number[] | null }> = [];
  const tLive0 = performance.now();
  const liveEng = LiveEngine.build(plan);
  for (const cycleRows of perCycleRows) {
    for (const row of cycleRows) {
      liveEng.put(row);
    }
    const committed = liveEng.commit();
    let keepIndices: number[] | null = null;
    if (committed.numRows !== cycleRows.length) {
      const activeIds = new Set(cycleRows.map((r) => r.engine_id as string));
      const eidCol = committed.getChild("engine_id")!;
      keepIndices = [];
      for (let i = 0; i < committed.numRows; i++) {
        if (activeIds.has(eidCol.get(i))) keepIndices.push(i);
      }
    }
    liveChunks.push({ table: committed, keepIndices });
  }
  const liveSec = (performance.now() - tLive0) / 1000.0;
  liveEng.free();
  plan.free();

  const streamCols = collectChunksToColumns(streamChunks, featureCols, nRows);
  const liveCols = collectChunksToColumns(liveChunks, featureCols, nRows);

  const oracleStats = compareAgainstOracle(
    streamCols,
    oracleTable,
    ACTIVE_SENSORS,
    VERIFIED_FEATURES,
    WINDOW,
  );
  const streamVsLive = compareEngineColumns(
    streamCols,
    liveCols,
    "Stream",
    "Live",
    featureCols,
    nRows,
  );

  const streamSha = canonicalColumnsSha256(streamCols, featureCols, nRows);
  const liveSha = canonicalColumnsSha256(liveCols, featureCols, nRows);

  console.log(
    `NASA C-MAPSS FD001 TypeScript/WASM Parity (${nRows.toLocaleString()} rows x ${ACTIVE_SENSORS.length} sensors x ${VERIFIED_FEATURES.length} features = ${featureCols.length} outputs, W=${WINDOW})`,
  );
  console.log("Lean 4 Verification: PASSED\n");
  console.log(
    `${"Feature Family".padEnd(32)} ${"Max Abs Err".padStart(12)} ${"Max Rel Err".padStart(12)} ${"Missing OK".padStart(11)} ${"Status".padStart(8)}`,
  );
  console.log("-".repeat(79));
  for (const st of oracleStats) {
    const status = st.passed ? "PASS" : `FAIL(${st.mismatches})`;
    console.log(
      `${st.feature.padEnd(32)} ${st.maxAbsErr.toExponential(3).padStart(12)} ${st.maxRelErr.toExponential(3).padStart(12)} ${st.missingMatches.toLocaleString().padStart(11)} ${status.padStart(8)}`,
    );
    if (st.firstMismatch) console.log(`  -> ${st.firstMismatch}`);
  }

  console.log("\nInternal 2-Engine Parity (Stream == Live, rtol=1e-11, atol=1e-11):");
  console.log(
    `  Stream vs Live: max_abs=${streamVsLive.maxAbsErr.toExponential(3)}, max_rel=${streamVsLive.maxRelErr.toExponential(3)}, cells=${streamVsLive.cellsChecked.toLocaleString()} [${streamVsLive.passed ? "PASS" : "FAIL"}]`,
  );
  console.log("\nCanonical Output SHA-256 (7,220,850 cells):");
  console.log(`  StreamEngine (TS/WASM): ${streamSha}`);
  console.log(`  LiveEngine   (TS/WASM): ${liveSha}`);
  console.log("\nWall-Clock Timing (TypeScript / WASM):");
  console.log(`  ringstate compile : ${compileSec.toFixed(3).padStart(8)} s`);
  console.log(`  StreamEngine      : ${streamSec.toFixed(3).padStart(8)} s`);
  console.log(`  LiveEngine        : ${liveSec.toFixed(3).padStart(8)} s`);

  const allOk = oracleStats.every((s) => s.passed) && streamVsLive.passed && streamSha === liveSha;
  if (!allOk) process.exit(1);
}

await main();
