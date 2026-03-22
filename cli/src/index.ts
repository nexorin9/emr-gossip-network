#!/usr/bin/env node
/**
 * EMR Gossip Network CLI - TypeScript Entry Point
 *
 * This module provides the command-line interface for the EMR Gossip Network system,
 * which detects contradictions in electronic medical records and generates gossip-style reports.
 *
 * The CLI wraps the Python backend via subprocess calls.
 */

import { Command } from "commander";
import { execSync, spawn } from "child_process";
import * as path from "path";
import * as fs from "fs";
import chalk from "chalk";
import ora from "ora";

// Get package version from package.json
const packageJsonPath = path.join(__dirname, "..", "package.json");
const packageJson = JSON.parse(fs.readFileSync(packageJsonPath, "utf-8"));
const VERSION = packageJson.version;

// Resolve path to Python backend (project root/src/main.py)
const projectRoot = path.resolve(path.join(__dirname, "..", ".."));
const pythonMainPath = path.join(projectRoot, "src", "main.py");

/**
 * Run Python backend with given arguments
 */
function runPython(args: string[], options: { verbose?: boolean } = {}): void {
  const pythonArgs = ["-m", "src.main", ...args];

  if (options.verbose) {
    console.log(chalk.gray(`Running: python ${pythonArgs.join(" ")}`));
  }

  try {
    execSync(`python ${pythonArgs.join(" ")}`, {
      cwd: projectRoot,
      stdio: "inherit",
    });
  } catch (error) {
    process.exit(1);
  }
}

/**
 * Run Python backend asynchronously with streaming output
 */
function runPythonAsync(
  args: string[],
  onComplete?: () => void,
  onError?: (error: Error) => void
): void {
  const pythonArgs = ["-m", "src.main", ...args];

  const child = spawn("python", pythonArgs, {
    cwd: projectRoot,
    stdio: ["inherit", "pipe", "pipe"],
  });

  child.stdout?.on("data", (data: Buffer) => {
    process.stdout.write(data);
  });

  child.stderr?.on("data", (data: Buffer) => {
    process.stderr.write(data);
  });

  child.on("close", (code) => {
    if (code === 0) {
      onComplete?.();
    } else {
      onError?.(new Error(`Process exited with code ${code}`));
    }
  });

  child.on("error", (error) => {
    onError?.(error);
  });
}

/**
 * Check if Python environment is available
 */
function checkPythonEnvironment(): boolean {
  try {
    execSync("python --version", { stdio: "pipe" });
    return true;
  } catch {
    return false;
  }
}

/**
 * Create the main CLI program
 */
function createProgram(): Command {
  const program = new Command();

  program
    .name("gossip")
    .description(
      chalk.cyan("EMR Gossip Network - 病历八卦网络\n") +
        "AI驱动的病历矛盾检测与八卦报告生成工具"
    )
    .version(VERSION)
    .hook("preAction", () => {
      if (!checkPythonEnvironment()) {
        console.error(
          chalk.red("错误: Python 环境未找到。请确保已安装 Python 3.8+")
        );
        console.error(
          chalk.yellow("提示: 运行 'pip install -r requirements.txt' 安装依赖")
        );
        process.exit(1);
      }
    });

  // Global options
  program
    .option("-v, --verbose", "显示详细日志")
    .option("--output <path>", "指定输出目录")
    .option("--format <type>", "指定输出格式 (json|markdown|html|console)", "console")
    .option("--tone <level>", "八卦语气等级 (light|serious|heavy)", "light")
    .option("--llm <provider>", "LLM提供商 (openai|anthropic|local|mock)", "mock")
    .option("--llm-model <model>", "LLM模型名称 (如 gpt-4, claude-3-opus)");

  // analyze command
  const analyzeCmd = program
    .command("analyze <input>")
    .description("分析 EMR 数据文件或目录，检测病历矛盾")
    .action((input: string) => {
      const opts = program.opts();
      const args: string[] = ["--input", input];

      if (opts.output) args.push("--output", opts.output);
      if (opts.format) args.push("--format", opts.format);
      if (opts.llm) args.push("--llm", opts.llm);
      if (opts.llmModel) args.push("--llm-model", opts.llmModel);
      if (opts.tone) args.push("--gossip-tone", opts.tone);
      if (opts.verbose) args.push("--verbose");

      const spinner = ora({
        text: chalk.cyan("正在分析 EMR 数据..."),
        spinner: "dots",
      }).start();

      runPythonAsync(args, () => {
        spinner.succeed(chalk.green("分析完成！"));
      });
    });

  // report command
  const reportCmd = program
    .command("report")
    .description("从已有分析结果生成八卦报告")
    .option("--input <path>", "分析结果文件路径 (JSON格式)")
    .option("--format <type>", "报告格式 (json|markdown|html|console)", "console")
    .option("--tone <level>", "八卦语气等级 (light|serious|heavy)", "light")
    .action((opts) => {
      // report command requires prior analysis, so we run analyze first
      // then output the report in the specified format
      console.log(
        chalk.yellow("提示: 请使用 'gossip analyze' 命令直接生成报告")
      );
      console.log(chalk.gray("report 命令用于从已有结果重新生成报告"));
    });

  // graph command
  const graphCmd = program
    .command("graph")
    .description("导出患者关系图")
    .option("--input <path>", "EMR 数据文件或目录")
    .option("--export <path>", "导出路径 (GEXF格式)")
    .option("--contradictions", "同时导出矛盾关系图")
    .action((opts) => {
      if (!opts.input) {
        console.error(chalk.red("错误: --input 参数为必填项"));
        process.exit(1);
      }
      if (!opts.export) {
        console.error(chalk.red("错误: --export 参数为必填项"));
        process.exit(1);
      }

      const args: string[] = ["--input", opts.input, "--graphviz", opts.export];

      const spinner = ora({
        text: chalk.cyan("正在构建关系图..."),
        spinner: "dots",
      }).start();

      runPythonAsync(args, () => {
        spinner.succeed(chalk.green("关系图导出完成！"));
      });
    });

  // Detect contradictions subcommand (inside analyze)
  analyzeCmd
    .command("contradictions")
    .description("仅检测矛盾，不生成报告")
    .action((input: string) => {
      const opts = program.opts();
      const args: string[] = ["--input", input, "--format", "console"];

      if (opts.verbose) args.push("--verbose");

      runPython(args, { verbose: opts.verbose });
    });

  return program;
}

// ---------------------------------------------------------------------------
// Main Entry Point
// ---------------------------------------------------------------------------

const program = createProgram();

program.parse(process.argv);

// If no command provided, show help
if (process.argv.length === 2) {
  program.help();
}
