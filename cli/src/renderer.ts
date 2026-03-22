/**
 * CLI Report Renderer
 *
 * Provides colorful console output for the EMR Gossip Network CLI.
 * Supports multiple rendering modes: console, table, card, progress bar, and error display.
 */

import chalk from "chalk";
import Table from "cli-table3";

/**
 * Report data types
 */
export interface Contradiction {
  id: string;
  patient_id: string;
  type: "temporal" | "medication" | "diagnosis" | "department" | "semantic";
  severity: "info" | "warning" | "critical";
  title: string;
  description: string;
  records: Array<{
    record_id: string;
    content: string;
    timestamp: string;
    department?: string;
  }>;
  gossip_text?: string;
}

export interface PatientSummary {
  patient_id: string;
  total_records: number;
  departments: string[];
  contradictions: Contradiction[];
}

export interface ReportData {
  patients: PatientSummary[];
  total_contradictions: number;
  critical_count: number;
  warning_count: number;
  info_count: number;
  analyzed_at: string;
}

/**
 * Render a full console report with all sections
 */
export function renderConsoleReport(data: ReportData): void {
  console.log("\n" + chalk.bold.cyan("=".repeat(60)));
  console.log(chalk.bold.cyan("  EMR 八卦网络 - 分析报告"));
  console.log(chalk.bold.cyan("=".repeat(60)) + "\n");

  // Summary section
  renderSummary(data);

  console.log("\n" + chalk.bold.cyan("-".repeat(60)));

  // Patient details
  for (const patient of data.patients) {
    if (patient.contradictions.length > 0) {
      renderPatientContradictions(patient);
    }
  }

  console.log("\n" + chalk.bold.cyan("=".repeat(60)));
  console.log(chalk.gray(`分析时间: ${data.analyzed_at}`));
  console.log(chalk.bold.cyan("=".repeat(60)) + "\n");
}

/**
 * Render summary statistics
 */
function renderSummary(data: ReportData): void {
  console.log(chalk.bold.yellow("📊 汇总统计\n"));

  const summaryTable = new Table({
    head: ["指标", "数量"],
    colWidths: [30, 20],
    style: { head: ["cyan"], border: ["gray"] },
  });

  summaryTable.push(
    ["总患者数", chalk.white(data.patients.length.toString())],
    ["总矛盾数", chalk.white(data.total_contradictions.toString())],
    [
      "🔴 严重矛盾",
      data.critical_count > 0
        ? chalk.red(data.critical_count.toString())
        : chalk.gray("0"),
    ],
    [
      "🟡 警告矛盾",
      data.warning_count > 0
        ? chalk.yellow(data.warning_count.toString())
        : chalk.gray("0"),
    ],
    [
      "🔵 信息矛盾",
      data.info_count > 0
        ? chalk.blue(data.info_count.toString())
        : chalk.gray("0"),
    ]
  );

  console.log(summaryTable.toString());
}

/**
 * Render contradictions for a specific patient
 */
function renderPatientContradictions(patient: PatientSummary): void {
  console.log(
    chalk.bold.magenta(`\n👤 患者: ${patient.patient_id}`) +
      chalk.gray(` (${patient.total_records}条记录, ${patient.departments.join(", ")})`)
  );

  for (const contradiction of patient.contradictions) {
    renderSingleContradiction(contradiction);
  }
}

/**
 * Render a single contradiction with gossip style
 */
function renderSingleContradiction(c: Contradiction): void {
  const severityColor = getSeverityColor(c.severity);
  const severityIcon = getSeverityIcon(c.severity);

  console.log(`\n  ${severityIcon} ${chalk.bold(severityColor(c.type.toUpperCase()))} - ${c.title}`);
  console.log(`     ${chalk.gray(c.description)}`);

  if (c.gossip_text) {
    console.log(`     ${chalk.italic.yellow("💬 " + c.gossip_text)}`);
  }

  // Show related records
  if (c.records.length > 0) {
    console.log(chalk.gray("     相关记录:"));
    for (const record of c.records) {
      const dept = record.department ? `@${record.department}` : "";
      console.log(
        chalk.gray(`       • [${record.timestamp}] ${dept} ${record.content.substring(0, 60)}...`)
      );
    }
  }
}

/**
 * Render data as a formatted table
 */
export function renderTableReport(data: ReportData): void {
  const table = new Table({
    head: [
      chalk.cyan("患者ID"),
      chalk.cyan("矛盾类型"),
      chalk.cyan("严重程度"),
      chalk.cyan("标题"),
    ],
    colWidths: [20, 15, 12, 40],
    style: { head: ["bold"], border: ["gray"] },
  });

  for (const patient of data.patients) {
    for (const c of patient.contradictions) {
      const severityColor = getSeverityColor(c.severity);
      table.push([
        patient.patient_id,
        c.type,
        severityColor(c.severity),
        c.title.substring(0, 38),
      ]);
    }
  }

  console.log("\n" + table.toString());
}

/**
 * Render key findings as cards
 */
