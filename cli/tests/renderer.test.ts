/**
 * Renderer Module Unit Tests
 *
 * Tests for the CLI report rendering functions.
 */

import { describe, it, expect, vi, beforeEach } from "vitest";
import {
  renderConsoleReport,
  renderTableReport,
  renderCardReport,
  renderProgressBar,
  renderProgressSimple,
  renderMultiProgress,
  renderError,
  renderWarning,
  renderSuccess,
  renderInfo,
} from "../src/renderer";

// Mock chalk and cli-table3 to capture output
// Need to support method chaining like chalk.red.bold and chalk.bold(color(...))
vi.mock("chalk", () => {
  // Create a chainable color style function that also has .bold/.italic methods
  const createChainable = (prefix: string) => {
    const fn = (s: string) => `${prefix}:${s}`;
    (fn as any).bold = (s: string) => `${prefix}_BOLD:${s}`;
    (fn as any).italic = (s: string) => `${prefix}_ITALIC:${s}`;
    return fn;
  };

  // Create chalk.bold as a callable function that returns a proxy for chaining
  const boldFn = (s: string) => `BOLD:${s}`;
  (boldFn as any).cyan = (s: string) => `BOLD_CYAN:${s}`;
  (boldFn as any).magenta = (s: string) => `BOLD_MAGENTA:${s}`;
  (boldFn as any).yellow = (s: string) => `BOLD_YELLOW:${s}`;
  (boldFn as any).red = (s: string) => `BOLD_RED:${s}`;
  (boldFn as any).green = (s: string) => `BOLD_GREEN:${s}`;
  (boldFn as any).blue = (s: string) => `BOLD_BLUE:${s}`;
  (boldFn as any).white = (s: string) => `BOLD_WHITE:${s}`;

  const chalk = {
    bold: boldFn,
    cyan: (s: string) => `CYAN:${s}`,
    magenta: (s: string) => `MAGENTA:${s}`,
    yellow: createChainable("YELLOW"),
    red: createChainable("RED"),
    green: createChainable("GREEN"),
    blue: createChainable("BLUE"),
    white: (s: string) => `WHITE:${s}`,
    gray: (s: string) => `GRAY:${s}`,
    italic: {
      yellow: (s: string) => `ITALIC_YELLOW:${s}`,
    },
  };
  return { default: chalk, ...chalk };
});

vi.mock("cli-table3", () => {
  return {
    default: vi.fn().mockImplementation(() => ({
      push: vi.fn(),
      toString: () => "MOCK_TABLE_OUTPUT",
    })),
  };
});

// Sample test data
const mockContradiction = {
  id: "矛盾001",
  patient_id: "P001",
  type: "temporal" as const,
  severity: "warning" as const,
  title: "时间矛盾测试",
  description: "这是一条测试用的矛盾描述",
  records: [
    {
      record_id: "R001",
      content: "测试记录内容",
      timestamp: "2024-01-15",
      department: "内科",
    },
  ],
  gossip_text: "听说了吗？有个病人...",
};

const mockPatientSummary = {
  patient_id: "P001",
  total_records: 5,
  departments: ["内科", "外科"],
  contradictions: [mockContradiction],
};

const mockReportData = {
  patients: [mockPatientSummary],
  total_contradictions: 1,
  critical_count: 0,
  warning_count: 1,
  info_count: 0,
  analyzed_at: "2024-01-15T10:00:00",
};