export function renderCardReport(data: ReportData): void {
  console.log(chalk.bold.cyan("\n🎴 关键发现卡片\n"));

  // Critical findings
  const criticalCards = data.patients
    .flatMap((p) =>
      p.contradictions
        .filter((c) => c.severity === "critical")
        .map((c) => ({ patient: p.patient_id, ...c }))
    )
    .slice(0, 5);

  if (criticalCards.length > 0) {
    console.log(chalk.red.bold("🔴 严重矛盾 (需要立即关注)"));
    for (const card of criticalCards) {
      renderCard(card);
    }
  }

  // Warning findings
  const warningCards = data.patients
    .flatMap((p) =>
      p.contradictions
        .filter((c) => c.severity === "warning")
        .map((c) => ({ patient: p.patient_id, ...c }))
    )
    .slice(0, 5);

  if (warningCards.length > 0) {
    console.log(chalk.yellow.bold("\n🟡 警告矛盾 (需要检查)"));
    for (const card of warningCards) {
      renderCard(card);
    }
  }

  // Info findings
  const infoCards = data.patients
    .flatMap((p) =>
      p.contradictions
        .filter((c) => c.severity === "info")
        .map((c) => ({ patient: p.patient_id, ...c }))
    )
    .slice(0, 3);

  if (infoCards.length > 0) {
    console.log(chalk.blue.bold("\n🔵 信息矛盾 (仅供参考)"));
    for (const card of infoCards) {
      renderCard(card);
    }
  }
}

interface CardData extends Contradiction {
  patient: string;
}

function renderCard(card: CardData): void {
  const borderColor = getSeverityColor(card.severity);
  const lines = [
    chalk.bold(borderColor("┌" + "─".repeat(50) + "┐")),
    chalk.bold(borderColor("│")) +
      chalk.white(` 患者: ${card.patient} `.padEnd(50)) +
      borderColor("│"),
    chalk.bold(borderColor("│")) +
      chalk.yellow(` ${card.title} `.padEnd(50)) +
      borderColor("│"),
    chalk.bold(borderColor("│")) +
      chalk.gray(` ${card.description.substring(0, 48)} `.padEnd(50)) +
      borderColor("│"),
    chalk.bold(borderColor("│")) +
      chalk.gray(
        ` 类型: ${card.type} | 严重程度: ${card.severity} `.padEnd(50)
      ) +
      borderColor("│"),
  ];

  if (card.gossip_text) {
    lines.push(
      chalk.bold(borderColor("│")) +
        chalk.italic.yellow(` 💬 ${card.gossip_text.substring(0, 46)} `.padEnd(50)) +
        borderColor("│")
    );
  }

  lines.push(chalk.bold(borderColor("└" + "─".repeat(50) + "┘")));
  console.log(lines.join("\n"));
}

/**
 * Render a progress bar
 */
export function renderProgressBar(progress: {
  current: number;
  total: number;
  label?: string;
}): void {
  const { current, total, label = "进度" } = progress;
  const percentage = Math.round((current / total) * 100);
  const barLength = 40;
  const filledLength = Math.round((barLength * current) / total);
  const bar = "█".repeat(filledLength) + "░".repeat(barLength - filledLength);

  const color =
    percentage < 30
      ? chalk.green
      : percentage < 70
        ? chalk.yellow
        : chalk.green;

  console.log(
    `\r${label}: ${color(bar)} ${percentage}% (${current}/${total})`
  );
}

/**
 * Render a simple progress bar (non-interactive, for batch updates)
 */
export function renderProgressSimple(
  current: number,
  total: number,
  label?: string
): void {
  renderProgressBar({ current, total, label });
}

/**
 * Render multiple progress bars for concurrent operations
 */
export function renderMultiProgress(
  progresses: Array<{
    id: string;
    current: number;
    total: number;
    label?: string;
  }>
): void {
  for (const p of progresses) {
    renderProgressBar({
      current: p.current,
      total: p.total,
      label: `${p.id}: ${p.label || "进度"}`,
    });
  }
}

/**
 * Render error message with styling
 */
export function renderError(error: {
  message: string;
  code?: string;
  details?: string;
}): void {
  console.log(chalk.bold.red("\n❌ 错误发生！\n"));
  console.log(chalk.red(`   ${error.message}`));

  if (error.code) {
    console.log(chalk.gray(`   错误代码: ${error.code}`));
  }

  if (error.details) {
    console.log(chalk.gray(`   详情: ${error.details}`));
  }

  console.log(chalk.gray("\n   如有问题，请查看详细日志或联系开发者。\n"));
}

/**
 * Render warning message
 */
export function renderWarning(message: string): void {
  console.log(chalk.bold.yellow("\n⚠️  警告\n"));
  console.log(chalk.yellow(`   ${message}\n`));
}

/**
 * Render success message
 */
export function renderSuccess(message: string): void {
  console.log(chalk.bold.green("\n✅ 成功\n"));
  console.log(chalk.green(`   ${message}\n`));
}

/**
 * Render info message
 */
export function renderInfo(message: string): void {
  console.log(chalk.bold.blue("\nℹ️  信息\n"));
  console.log(chalk.blue(`   ${message}\n`));
}

/**
 * Get color function based on severity level
 */
function getSeverityColor(severity: "info" | "warning" | "critical"): (text: string) => string {
  switch (severity) {
    case "critical":
      return chalk.red;
    case "warning":
      return chalk.yellow;
    case "info":
    default:
      return chalk.blue;
  }
}

/**
 * Get icon based on severity level
 */
function getSeverityIcon(severity: "info" | "warning" | "critical"): string {
  switch (severity) {
    case "critical":
      return chalk.red("🔴");
    case "warning":
      return chalk.yellow("🟡");
    case "info":
    default:
      return chalk.blue("🔵");
  }
}