describe("Renderer Module", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("renderConsoleReport", () => {
    it("should render console report without errors", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderConsoleReport(mockReportData);
      expect(consoleSpy).toHaveBeenCalled();
    });

    it("should handle empty patients array", () => {
      const consoleSpy = vi.spyOn(console, "log");
      const emptyData = {
        ...mockReportData,
        patients: [],
        total_contradictions: 0,
      };
      renderConsoleReport(emptyData);
      expect(consoleSpy).toHaveBeenCalled();
    });

    it("should handle patients with no contradictions", () => {
      const consoleSpy = vi.spyOn(console, "log");
      const noContradictions = {
        ...mockReportData,
        patients: [
          {
            patient_id: "P002",
            total_records: 3,
            departments: ["内科"],
            contradictions: [],
          },
        ],
      };
      renderConsoleReport(noContradictions);
      expect(consoleSpy).toHaveBeenCalled();
    });
  });

  describe("renderTableReport", () => {
    it("should render table report without errors", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderTableReport(mockReportData);
      expect(consoleSpy).toHaveBeenCalled();
    });

    it("should handle empty contradictions", () => {
      const consoleSpy = vi.spyOn(console, "log");
      const emptyData = {
        ...mockReportData,
        patients: [
          {
            patient_id: "P002",
            total_records: 3,
            departments: ["内科"],
            contradictions: [],
          },
        ],
      };
      renderTableReport(emptyData);
      expect(consoleSpy).toHaveBeenCalled();
    });
  });

  describe("renderCardReport", () => {
    it("should render card report without errors", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderCardReport(mockReportData);
      expect(consoleSpy).toHaveBeenCalled();
    });

    it("should handle critical severity cards", () => {
      const consoleSpy = vi.spyOn(console, "log");
      const criticalData = {
        ...mockReportData,
        critical_count: 1,
        patients: [
          {
            ...mockPatientSummary,
            contradictions: [
              { ...mockContradiction, severity: "critical" as const },
            ],
          },
        ],
      };
      renderCardReport(criticalData);
      expect(consoleSpy).toHaveBeenCalled();
    });

    it("should handle info severity cards", () => {
      const consoleSpy = vi.spyOn(console, "log");
      const infoData = {
        ...mockReportData,
        info_count: 1,
        patients: [
          {
            ...mockPatientSummary,
            contradictions: [
              { ...mockContradiction, severity: "info" as const },
            ],
          },
        ],
      };
      renderCardReport(infoData);
      expect(consoleSpy).toHaveBeenCalled();
    });

    it("should handle empty patients", () => {
      const consoleSpy = vi.spyOn(console, "log");
      const emptyData = {
        ...mockReportData,
        patients: [],
      };
      renderCardReport(emptyData);
      expect(consoleSpy).toHaveBeenCalled();
    });
  });

  describe("renderProgressBar", () => {
    it("should render progress bar without errors", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderProgressBar({ current: 50, total: 100, label: "处理中" });
      expect(consoleSpy).toHaveBeenCalled();
    });

    it("should handle zero total", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderProgressBar({ current: 0, total: 0, label: "处理中" });
      expect(consoleSpy).toHaveBeenCalled();
    });

    it("should handle missing label", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderProgressBar({ current: 25, total: 100 });
      expect(consoleSpy).toHaveBeenCalled();
    });

    it("should handle 100% completion", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderProgressBar({ current: 100, total: 100, label: "完成" });
      expect(consoleSpy).toHaveBeenCalled();
    });
  });

  describe("renderProgressSimple", () => {
    it("should render simple progress without errors", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderProgressSimple(30, 60, "处理");
      expect(consoleSpy).toHaveBeenCalled();
    });
  });

  describe("renderMultiProgress", () => {
    it("should render multiple progress bars", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderMultiProgress([
        { id: "A", current: 10, total: 20, label: "任务A" },
        { id: "B", current: 5, total: 10, label: "任务B" },
      ]);
      expect(consoleSpy).toHaveBeenCalled();
    });

    it("should handle empty progress array", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderMultiProgress([]);
      // Empty array should not call console.log
      expect(consoleSpy).not.toHaveBeenCalled();
    });
  });

  describe("renderError", () => {
    it("should render error with all fields", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderError({
        message: "测试错误",
        code: "ERR001",
        details: "这是详细的错误信息",
      });
      expect(consoleSpy).toHaveBeenCalled();
    });

    it("should render error without optional fields", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderError({ message: "简单错误" });
      expect(consoleSpy).toHaveBeenCalled();
    });
  });

  describe("renderWarning", () => {
    it("should render warning message", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderWarning("这是一个警告");
      expect(consoleSpy).toHaveBeenCalled();
    });
  });

  describe("renderSuccess", () => {
    it("should render success message", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderSuccess("操作成功完成");
      expect(consoleSpy).toHaveBeenCalled();
    });
  });

  describe("renderInfo", () => {
    it("should render info message", () => {
      const consoleSpy = vi.spyOn(console, "log");
      renderInfo("这是一条信息");
      expect(consoleSpy).toHaveBeenCalled();
    });
  });

  describe("Edge Cases", () => {
    it("should handle very long text in contradiction", () => {
      const consoleSpy = vi.spyOn(console, "log");
      const longTextData = {
        ...mockReportData,
        patients: [
          {
            ...mockPatientSummary,
            contradictions: [
              {
                ...mockContradiction,
                description:
                  "A".repeat(200) + "B".repeat(200) + "C".repeat(200),
                gossip_text: "X".repeat(300),
              },
            ],
          },
        ],
      };
      renderCardReport(longTextData);
      expect(consoleSpy).toHaveBeenCalled();
    });

    it("should handle multiple patients with multiple contradictions", () => {
      const consoleSpy = vi.spyOn(console, "log");
      const multiPatientData = {
        ...mockReportData,
        patients: [
          mockPatientSummary,
          {
            patient_id: "P002",
            total_records: 10,
            departments: ["内科", "外科", "儿科"],
            contradictions: [
              mockContradiction,
              { ...mockContradiction, id: "矛盾002", severity: "critical" as const },
              { ...mockContradiction, id: "矛盾003", severity: "info" as const },
            ],
          },
        ],
      };
      renderCardReport(multiPatientData);
      expect(consoleSpy).toHaveBeenCalled();
    });
  });
});
